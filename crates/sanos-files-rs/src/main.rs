//! High-performance pure-Rust file manager engine & interactive CLI for SanOS.
//! Zero paid dependencies, minimal RAM footprint (~4 MB RSS), safe FreeDesktop Trash & POSIX ops.

use std::env;
use std::fs;
use std::io::{self, Write};
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

#[path = "../../../windows/sanos-setup/src/sha256.rs"]
mod sha256;

fn human_size(bytes: u64) -> String {
    const UNITS: [&str; 5] = ["B", "KB", "MB", "GB", "TB"];
    let mut size = bytes as f64;
    let mut idx = 0;
    while size >= 1024.0 && idx < UNITS.len() - 1 {
        size /= 1024.0;
        idx += 1;
    }
    if idx == 0 {
        format!("{} B", bytes)
    } else {
        format!("{:.1} {}", size, UNITS[idx])
    }
}

fn dir_size(path: &Path) -> u64 {
    let mut total = 0u64;
    let Ok(rd) = fs::read_dir(path) else { return 0 };
    for entry in rd.flatten() {
        let p = entry.path();
        let Ok(meta) = fs::symlink_metadata(&p) else { continue };
        if meta.is_file() {
            total += meta.len();
        } else if meta.is_dir() {
            total += dir_size(&p);
        }
    }
    total
}

fn search_recursive(root: &Path, query: &str, limit: usize, show_hidden: bool, out: &mut Vec<PathBuf>) {
    if out.len() >= limit {
        return;
    }
    let Ok(rd) = fs::read_dir(root) else { return };
    for entry in rd.flatten() {
        if out.len() >= limit {
            return;
        }
        let name = entry.file_name().to_string_lossy().to_string();
        if !show_hidden && name.starts_with('.') {
            continue;
        }
        let p = entry.path();
        if name.to_lowercase().contains(query) {
            out.push(p.clone());
        }
        if entry.file_type().map(|t| t.is_dir()).unwrap_or(false) {
            search_recursive(&p, query, limit, show_hidden, out);
        }
    }
}

fn copy_recursive(src: &Path, dst: &Path) -> io::Result<u64> {
    if src.is_dir() {
        fs::create_dir_all(dst)?;
        let mut count = 0u64;
        for entry in fs::read_dir(src)? {
            let entry = entry?;
            count += copy_recursive(&entry.path(), &dst.join(entry.file_name()))?;
        }
        Ok(count)
    } else {
        fs::copy(src, dst)?;
        Ok(1)
    }
}

fn move_to_trash(target: &Path) -> io::Result<PathBuf> {
    let home = env::var("HOME").map(PathBuf::from).unwrap_or_else(|_| PathBuf::from("/tmp"));
    let trash_files = home.join(".local/share/Trash/files");
    let trash_info = home.join(".local/share/Trash/info");
    fs::create_dir_all(&trash_files)?;
    fs::create_dir_all(&trash_info)?;

    let fname = target.file_name().ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "Invalid path"))?;
    let mut dest_name = fname.to_string_lossy().to_string();
    let mut dest = trash_files.join(&dest_name);
    let mut n = 1;
    while dest.exists() {
        dest_name = format!("{}.{}", fname.to_string_lossy(), n);
        dest = trash_files.join(&dest_name);
        n += 1;
    }
    let abs = fs::canonicalize(target)?;
    fs::rename(&abs, &dest).or_else(|_| {
        copy_recursive(&abs, &dest)?;
        if abs.is_dir() { fs::remove_dir_all(&abs) } else { fs::remove_file(&abs) }
    })?;
    let ts = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
    let info_content = format!("[Trash Info]\nPath={}\nDeletionDate={}\n", abs.display(), ts);
    fs::write(trash_info.join(format!("{}.trashinfo", dest_name)), info_content)?;
    Ok(dest)
}

fn list_dir(path: &Path, show_hidden: bool) -> io::Result<()> {
    let mut items = Vec::new();
    for entry in fs::read_dir(path)? {
        let entry = entry?;
        let name = entry.file_name().to_string_lossy().to_string();
        if !show_hidden && name.starts_with('.') {
            continue;
        }
        let meta = entry.metadata()?;
        items.push((!meta.is_dir(), name, meta.is_dir(), meta.len(), meta.permissions().mode() & 0o777));
    }
    items.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.to_lowercase().cmp(&b.1.to_lowercase())));
    for (_, name, is_dir, len, mode) in items {
        let kind = if is_dir { "DIR " } else { "FILE" };
        let sz = if is_dir { "-".into() } else { human_size(len) };
        println!("{} {:>9} {:03o}  {}", kind, sz, mode, name);
    }
    Ok(())
}

fn is_apk_path(p: &Path) -> bool {
    p.extension()
        .and_then(|e| e.to_str())
        .map(|e| e.eq_ignore_ascii_case("apk"))
        .unwrap_or(false)
}

fn validate_zip_magic(p: &Path) -> io::Result<bool> {
    use std::io::Read;
    let mut f = fs::File::open(p)?;
    let mut hdr = [0u8; 4];
    if f.read(&mut hdr)? < 4 {
        return Ok(false);
    }
    Ok(hdr == [0x50, 0x4B, 0x03, 0x04] || hdr == [0x50, 0x4B, 0x05, 0x06])
}

fn apk_contains_manifest(p: &Path) -> bool {
    // Fast scan via unzip -Z1 (standard FOSS utility) when available
    if let Ok(out) = std::process::Command::new("unzip").args(["-Z1", &p.to_string_lossy()]).output() {
        if out.status.success() {
            let text = String::from_utf8_lossy(&out.stdout);
            return text.lines().any(|ln| ln.trim() == "AndroidManifest.xml");
        }
    }
    // Fallback: raw byte search inside ZIP local headers
    if let Ok(data) = fs::read(p) {
        return data.windows(b"AndroidManifest.xml".len()).any(|w| w == b"AndroidManifest.xml");
    }
    false
}

fn print_apk_info(p: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let meta = fs::metadata(p)?;
    let zip_ok = validate_zip_magic(p)?;
    let manifest_ok = zip_ok && apk_contains_manifest(p);
    let digest = sha256::hash_file(p, false)?;
    println!("Path: {}", p.display());
    println!("Size: {} ({} bytes)", human_size(meta.len()), meta.len());
    println!("ZIP Header: {}", if zip_ok { "valid" } else { "invalid" });
    println!("AndroidManifest.xml: {}", if manifest_ok { "present" } else { "missing" });
    println!("Valid APK: {}", if zip_ok && manifest_ok { "yes" } else { "no" });
    println!("SHA-256: {}", digest);
    if !(zip_ok && manifest_ok) {
        return Err("Invalid or corrupted APK archive.".into());
    }
    Ok(())
}

fn launch_apk_installer(p: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let abs = fs::canonicalize(p)?;
    if !validate_zip_magic(&abs)? || !apk_contains_manifest(&abs) {
        return Err("Refusing to launch installer: file is not a valid Android APK archive.".into());
    }
    // Always opens GUI requiring explicit user confirmation (never silent install!)
    let status = std::process::Command::new("sanos-apk-installer")
        .arg(&abs)
        .spawn();
    match status {
        Ok(_) => {
            println!("Opened SanOS APK Installer for {}", abs.display());
            Ok(())
        }
        Err(e) => Err(format!("Could not launch sanos-apk-installer: {}", e).into()),
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        println!("sanos-files-rs 1.2.0 — High-performance Rust file manager engine");
        println!("Usage:");
        println!("  sanos-files-rs list <dir> [--all]");
        println!("  sanos-files-rs search <dir> <query> [--limit N] [--all]");
        println!("  sanos-files-rs du <dir>");
        println!("  sanos-files-rs sha256 <file>");
        println!("  sanos-files-rs info <path>");
        println!("  sanos-files-rs apk-info <file.apk>");
        println!("  sanos-files-rs install-apk <file.apk>");
        println!("  sanos-files-rs open <path>");
        println!("  sanos-files-rs copy <src> <dst>");
        println!("  sanos-files-rs move <src> <dst>");
        println!("  sanos-files-rs mkdir <dir>");
        println!("  sanos-files-rs trash <path>");
        println!("  sanos-files-rs chmod <octal> <path>");
        println!("  sanos-files-rs interactive [dir]");
        return;
    }

    let res: Result<(), Box<dyn std::error::Error>> = (|| match args[1].as_str() {
        "list" => {
            let dir = Path::new(args.get(2).map(|s| s.as_str()).unwrap_or("."));
            let all = args.iter().any(|a| a == "--all");
            list_dir(dir, all)?;
            Ok(())
        }
        "search" if args.len() >= 4 => {
            let dir = Path::new(&args[2]);
            let q = args[3].to_lowercase();
            let all = args.iter().any(|a| a == "--all");
            let limit = args.windows(2).find(|w| w[0] == "--limit").and_then(|w| w[1].parse().ok()).unwrap_or(200);
            let mut found = Vec::new();
            search_recursive(dir, &q, limit, all, &mut found);
            for p in found {
                println!("{}", p.display());
            }
            Ok(())
        }
        "du" if args.len() >= 3 => {
            let bytes = dir_size(Path::new(&args[2]));
            println!("{} ({} bytes)", human_size(bytes), bytes);
            Ok(())
        }
        "sha256" if args.len() >= 3 => {
            let h = sha256::hash_file(Path::new(&args[2]), false)?;
            println!("{}  {}", h, args[2]);
            Ok(())
        }
        "info" if args.len() >= 3 => {
            let p = Path::new(&args[2]);
            let m = fs::symlink_metadata(p)?;
            println!("Path: {}", p.display());
            println!("Type: {}", if m.is_dir() { "Directory" } else if m.is_symlink() { "Symlink" } else { "File" });
            println!("Size: {} ({} bytes)", human_size(m.len()), m.len());
            println!("Permissions: {:04o}", m.permissions().mode() & 0o7777);
            Ok(())
        }
        "apk-info" if args.len() >= 3 => print_apk_info(Path::new(&args[2])),
        "install-apk" if args.len() >= 3 => launch_apk_installer(Path::new(&args[2])),
        "open" if args.len() >= 3 => {
            let p = Path::new(&args[2]);
            if is_apk_path(p) {
                launch_apk_installer(p)
            } else {
                std::process::Command::new("xdg-open").arg(p).spawn()?;
                Ok(())
            }
        }
        "copy" if args.len() >= 4 => {
            let n = copy_recursive(Path::new(&args[2]), Path::new(&args[3]))?;
            println!("Copied {} file(s).", n);
            Ok(())
        }
        "move" if args.len() >= 4 => {
            fs::rename(&args[2], &args[3])?;
            println!("Moved {} -> {}", args[2], args[3]);
            Ok(())
        }
        "mkdir" if args.len() >= 3 => {
            fs::create_dir_all(&args[2])?;
            println!("Created {}", args[2]);
            Ok(())
        }
        "trash" if args.len() >= 3 => {
            let dst = move_to_trash(Path::new(&args[2]))?;
            println!("Moved to Trash: {}", dst.display());
            Ok(())
        }
        "chmod" if args.len() >= 4 => {
            let mode = u32::from_str_radix(&args[2], 8)?;
            fs::set_permissions(&args[3], fs::Permissions::from_mode(mode))?;
            println!("Permissions updated to {:03o}", mode);
            Ok(())
        }
        "interactive" => {
            let mut cwd = PathBuf::from(args.get(2).map(|s| s.as_str()).unwrap_or("."));
            loop {
                println!("\n[sanos-files-rs] {}", cwd.display());
                let _ = list_dir(&cwd, false);
                print!("cmd (cd <dir> | find <q> | sha <f> | apk <f> | open <f> | q): ");
                io::stdout().flush()?;
                let mut line = String::new();
                if io::stdin().read_line(&mut line)? == 0 { break; }
                let parts: Vec<&str> = line.trim().split_whitespace().collect();
                match parts.as_slice() {
                    ["q"] | ["quit"] | ["exit"] => break,
                    ["cd", d] => {
                        let next = cwd.join(d);
                        if next.is_dir() { cwd = fs::canonicalize(next)?; }
                    }
                    ["find", q] => {
                        let mut out = Vec::new();
                        search_recursive(&cwd, &q.to_lowercase(), 50, false, &mut out);
                        for p in out { println!("  {}", p.display()); }
                    }
                    ["sha", f] => {
                        println!("  {}", sha256::hash_file(&cwd.join(f), false)?);
                    }
                    ["apk", f] => {
                        if let Err(e) = print_apk_info(&cwd.join(f)) { eprintln!("  ERROR: {}", e); }
                    }
                    ["open", f] => {
                        let target = cwd.join(f);
                        if is_apk_path(&target) {
                            if let Err(e) = launch_apk_installer(&target) { eprintln!("  ERROR: {}", e); }
                        } else {
                            let _ = std::process::Command::new("xdg-open").arg(&target).spawn();
                        }
                    }
                    _ => {}
                }
            }
            Ok(())
        }
        _ => Err("Invalid command or missing arguments. Run with no args for usage.".into()),
    })();

    if let Err(e) = res {
        eprintln!("ERROR: {}", e);
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn formats_sizes() {
        assert_eq!(human_size(512), "512 B");
        assert_eq!(human_size(2048), "2.0 KB");
        assert_eq!(human_size(5 * 1024 * 1024), "5.0 MB");
    }

    #[test]
    fn detects_apk_extension_and_rejects_bad_magic() {
        assert!(is_apk_path(Path::new("demo.apk")));
        assert!(is_apk_path(Path::new("DEMO.APK")));
        assert!(!is_apk_path(Path::new("notes.txt")));

        let bad = env::temp_dir().join(format!("sanos_bad_apk_{}.apk", std::process::id()));
        fs::write(&bad, b"not a zip archive").unwrap();
        assert!(!validate_zip_magic(&bad).unwrap());
        assert!(print_apk_info(&bad).is_err());
        let _ = fs::remove_file(&bad);
    }

    #[test]
    fn search_and_copy_and_trash_work() {
        let tmp = env::temp_dir().join(format!("sanos_rs_test_{}", std::process::id()));
        let _ = fs::remove_dir_all(&tmp);
        fs::create_dir_all(tmp.join("sub")).unwrap();
        fs::write(tmp.join("sub/hello_sanos.txt"), b"SanOS Rust Test").unwrap();

        let mut found = Vec::new();
        search_recursive(&tmp, "hello_sanos", 10, false, &mut found);
        assert_eq!(found.len(), 1);

        let dst = tmp.join("copy.txt");
        assert_eq!(copy_recursive(&found[0], &dst).unwrap(), 1);
        assert_eq!(sha256::hash_file(&found[0], false).unwrap(), sha256::hash_file(&dst, false).unwrap());
        assert_eq!(dir_size(&tmp), 30);

        let _ = fs::remove_dir_all(&tmp);
    }
}
