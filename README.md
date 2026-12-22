# SanOS 1.1 ("Aurora")

**A lightweight, Windows 11-inspired, 100% Free & Open-Source Linux operating system based on Debian 13 Stable (`trixie`, `x86_64`).**

## Deliverables Produced

| Deliverable | Path | Status |
|-------------|------|--------|
| Bootable Hybrid BIOS + UEFI ISO | `output/SanOS-1.0-amd64.iso` | Built & QEMU BIOS boot menu visually verified |
| Native Windows Installer (`.exe`) | `output/SanOS-Setup.exe` | Cross-compiled PE32+ x86-64 in Rust (359 KB) + unit-tested |
| Checksums | `output/SHA256SUMS` | Generated SHA-256 digests |
| Local `.deb` Package Repo | `output/debs/*.deb` + `Packages.gz` | All 8 SanOS `.deb` packages built & installed cleanly |
| High-Performance Rust File Manager Engine | `crates/sanos-files-rs/` -> `/usr/bin/sanos-files-rs` | Built (389 KB native x86_64) + unit-tested |
| Architecture & Expansion Plan | `docs/ARCHITECTURE.md`, `docs/EXPANSION_ARCHITECTURE.md` | Complete |
| FOSS Licence Audit | `docs/LICENSES.md`, `LICENSE` (MIT) | 100% DFSG `main`, zero non-free/contrib packages |
| Hardware Compatibility & Limitations | `docs/HARDWARE_COMPATIBILITY.md`, `docs/KNOWN_LIMITATIONS.md` | Complete |
| Testing Report | `docs/TESTING_REPORT.md` | Complete |
| User & Build Guide | `docs/USER_GUIDE.md` | Complete |

## Key Features

- **100% Free & Open-Source**: Debian 13 `main` only (zero `contrib`/`non-free` packages, zero paid APIs/SDKs/subscriptions, original procedurally generated branding/wallpapers/sounds).
- **Windows 11-Inspired Desktop (`sanos-shell`)**: Centered taskbar, Start Menu with Universal Search (apps, files, Settings, SanOS Centres, safe inline calculator), virtual desktops (4 workspaces), window snapping (`Super+Left/Right/Up/Down`), Clipboard History (`Super+V`, local-only, pause/pin), live Widgets panel (`Super+W`, real CPU/RAM/disk/uptime + offline notes), Quick Settings, Notification Center (`org.freedesktop.Notifications` D-Bus daemon + Calendar), and desktop shortcuts.
- **Wayland + X11 Fallback**: `labwc` (Wayland, rounded corners) primary + `openbox` (X11) fallback.
- **File Managers**: `sanos-files` (GTK3 multi-tab GUI with USB mounts, preview, ZIP with Zip Slip guard, DnD, `chmod`) + `sanos-files-rs` (blazing-fast native Rust search, checksum, copy, move, Trash, POSIX engine).
- **Centralized Settings & 7 System Centres**: 16-section `sanos-settings` + `sanos-updates`, `sanos-recovery`, `sanos-backup` (real `rsync`), `sanos-drivers`, `sanos-privacy`, optional `sanos-android-centre` (Waydroid — 0 MB idle), and optional `sanos-gaming-centre` (Mesa/Vulkan, GameMode, MangoHud, Gamescope, Wine, Lutris).
- **Low-End Hardware Ready**: `zram-tools` (`zstd` 50% RAM), sysctl tuning, Firefox ESR low-RAM defaults, 3 performance modes (`Power Saver`, `Balanced`, `Performance`).
- **Native Windows Setup (`SanOS-Setup.exe`)**: Downloads & verifies ISO via built-in FIPS 180-4 SHA-256, safe dual-boot preflight checks (BitLocker/Fast Startup/Secure Boot/GPT), bootable USB writer requiring explicit `ERASE` confirmation.
- **Live-to-Disk OS Installer (`sanos-installer`)**: Language, keyboard, timezone, user creation, safe disk selection protecting live medium, automatic & manual partitioning, explicit confirmation, real ext4 + GRUB (BIOS & UEFI) install.

## Rebuilding Everything

```bash
/usr/bin/python3 scripts/generate-assets.py
cargo build --release --manifest-path crates/sanos-files-rs/Cargo.toml
cargo build --release --target x86_64-pc-windows-gnu --manifest-path windows/sanos-setup/Cargo.toml
./build/build-iso.sh
```
