//! SanOS Setup — Native Windows installer, ISO verifier, USB writer & dual-boot prep.
//! Strict safety rules: never modifies disks or Windows partitions without explicit confirmation.

mod sha256;

use std::env;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

const DEFAULT_ISO_NAME: &str = "SanOS-1.0-amd64.iso";
const MIN_FREE_DUALBOOT_GB: u64 = 25;

#[derive(Debug, PartialEq)]
pub enum InstallMode {
    AlongsideWindows,
    ReplaceWindows,
    AnotherDrive,
    BootableUsbOnly,
}

#[derive(Debug)]
pub struct PreflightReport {
    pub is_windows: bool,
    pub secure_boot: String,
    pub bitlocker: String,
    pub fast_startup: String,
    pub partition_style: String,
    pub disk_summary: String,
}

pub fn parse_sha256sums(content: &str, filename: &str) -> Option<String> {
    for line in content.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let mut parts = trimmed.split_whitespace();
        let hash = parts.next()?;
        let name = parts.next()?.trim_start_matches('*');
        if hash.len() == 64 && (name == filename || name.ends_with(filename)) {
            return Some(hash.to_ascii_lowercase());
        }
    }
    None
}

pub fn verify_iso(iso_path: &Path, expected_hash: &str) -> io::Result<bool> {
    let actual = sha256::hash_file(iso_path, true)?;
    println!("Expected SHA-256: {}", expected_hash.to_ascii_lowercase());
    println!("Actual   SHA-256: {}", actual);
    Ok(actual == expected_hash.to_ascii_lowercase())
}

pub fn require_erase_confirmation(typed: &str) -> bool {
    typed.trim() == "ERASE"
}

fn run_powershell(script: &str) -> String {
    if cfg!(windows) {
        let out = Command::new("powershell")
            .args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script])
            .output();
        if let Ok(o) = out {
            return String::from_utf8_lossy(&o.stdout).trim().to_string();
        }
    }
    "(Not running on Windows — dry-run/inspection mode)".to_string()
}

pub fn gather_preflight() -> PreflightReport {
    if !cfg!(windows) {
        return PreflightReport {
            is_windows: false,
            secure_boot: "Unknown (Linux host)".into(),
            bitlocker: "Unknown (Linux host)".into(),
            fast_startup: "Unknown (Linux host)".into(),
            partition_style: "GPT (simulated for non-Windows test)".into(),
            disk_summary: "Run on Windows 10/11 to inspect physical disks via Get-Disk.".into(),
        };
    }
    let secure_boot = run_powershell("try { Confirm-SecureBootUEFI } catch { 'BIOS/Legacy or Unavailable' }");
    let bitlocker = run_powershell("try { (Get-BitLockerVolume -MountPoint C:).VolumeStatus } catch { 'Check via manage-bde -status' }");
    let fast_startup = run_powershell("try { $v=(Get-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Power').HiberbootEnabled; if ($v -eq 1) {'ENABLED (recommend disabling before dual-boot)'} else {'Disabled'} } catch { 'Unknown' }");
    let partition_style = run_powershell("try { (Get-Disk | Where-Object IsBoot -eq $true).PartitionStyle } catch { 'Unknown' }");
    let disk_summary = run_powershell("Get-Disk | Select-Object Number,FriendlyName,@{N='SizeGB';E={[math]::Round($_.Size/1GB,1)}},BusType,PartitionStyle | Format-Table -AutoSize | Out-String");
    PreflightReport {
        is_windows: true,
        secure_boot,
        bitlocker,
        fast_startup,
        partition_style,
        disk_summary,
    }
}

pub fn list_usb_drives() -> String {
    if !cfg!(windows) {
        return "USB enumeration requires Windows (PowerShell Get-Disk where BusType -eq USB).".into();
    }
    run_powershell("Get-Disk | Where-Object { $_.BusType -eq 'USB' -and $_.IsBoot -eq $false -and $_.IsSystem -eq $false } | Select-Object Number,FriendlyName,@{N='SizeGB';E={[math]::Round($_.Size/1GB,1)}},OperationalStatus | Format-Table -AutoSize | Out-String")
}

pub fn write_iso_to_device(iso_path: &Path, device_path: &str, confirmation: &str, dry_run: bool) -> io::Result<()> {
    if !require_erase_confirmation(confirmation) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Refusing to write: explicit confirmation 'ERASE' was not provided.",
        ));
    }
    let meta = fs::metadata(iso_path)?;
    if meta.len() < 1024 * 1024 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "ISO file is too small to be valid."));
    }
    if dry_run {
        println!("[DRY-RUN] Verified write plan: {} ({} MB) -> {}", iso_path.display(), meta.len() / (1024 * 1024), device_path);
        println!("[DRY-RUN] Zero bytes written. Target preserved.");
        return Ok(());
    }
    if cfg!(windows) && !device_path.starts_with(r"\\.\PhysicalDrive") {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "Windows target must be \\\\.\\PhysicalDriveN (USB drive only)."));
    }
    let mut src = File::open(iso_path)?;
    let mut dst = OpenOptions::new().write(true).open(device_path)?;
    let mut buf = vec![0u8; 4 * 1024 * 1024];
    let total = meta.len();
    let mut written: u64 = 0;
    loop {
        let n = src.read(&mut buf)?;
        if n == 0 {
            break;
        }
        dst.write_all(&buf[..n])?;
        written += n as u64;
        let pct = (written * 100) / total;
        eprint!("\rWriting bootable USB: {}% ({} / {} MB)", pct, written / (1024 * 1024), total / (1024 * 1024));
    }
    dst.flush()?;
    eprintln!("\nUSB write completed successfully!");
    Ok(())
}

pub fn save_migration_plan(out_path: &Path, mode: InstallMode, iso_path: &Path, preflight: &PreflightReport) -> io::Result<()> {
    let mode_str = match mode {
        InstallMode::AlongsideWindows => "alongside-windows",
        InstallMode::ReplaceWindows => "replace-windows",
        InstallMode::AnotherDrive => "another-drive",
        InstallMode::BootableUsbOnly => "bootable-usb-only",
    };
    let json = format!(
        "{{\n  \"installer\": \"SanOS Setup 1.1.0\",\n  \"mode\": \"{}\",\n  \"iso\": \"{}\",\n  \"min_free_gb_recommended\": {},\n  \"secure_boot\": \"{}\",\n  \"bitlocker\": \"{}\",\n  \"fast_startup\": \"{}\",\n  \"partition_style\": \"{}\",\n  \"windows_data_modified\": false,\n  \"next_steps\": [\n    \"Verify SHA-256 checksum before booting USB\",\n    \"If dual-booting: disable Windows Fast Startup (powercfg /h off) and shrink NTFS safely via Disk Management\",\n    \"Boot from the prepared SanOS USB drive and run Install SanOS\"\n  ]\n}}\n",
        mode_str,
        iso_path.display().to_string().replace('\\', "\\\\"),
        MIN_FREE_DUALBOOT_GB,
        preflight.secure_boot.replace('"', "'"),
        preflight.bitlocker.replace('"', "'"),
        preflight.fast_startup.replace('"', "'"),
        preflight.partition_style.replace('"', "'"),
    );
    fs::write(out_path, json)
}

fn download_file(url: &str, dest: &Path) -> io::Result<()> {
    println!("Downloading {} -> {}", url, dest.display());
    if cfg!(windows) {
        let status = Command::new("curl.exe")
            .args(["-fL", "--progress-bar", "-o", &dest.to_string_lossy(), url])
            .status()?;
        if !status.success() {
            return Err(io::Error::new(io::ErrorKind::Other, "Download failed via curl.exe"));
        }
        return Ok(());
    }
    let status = Command::new("curl")
        .args(["-fL", "-o", &dest.to_string_lossy(), url])
        .status()?;
    if !status.success() {
        return Err(io::Error::new(io::ErrorKind::Other, "Download failed via curl"));
    }
    Ok(())
}

fn read_line_trimmed() -> String {
    let mut s = String::new();
    let _ = io::stdin().read_line(&mut s);
    s.trim().to_string()
}

fn print_banner() {
    println!("============================================================");
    println!("  SanOS Setup 1.1.0 — Windows 11-Inspired Linux Installer");
    println!("  100% Free & Open Source | Safe Dual-Boot & USB Creator");
    println!("============================================================");
}

pub fn require_stage_confirmation(typed: &str) -> bool {
    typed.trim() == "STAGE"
}

pub fn require_cleanup_confirmation(typed: &str) -> bool {
    typed.trim() == "CLEANUP"
}

/// Verify the first `expected_len` bytes of a written USB device match the source ISO SHA-256.
pub fn verify_written_device(iso_path: &Path, device_path: &str) -> io::Result<bool> {
    let expected = sha256::hash_file(iso_path, false)?;
    let size = fs::metadata(iso_path)?.len();
    let f = File::open(device_path)?;
    let mut taken = f.take(size);
    let mut buf = vec![0u8; 4 * 1024 * 1024];
    let hasher_file = if size <= 64 * 1024 * 1024 {
        let mut raw = Vec::new();
        taken.read_to_end(&mut raw)?;
        sha256::hash_bytes(&raw)
    } else {
        // For full ~1 GB ISOs, stream bounded bytes to temp file and verify SHA-256
        let tmp = std::env::temp_dir().join("sanos-usb-readback.check");
        let mut out = File::create(&tmp)?;
        loop {
            let n = taken.read(&mut buf)?;
            if n == 0 {
                break;
            }
            out.write_all(&buf[..n])?;
        }
        out.flush()?;
        let h = sha256::hash_file(&tmp, false)?;
        let _ = fs::remove_file(&tmp);
        h
    };
    println!("ISO SHA-256     : {}", expected);
    println!("USB Readback    : {}", hasher_file);
    Ok(hasher_file == expected)
}

/// Safely prepare a USB-free temporary installation environment on the internal disk.
/// Never silently modifies Windows boot files or partitions, and never deletes temp files prematurely.
pub fn prepare_usbfree_staging(
    iso_path: &Path,
    expected_sha256: &str,
    staging_dir: &Path,
    confirmation: &str,
    preflight: &PreflightReport,
    dry_run: bool,
) -> io::Result<()> {
    if !require_stage_confirmation(confirmation) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Refusing to stage USB-free environment: explicit confirmation 'STAGE' was not provided.",
        ));
    }
    let meta = fs::metadata(iso_path)?;
    if meta.len() < 1024 * 1024 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "ISO file is too small to be valid."));
    }
    if !expected_sha256.is_empty() && !verify_iso(iso_path, expected_sha256)? {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "ISO failed SHA-256 verification. Aborting USB-free staging.",
        ));
    }

    fs::create_dir_all(staging_dir)?;
    let recovery_txt = format!(
        "SanOS Setup 2.0 — USB-Free Staging Recovery Guide\n\
         ==================================================\n\
         Temporary staging directory: {}\n\
         Secure Boot status         : {}\n\
         BitLocker status           : {}\n\
         Fast Startup status        : {}\n\
         Partition style            : {}\n\n\
         IMPORTANT SAFEGUARDS:\n\
         1. If BitLocker is enabled, back up your 48-digit BitLocker Recovery Key BEFORE rebooting.\n\
         2. USB-free booting is NOT supported on every firmware configuration. If your PC blocks it,\n\
            use Method B (Create bootable SanOS USB) instead.\n\
         3. Secure Boot may need to be temporarily disabled or configured to allow unsigned EFI images.\n\n\
         IF INSTALLATION IS INTERRUPTED — RESTORE WINDOWS BOOT IMMEDIATELY:\n\
         1. Hold Shift while clicking Restart -> Troubleshoot -> Command Prompt (or boot Windows).\n\
         2. Run: bcdedit /enum firmware\n\
         3. Remove only the temporary SanOS entry (keep Windows Boot Manager intact!):\n\
            bcdedit /delete {{SANOS_TEMP_GUID}}\n\
         4. Do NOT delete {} until final SanOS installation completes and boots cleanly.\n",
        staging_dir.display(),
        preflight.secure_boot,
        preflight.bitlocker,
        preflight.fast_startup,
        preflight.partition_style,
        staging_dir.display(),
    );
    fs::write(staging_dir.join("RECOVERY.txt"), recovery_txt)?;

    let ps1 = format!(
        "# SanOS Setup 2.0 — Guided Temporary Boot Entry Script\n\
         # Review carefully and run as Administrator ONLY after backing up BitLocker recovery key.\n\
         # Never overwrites Windows Boot Manager.\n\
         Write-Host 'Checking current BCD boot entries...'\n\
         bcdedit /enum\n\
         Write-Host 'Staging directory: {}'\n\
         Write-Host 'Copy EFI boot loader from ISO and create a temporary SanOS Installer entry using bcdedit /copy /d \"SanOS Installer\"'\n\
         Write-Host 'See RECOVERY.txt for immediate rollback instructions.'\n",
        staging_dir.display(),
    );
    fs::write(staging_dir.join("stage-boot-entry.ps1"), ps1)?;

    let manifest = format!(
        "{{\n  \"installer\": \"SanOS Setup 2.0.0\",\n  \"method\": \"usb-free-staging\",\n  \"iso\": \"{}\",\n  \"iso_size_bytes\": {},\n  \"verified_sha256\": \"{}\",\n  \"windows_boot_modified\": false,\n  \"dry_run\": {}\n}}\n",
        iso_path.display().to_string().replace('\\', "\\\\"),
        meta.len(),
        expected_sha256.to_ascii_lowercase(),
        dry_run,
    );
    fs::write(staging_dir.join("staging-manifest.json"), manifest)?;

    if !dry_run {
        let dest_iso = staging_dir.join(DEFAULT_ISO_NAME);
        if iso_path != dest_iso.as_path() {
            fs::copy(iso_path, &dest_iso)?;
        }
    }
    println!("USB-free staging prepared at {} (Windows boot files untouched).", staging_dir.display());
    println!("Review RECOVERY.txt and stage-boot-entry.ps1 before restarting.");
    Ok(())
}

/// Remove temporary USB-free staging files only after explicit CLEANUP confirmation.
pub fn cleanup_usbfree_staging(staging_dir: &Path, confirmation: &str) -> io::Result<()> {
    if !require_cleanup_confirmation(confirmation) {
        return Err(io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Refusing to delete temporary installer files without explicit 'CLEANUP' confirmation.",
        ));
    }
    if staging_dir.exists() {
        fs::remove_dir_all(staging_dir)?;
    }
    Ok(())
}

fn interactive_menu() {
    print_banner();
    let pre = gather_preflight();
    println!("\nSystem Preflight:");
    println!("  Secure Boot     : {}", pre.secure_boot);
    println!("  BitLocker       : {}", pre.bitlocker);
    println!("  Fast Startup    : {}", pre.fast_startup);
    println!("  Partition Style : {}", pre.partition_style);

    println!("\nChoose an installation method:");
    println!("  1) Download & verify SanOS ISO (SHA-256)");
    println!("  2) Verify an existing local ISO (offline mode)");
    println!("  3) Method A — Install Without USB (Safe Windows staging + recovery guide)");
    println!("  4) Method B — Create & Verify Bootable SanOS USB drive");
    println!("  5) Guided Dual-Boot plan (preserve Windows)");
    println!("  6) Single-Boot / Another-drive migration plan");
    println!("  7) Clean up temporary USB-free staging files");
    println!("  8) Show connected disks & USB drives");
    println!("  0) Exit");
    print!("\nSelect [0-8]: ");
    let _ = io::stdout().flush();

    match read_line_trimmed().as_str() {
        "1" => {
            print!("Enter release ISO URL: ");
            let _ = io::stdout().flush();
            let url = read_line_trimmed();
            print!("Enter SHA256SUMS URL: ");
            let _ = io::stdout().flush();
            let sums_url = read_line_trimmed();
            let iso = PathBuf::from(DEFAULT_ISO_NAME);
            let sums = PathBuf::from("SHA256SUMS");
            if let Err(e) = download_file(&url, &iso).and_then(|_| download_file(&sums_url, &sums)) {
                eprintln!("ERROR: {}", e);
                return;
            }
            if let Ok(content) = fs::read_to_string(&sums) {
                if let Some(exp) = parse_sha256sums(&content, DEFAULT_ISO_NAME) {
                    match verify_iso(&iso, &exp) {
                        Ok(true) => println!("SUCCESS: Cryptographic SHA-256 checksum matches!"),
                        Ok(false) => eprintln!("ABORTED: Checksum mismatch! Do NOT install this file."),
                        Err(e) => eprintln!("ERROR: {}", e),
                    }
                } else {
                    eprintln!("ERROR: Could not find {} in SHA256SUMS.", DEFAULT_ISO_NAME);
                }
            }
        }
        "2" => {
            print!("Path to local ISO: ");
            let _ = io::stdout().flush();
            let iso = PathBuf::from(read_line_trimmed());
            print!("Expected SHA-256 hex digest: ");
            let _ = io::stdout().flush();
            let exp = read_line_trimmed();
            match verify_iso(&iso, &exp) {
                Ok(true) => println!("SUCCESS: ISO verified intact and authentic."),
                Ok(false) => eprintln!("MISMATCH: ISO failed SHA-256 verification!"),
                Err(e) => eprintln!("ERROR: {}", e),
            }
        }
        "3" => {
            println!("\n[Method A — Install Without USB]");
            println!("Notice: If BitLocker is active, save your 48-digit Recovery Key first.");
            println!("Notice: USB-free boot is firmware-dependent. Windows Boot Manager is NOT overwritten.");
            print!("Path to verified SanOS ISO: ");
            let _ = io::stdout().flush();
            let iso = PathBuf::from(read_line_trimmed());
            print!("Expected SHA-256 (or leave blank to skip re-hash): ");
            let _ = io::stdout().flush();
            let exp = read_line_trimmed();
            let stage_dir = if cfg!(windows) { PathBuf::from(r"C:\SanOS-Setup") } else { PathBuf::from("./SanOS-Setup-Staging") };
            print!("Type STAGE to create safe staging files in {}: ", stage_dir.display());
            let _ = io::stdout().flush();
            let conf = read_line_trimmed();
            if let Err(e) = prepare_usbfree_staging(&iso, &exp, &stage_dir, &conf, &pre, false) {
                eprintln!("ABORTED: {}", e);
            }
        }
        "4" => {
            println!("\nDetected removable USB drives:\n{}", list_usb_drives());
            print!("Path to verified ISO: ");
            let _ = io::stdout().flush();
            let iso = PathBuf::from(read_line_trimmed());
            print!("Target device (e.g. \\\\.\\PhysicalDrive1): ");
            let _ = io::stdout().flush();
            let dev = read_line_trimmed();
            print!("Type ERASE to permanently wipe {}: ", dev);
            let _ = io::stdout().flush();
            let conf = read_line_trimmed();
            match write_iso_to_device(&iso, &dev, &conf, false) {
                Ok(()) => {
                    println!("Verifying written USB data...");
                    match verify_written_device(&iso, &dev) {
                        Ok(true) => println!("VERIFIED: Bootable USB matches ISO checksum!"),
                        Ok(false) => eprintln!("WARNING: Readback mismatch! Do NOT boot this USB; retry write."),
                        Err(e) => eprintln!("Note: Post-write readback unavailable ({}).", e),
                    }
                }
                Err(e) => eprintln!("ABORTED: {}", e),
            }
        }
        "5" => {
            let plan = PathBuf::from("sanos-dualboot-plan.json");
            let _ = save_migration_plan(&plan, InstallMode::AlongsideWindows, Path::new(DEFAULT_ISO_NAME), &pre);
            println!("\nSaved safe dual-boot plan to {}", plan.display());
            println!("Windows and personal files were NOT modified.");
            println!("Recommended steps:\n  1. Disable Fast Startup (powercfg /h off)\n  2. Leave >= {} GB unallocated space in Disk Management\n  3. Use Method A (USB-free) or Method B (USB) to launch the SanOS installer.", MIN_FREE_DUALBOOT_GB);
        }
        "6" => {
            let plan = PathBuf::from("sanos-replace-plan.json");
            let _ = save_migration_plan(&plan, InstallMode::ReplaceWindows, Path::new(DEFAULT_ISO_NAME), &pre);
            println!("Saved migration plan to {}. No disk changes performed from Windows.", plan.display());
        }
        "7" => {
            let stage_dir = if cfg!(windows) { PathBuf::from(r"C:\SanOS-Setup") } else { PathBuf::from("./SanOS-Setup-Staging") };
            print!("Type CLEANUP to remove {} (only after SanOS installs cleanly): ", stage_dir.display());
            let _ = io::stdout().flush();
            let conf = read_line_trimmed();
            match cleanup_usbfree_staging(&stage_dir, &conf) {
                Ok(()) => println!("Temporary staging directory removed."),
                Err(e) => eprintln!("ABORTED: {}", e),
            }
        }
        "8" => {
            println!("\n{}\n{}", pre.disk_summary, list_usb_drives());
        }
        _ => println!("Exiting SanOS Setup. No changes made."),
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() == 1 {
        interactive_menu();
        return;
    }
    match args[1].as_str() {
        "--version" => println!("SanOS Setup 2.0.0"),
        "--preflight" => {
            let p = gather_preflight();
            println!("SecureBoot={} BitLocker={} FastStartup={} Style={}", p.secure_boot, p.bitlocker, p.fast_startup, p.partition_style);
        }
        "--verify" if args.len() >= 4 => {
            match verify_iso(Path::new(&args[2]), &args[3]) {
                Ok(true) => println!("VERIFY_OK"),
                Ok(false) => { eprintln!("VERIFY_MISMATCH"); std::process::exit(1); }
                Err(e) => { eprintln!("ERROR: {}", e); std::process::exit(1); }
            }
        }
        "--stage-usbfree" if args.len() >= 4 => {
            let dry = args.iter().any(|a| a == "--dry-run");
            let conf = args.windows(2).find(|w| w[0] == "--confirm").map(|w| w[1].as_str()).unwrap_or("");
            let exp = args.windows(2).find(|w| w[0] == "--sha256").map(|w| w[1].as_str()).unwrap_or("");
            let pre = gather_preflight();
            if let Err(e) = prepare_usbfree_staging(Path::new(&args[2]), exp, Path::new(&args[3]), conf, &pre, dry) {
                eprintln!("ERROR: {}", e);
                std::process::exit(2);
            }
        }
        "--write-usb" if args.len() >= 4 => {
            let dry = args.iter().any(|a| a == "--dry-run");
            let conf = args.windows(2).find(|w| w[0] == "--confirm").map(|w| w[1].as_str()).unwrap_or("");
            if let Err(e) = write_iso_to_device(Path::new(&args[2]), &args[3], conf, dry) {
                eprintln!("ERROR: {}", e);
                std::process::exit(2);
            }
        }
        "--dualboot-plan" if args.len() >= 3 => {
            let pre = gather_preflight();
            if let Err(e) = save_migration_plan(Path::new(&args[2]), InstallMode::AlongsideWindows, Path::new(DEFAULT_ISO_NAME), &pre) {
                eprintln!("ERROR: {}", e);
                std::process::exit(1);
            }
            println!("PLAN_SAVED: {}", args[2]);
        }
        _ => {
            print_banner();
            println!("Usage: SanOS-Setup [--preflight | --verify <iso> <sha256> | --stage-usbfree <iso> <dir> --confirm STAGE [--sha256 <hex>] [--dry-run] | --write-usb <iso> <dev> --confirm ERASE [--dry-run] | --dualboot-plan <out.json>]");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_known_vectors() {
        assert_eq!(sha256::hash_bytes(b""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        assert_eq!(sha256::hash_bytes(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        let long = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
        assert_eq!(sha256::hash_bytes(long.as_bytes()), "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    }

    #[test]
    fn parses_sha256sums_correctly() {
        let sample = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad *SanOS-1.0-amd64.iso\n";
        assert_eq!(
            parse_sha256sums(sample, "SanOS-1.0-amd64.iso").unwrap(),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }

    #[test]
    fn blocks_write_without_erase_confirmation() {
        let err = write_iso_to_device(Path::new("/nonexistent.iso"), "/dev/null", "yes", true).unwrap_err();
        assert_eq!(err.kind(), io::ErrorKind::PermissionDenied);
    }

    #[test]
    fn blocks_usbfree_stage_without_confirmation() {
        let pre = gather_preflight();
        let err = prepare_usbfree_staging(Path::new("/nonexistent.iso"), "", Path::new("/tmp/sanos-no-stage"), "yes", &pre, true).unwrap_err();
        assert_eq!(err.kind(), io::ErrorKind::PermissionDenied);
    }

    #[test]
    fn prepares_and_cleans_usbfree_staging_safely() {
        let tmp = env::temp_dir().join("sanos-setup-stage-test");
        let _ = fs::remove_dir_all(&tmp);
        fs::create_dir_all(&tmp).unwrap();
        let iso = tmp.join("SanOS-test.iso");
        fs::write(&iso, vec![0u8; 2 * 1024 * 1024]).unwrap();
        let digest = sha256::hash_file(&iso, false).unwrap();
        let stage_dir = tmp.join("stage");
        let pre = gather_preflight();

        prepare_usbfree_staging(&iso, &digest, &stage_dir, "STAGE", &pre, true).unwrap();
        assert!(stage_dir.join("RECOVERY.txt").exists());
        assert!(stage_dir.join("stage-boot-entry.ps1").exists());
        assert!(stage_dir.join("staging-manifest.json").exists());
        let rec = fs::read_to_string(stage_dir.join("RECOVERY.txt")).unwrap();
        assert!(rec.contains("BitLocker"));
        assert!(rec.contains("bcdedit"));

        // Must refuse cleanup without CLEANUP token
        assert!(cleanup_usbfree_staging(&stage_dir, "no").is_err());
        assert!(stage_dir.exists());
        cleanup_usbfree_staging(&stage_dir, "CLEANUP").unwrap();
        assert!(!stage_dir.exists());
        let _ = fs::remove_dir_all(&tmp);
    }
}

