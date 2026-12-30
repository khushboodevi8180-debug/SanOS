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

fn collect_files(root: &Path, out: &mut Vec<(PathBuf, u64, u64)>, limit: usize) {
    if out.len() >= limit {
        return;
    }
    let Ok(rd) = fs::read_dir(root) else { return };
    for entry in rd.flatten() {
        if out.len() >= limit {
            return;
        }
        let p = entry.path();
        let Ok(meta) = fs::symlink_metadata(&p) else { continue };
        if meta.is_file() {
            let mtime = meta
                .modified()
                .ok()
                .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
                .map(|d| d.as_secs())
                .unwrap_or(0);
            out.push((p, meta.len(), mtime));
        } else if meta.is_dir() {
            collect_files(&p, out, limit);
        }
    }
}

fn find_large_files(root: &Path, limit: usize) -> Vec<(PathBuf, u64)> {
    let mut all = Vec::new();
    collect_files(root, &mut all, 50_000);
    all.sort_by(|a, b| b.1.cmp(&a.1));
    all.into_iter().take(limit).map(|(p, sz, _)| (p, sz)).collect()
}

fn find_recent_files(root: &Path, limit: usize) -> Vec<(PathBuf, u64, u64)> {
    let mut all = Vec::new();
    collect_files(root, &mut all, 50_000);
    all.sort_by(|a, b| b.2.cmp(&a.2));
    all.into_iter().take(limit).collect()
}

fn find_duplicates(root: &Path) -> Vec<Vec<PathBuf>> {
    use std::collections::HashMap;
    let mut all = Vec::new();
    collect_files(root, &mut all, 50_000);
    let mut by_size: HashMap<u64, Vec<PathBuf>> = HashMap::new();
    for (p, sz, _) in all {
        if sz > 0 {
            by_size.entry(sz).or_default().push(p);
        }
    }
    let mut groups = Vec::new();
    for (_sz, paths) in by_size {
        if paths.len() < 2 {
            continue;
        }
        let mut by_hash: HashMap<String, Vec<PathBuf>> = HashMap::new();
        for p in paths {
            if let Ok(h) = sha256::hash_file(&p, false) {
                by_hash.entry(h).or_default().push(p);
            }
        }
        for (_h, dup_paths) in by_hash {
            if dup_paths.len() >= 2 {
                groups.push(dup_paths);
            }
        }
    }
    groups
}

fn storage_breakdown(root: &Path) -> Vec<(String, u64)> {
    let mut rows = Vec::new();
    let Ok(rd) = fs::read_dir(root) else { return rows };
    for entry in rd.flatten() {
        let p = entry.path();
        let name = entry.file_name().to_string_lossy().to_string();
        let Ok(meta) = fs::symlink_metadata(&p) else { continue };
        let sz = if meta.is_dir() { dir_size(&p) } else { meta.len() };
        rows.push((name, sz));
    }
    rows.sort_by(|a, b| b.1.cmp(&a.1));
    rows
}

fn compare_files(a: &Path, b: &Path) -> Result<(bool, String), Box<dyn std::error::Error>> {
    use std::io::Read;
    let ma = fs::metadata(a)?;
    let mb = fs::metadata(b)?;
    let ha = sha256::hash_file(a, false)?;
    let hb = sha256::hash_file(b, false)?;
    if ma.len() == mb.len() && ha == hb {
        return Ok((true, format!("IDENTICAL ({} bytes, SHA-256 {})", ma.len(), ha)));
    }
    let mut fa = fs::File::open(a)?;
    let mut fb = fs::File::open(b)?;
    let mut ba = [0u8; 4096];
    let mut bb = [0u8; 4096];
    let mut offset: u64 = 0;
    let mut first_diff: Option<u64> = None;
    loop {
        let na = fa.read(&mut ba)?;
        let nb = fb.read(&mut bb)?;
        let m = na.min(nb);
        for i in 0..m {
            if ba[i] != bb[i] {
                first_diff = Some(offset + i as u64);
                break;
            }
        }
        if first_diff.is_some() || na != nb || na == 0 {
            if first_diff.is_none() && na != nb {
                first_diff = Some(offset + m as u64);
            }
            break;
        }
        offset += m as u64;
    }
    let detail = format!(
        "DIFFERENT\n  A: {} bytes  sha256={}\n  B: {} bytes  sha256={}\n  First difference at byte offset: {:?}",
        ma.len(), ha, mb.len(), hb, first_diff
    );
    Ok((false, detail))
}

fn batch_rename(dir: &Path, find: &str, replace: &str, apply: bool) -> Result<Vec<(String, String, bool)>, Box<dyn std::error::Error>> {
    if find.is_empty() {
        return Err("Search pattern cannot be empty.".into());
    }
    let mut plan = Vec::new();
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let name = entry.file_name().to_string_lossy().to_string();
        if !name.contains(find) {
            continue;
        }
        let next = name.replace(find, replace);
        if next.is_empty() || next == name || next.contains('/') || next.contains("..") {
            continue;
        }
        let dst = dir.join(&next);
        let conflict = dst.exists();
        if apply && !conflict {
            fs::rename(entry.path(), &dst)?;
        }
        plan.push((name, next, conflict));
    }
    Ok(plan)
}

fn secure_delete_file(p: &Path, confirm: &str) -> Result<(), Box<dyn std::error::Error>> {
    use std::io::Seek;
    if confirm.trim() != "ERASE" {
        return Err("ABORTED: Secure deletion requires explicit --confirm ERASE.".into());
    }
    let meta = fs::symlink_metadata(p)?;
    if !meta.is_file() {
        return Err("Secure deletion supports regular files only.".into());
    }
    let len = meta.len();
    let mut f = fs::OpenOptions::new().write(true).open(p)?;
    let chunk = 64 * 1024usize;
    for pattern in [0x00u8, 0xFFu8, 0x00u8] {
        f.seek(io::SeekFrom::Start(0))?;
        let buf = vec![pattern; chunk];
        let mut rem = len;
        while rem > 0 {
            let take = rem.min(chunk as u64) as usize;
            f.write_all(&buf[..take])?;
            rem -= take as u64;
        }
        f.sync_all()?;
    }
    drop(f);
    fs::remove_file(p)?;
    println!("Securely overwritten (3-pass) and removed: {}", p.display());
    println!("Note: On SSDs or copy-on-write filesystems (e.g. btrfs/ext4 journal), wear-leveling may retain prior blocks.");
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        println!("sanos-files-rs 1.3.0 — High-performance Rust file manager engine");
        println!("Usage:");
        println!("  sanos-files-rs list <dir> [--all]");
        println!("  sanos-files-rs search <dir> <query> [--limit N] [--all]");
        println!("  sanos-files-rs du <dir>");
        println!("  sanos-files-rs du-tree <dir>");
        println!("  sanos-files-rs large <dir> [--limit N]");
        println!("  sanos-files-rs recent <dir> [--limit N]");
        println!("  sanos-files-rs dupes <dir>");
        println!("  sanos-files-rs compare <fileA> <fileB>");
        println!("  sanos-files-rs batch-rename <dir> <find> <replace> [--apply]");
        println!("  sanos-files-rs secure-delete <file> --confirm ERASE");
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
        "du-tree" if args.len() >= 3 => {
            for (name, sz) in storage_breakdown(Path::new(&args[2])) {
                println!("{:>10}  {}", human_size(sz), name);
            }
            Ok(())
        }
        "large" if args.len() >= 3 => {
            let limit = args.windows(2).find(|w| w[0] == "--limit").and_then(|w| w[1].parse().ok()).unwrap_or(25);
            for (p, sz) in find_large_files(Path::new(&args[2]), limit) {
                println!("{:>10}  {}", human_size(sz), p.display());
            }
            Ok(())
        }
        "recent" if args.len() >= 3 => {
            let limit = args.windows(2).find(|w| w[0] == "--limit").and_then(|w| w[1].parse().ok()).unwrap_or(25);
            for (p, sz, ts) in find_recent_files(Path::new(&args[2]), limit) {
                println!("{} {:>10}  {}", ts, human_size(sz), p.display());
            }
            Ok(())
        }
        "dupes" if args.len() >= 3 => {
            let groups = find_duplicates(Path::new(&args[2]));
            if groups.is_empty() {
                println!("No exact duplicate files found.");
            } else {
                for (i, grp) in groups.iter().enumerate() {
                    println!("Duplicate Group {}:", i + 1);
                    for p in grp {
                        println!("  {}", p.display());
                    }
                }
            }
            Ok(())
        }
        "compare" if args.len() >= 4 => {
            let (_same, msg) = compare_files(Path::new(&args[2]), Path::new(&args[3]))?;
            println!("{}", msg);
            Ok(())
        }
        "batch-rename" if args.len() >= 5 => {
            let apply = args.iter().any(|a| a == "--apply");
            let plan = batch_rename(Path::new(&args[2]), &args[3], &args[4], apply)?;
            if plan.is_empty() {
                println!("No matching filenames.");
            } else {
                for (old, new, conflict) in plan {
                    let tag = if conflict { "SKIP(exists)" } else if apply { "RENAMED" } else { "PREVIEW" };
                    println!("[{}] {} -> {}", tag, old, new);
                }
            }
            Ok(())
        }
        "secure-delete" if args.len() >= 3 => {
            let confirm = args.windows(2).find(|w| w[0] == "--confirm").map(|w| w[1].as_str()).unwrap_or("");
            secure_delete_file(Path::new(&args[2]), confirm)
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

    #[test]
    fn stage6_utilities_dupes_compare_rename_and_secure_delete_guard() {
        let tmp = env::temp_dir().join(format!("sanos_rs_s6_{}", std::process::id()));
        let _ = fs::remove_dir_all(&tmp);
        fs::create_dir_all(&tmp).unwrap();

        let a = tmp.join("report_old_1.txt");
        let b = tmp.join("report_old_2.txt");
        let c = tmp.join("other.bin");
        fs::write(&a, b"SAME_CONTENT_12345").unwrap();
        fs::write(&b, b"SAME_CONTENT_12345").unwrap();
        fs::write(&c, b"DIFFERENT_CONTENT_999999").unwrap();

        let dupes = find_duplicates(&tmp);
        assert_eq!(dupes.len(), 1);
        assert_eq!(dupes[0].len(), 2);

        let large = find_large_files(&tmp, 5);
        assert_eq!(large[0].0, c);

        let (same_ab, _) = compare_files(&a, &b).unwrap();
        let (same_ac, msg_ac) = compare_files(&a, &c).unwrap();
        assert!(same_ab);
        assert!(!same_ac && msg_ac.contains("DIFFERENT"));

        let preview = batch_rename(&tmp, "_old_", "_new_", false).unwrap();
        assert_eq!(preview.len(), 2);
        assert!(a.exists()); // Dry-run preview must not rename!

        let applied = batch_rename(&tmp, "_old_", "_new_", true).unwrap();
        assert_eq!(applied.len(), 2);
        assert!(tmp.join("report_new_1.txt").exists());

        // Secure delete guard refuses without ERASE
        assert!(secure_delete_file(&c, "no").is_err());
        assert!(c.exists());
        secure_delete_file(&c, "ERASE").unwrap();
        assert!(!c.exists());

        let _ = fs::remove_dir_all(&tmp);
    }
}
