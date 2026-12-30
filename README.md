# SanOS 1.7

**A lightweight, Windows 11 + macOS-inspired, 100% Free & Open-Source Linux operating system based on Debian 13 Stable (`trixie`, `x86_64`) with unified Linux, Windows (Wine/Proton), and Android (Waydroid) application & gaming support, original glass-and-light branding, universal dual/single-boot installation, and Stage 6 Everyday Utilities & Intelligent Update Center.**

## Deliverables Produced

| Deliverable | Path | Status |
|-------------|------|--------|
| Bootable Hybrid BIOS + UEFI ISO | `output/SanOS-1.0-amd64.iso` | Built & verified (QEMU BIOS boot verified in v1.1; v1.7 rebuilt) |
| Native Windows Installer (`.exe`) | `output/SanOS-Setup.exe` | Cross-compiled PE32+ x86-64 in Rust `v2.0.0` (381 KB, USB-free staging + post-write USB verify, 5/5 tests) |
| Checksums | `output/SHA256SUMS` | Generated SHA-256 digests |
| Local `.deb` Package Repo | `output/debs/*.deb` + `Packages.gz` | All 8 SanOS `.deb` packages built & installed cleanly (`branding 1.2.0`, `desktop/files/settings/centres 1.3.0`, `installer 2.0.0`, `store 2.0.0`) |
| High-Performance Rust File Manager Engine | `crates/sanos-files-rs/` -> `/usr/bin/sanos-files-rs` | Built `v1.3.0` (498 KB native x86_64) + 4/4 unit tests (`du-tree`, `large`, `recent`, `dupes`, `compare`, `batch-rename`, `secure-delete`, `apk-info`) |
| Architecture & Expansion Plan | `docs/ARCHITECTURE.md`, `docs/EXPANSION_ARCHITECTURE.md` | Complete |
| FOSS Licence Audit | `docs/LICENSES.md`, `LICENSE` (MIT) | 100% DFSG `main`, zero non-free/contrib packages |
| Hardware Compatibility & Limitations | `docs/HARDWARE_COMPATIBILITY.md`, `docs/KNOWN_LIMITATIONS.md` | Complete |
| Testing Report | `docs/TESTING_REPORT.md` | Complete |
| Changelog | [`CHANGELOG.md`](CHANGELOG.md) | `v1.1.0` – `v1.7.0` |
| User & Build Guide | `docs/USER_GUIDE.md` | Complete |

## Key Features

- **100% Free & Open-Source**: Debian 13 `main` only (zero `contrib`/`non-free` packages, zero paid APIs/SDKs/subscriptions, original Fluent SVG vector icons/wallpapers/sounds, zero emojis enforced by automated tests).
- **Original 8-Variant Logo Suite & Upgraded Plymouth Boot/Shutdown (`sanos-branding 1.2.0`)**: Completely original geometric glass-and-light `"S"` prism (`primary`, `symbol`, `mono`, `light`, `dark`, `app`, `splash`, `installer` as SVGs + multi-res PNGs), Plymouth boot fade-in/light-sweep/geometric dots & restrained shutdown fade, plus Animation speed (`0.5x-1.5x`), Blur intensity (`0-10`), and Boot/Shutdown animation toggles in Settings.
- **Universal Installer Ecosystem (`sanos-installer 2.0.0`, `SanOS-Setup.exe 2.0.0`, `sanos-linux-migrate`)**:
  - **Method A (Windows, USB-Free)**: `SanOS-Setup.exe` downloads & SHA-256 verifies ISO, checks UEFI/BIOS/BitLocker/Secure Boot, safely stages temporary boot environment with `RECOVERY.txt` & `stage-boot-entry.ps1` (never alters Windows boot files silently; requires `STAGE` / `CLEANUP`).
  - **Method B (Bootable USB)**: Explicit `ERASE` confirmation + post-write SHA-256 readback verification.
  - **Method C (Existing Linux)**: Graphical `sanos-linux-migrate` launcher with firmware/`lsblk`/`os-prober` inspection, SHA-256 ISO verify, read-only GRUB loopback preview, and honest limitations.
  - **Liquid-Glass Wizard (`sanos-installer`)**: Accessibility options on Welcome, **Dual Boot** (preserves Windows/OS & EFI, configurable GRUB default & timeout), **Single Boot** (stable `/dev/disk/by-id/...`, double-confirm `ERASE`), **Manual** (`/home`, ZRAM/swapfile, `ext4`/`btrfs`/`xfs`), optional LUKS2 guard, `/var/log/sanos-install.log`, post-install bootloader verification, and **Repair Bootloader** mode.
- **Stage 6 — Intelligent Update Center (`sanos-updates` & `sanos_update_backend.py`)**: Non-root liquid-glass dashboard (version/build/kernel, last check, free disk, GPG audit), categorized **System / Security / Application** updates (APT + Flatpak + honest AppImage/Android/Windows notes), resumable downloads (`Pause Download`), configurable check schedule (daily/weekly/manual, never auto-reboots), honest pre-update recovery points (package-state backup vs real snapshot), real `/var/log/dpkg.log` history, error remediation, notifications, and sanitized diagnostic export.
- **Stage 6 — Everyday Desktop Utilities**:
  - **Advanced Clipboard Manager (`sanos-clipboard`, `Win+V`)**: Local-only (`0600`), text + PNG image history, search, pin, delete item, history limit, and privacy-sensitive app exclusions.
  - **Notification & Focus Center (`sanos-shell` + `sanos_focus.py`)**: Do Not Disturb, Focus Timer (`25m/45m/60m`), Quiet Hours (`22:00-07:00`), grouped notifications by app with per-app mute, Clear All, Calendar, and Settings shortcut.
  - **Accessibility Center (`sanos-settings`)**: High contrast, large text (`100%-150%`), cursor size (`24-48 px`), keyboard navigation, reduced motion, visual notification alerts, and native tool launchers (`orca`, `onboard`, `kmag`/`xmag`).
  - **Network & Device Center (`sanos-settings`)**: Wi-Fi scan (zero plaintext passwords), VPN profiles, hotspot launcher, network diagnostics & history, CUPS printers, SANE scanners, external storage, and mDNS nearby device discovery.
  - **Advanced File Utilities (`sanos-files` Tools menu + `sanos-files-rs 1.3.0`)**: ZIP/TAR/7z archive create & traversal-safe extract, SHA-256/SHA-512/MD5 checksums, Storage Usage Analyzer, Large Files, Recent Files, Duplicate Finder, Batch Rename (preview + collision guard), File Comparison, and 3-pass Secure Delete (explicit `ERASE` guard + SSD/CoW warning).
  - **SanOS Health Assistant (`sanos-health` & `sanos_health.py`)**: Diagnoses startup time, RAM, CPU load, storage/SMART, missing drivers, failed systemd services, network, `dpkg` health, pending security updates, and battery — clearly separating **Detected Problems** from **Advisory Recommendations** + JSON export.
- **All Stages 1-5 Preserved**: Premium Windows 11 + macOS desktop (`sanos-shell`), 25 editable shortcuts (`sanos_shortcuts.py`), App Store 2.0 (`sanos-store`), APK Installer (`sanos-apk-installer`), Windows/Wine/Proton compatibility (`sanos-win-installer`/`sanos-win-launch`), Animation Engine (`sanos-animctl`/`sanos-mission-control`), `zram-tools`, and 3 performance modes.

## Rebuilding Everything

```bash
/usr/bin/python3 scripts/generate-assets.py
cargo build --release --manifest-path crates/sanos-files-rs/Cargo.toml
cargo build --release --target x86_64-pc-windows-gnu --manifest-path windows/sanos-setup/Cargo.toml
./build/build-iso.sh
```
