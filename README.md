# SanOS 1.5

**A lightweight, Windows 11-inspired, 100% Free & Open-Source Linux operating system based on Debian 13 Stable (`trixie`, `x86_64`) with unified Linux, Windows (Wine/Proton), and Android (Waydroid) application & gaming support.**

## Deliverables Produced

| Deliverable | Path | Status |
|-------------|------|--------|
| Bootable Hybrid BIOS + UEFI ISO | `output/SanOS-1.0-amd64.iso` | Built & verified (QEMU BIOS boot verified in v1.1; v1.5 rebuilt) |
| Native Windows Installer (`.exe`) | `output/SanOS-Setup.exe` | Cross-compiled PE32+ x86-64 in Rust (359 KB) + unit-tested |
| Checksums | `output/SHA256SUMS` | Generated SHA-256 digests |
| Local `.deb` Package Repo | `output/debs/*.deb` + `Packages.gz` | All 8 SanOS `.deb` packages built & installed cleanly (`sanos-store 2.0.0`, `sanos-centres 1.2.0`) |
| High-Performance Rust File Manager Engine | `crates/sanos-files-rs/` -> `/usr/bin/sanos-files-rs` | Built (native x86_64) + 3/3 unit tests (incl. `.apk` validation) |
| Architecture & Expansion Plan | `docs/ARCHITECTURE.md`, `docs/EXPANSION_ARCHITECTURE.md` | Complete |
| FOSS Licence Audit | `docs/LICENSES.md`, `LICENSE` (MIT) | 100% DFSG `main`, zero non-free/contrib packages |
| Hardware Compatibility & Limitations | `docs/HARDWARE_COMPATIBILITY.md`, `docs/KNOWN_LIMITATIONS.md` | Complete |
| Testing Report | `docs/TESTING_REPORT.md` | Complete |
| User & Build Guide | `docs/USER_GUIDE.md` | Complete |

## Key Features

- **100% Free & Open-Source**: Debian 13 `main` only (zero `contrib`/`non-free` packages, zero paid APIs/SDKs/subscriptions, original Fluent SVG vector icons/wallpapers/sounds, zero emojis enforced by automated tests).
- **Universal Windows App & Gaming Support (`sanos-win-installer`, `sanos-win-launch`, `sanos_win_compat.py`)**: Real PE32/PE32+/MSI header & Authenticode inspector, isolated 32-bit/64-bit Wine prefix manager (safe deletion with save-data backup), Wine/Proton/DXVK/VKD3D-Proton launch builder (refuses root!), anti-cheat/DRM honesty advisories, `.exe`/`.msi` MIME association, Start menu integration (`Launch`/`Fullscreen`/`Configure`), File Manager right-click options, dedicated **Windows Apps** section in `sanos-settings`, and upgraded **Gaming Centre**.
- **SanOS App Store 2.0 (`sanos-store` & `sanos_store_backend.py`)**: Commercial Fluent 2 unified library spanning **Linux** (Debian APT, Flatpak/Flathub, AppImage, local `.deb`), **Windows** (Wine/Proton apps & non-Steam games), and **Android** (Waydroid, APK, F-Droid, honest Google Play/GMS diagnostics). Includes Universal Search, platform filters, cross-source deduplication, installation history, real progress bars, cancellation, disk caching, offline mode, and low-resource mode.
- **Windows 11-Inspired Desktop (`sanos-shell`)**: Centered taskbar, unified Start Menu across all 3 platforms with Universal Search, virtual desktops (4 workspaces), window snapping (`Super+Left/Right/Up/Down`), Clipboard History (`Super+V`, local-only), live Widgets panel (`Super+W`), Quick Settings, Notification Center, and desktop shortcuts.
- **macOS-Inspired Animation Engine (`sanos-animctl` & `sanos-mission-control`)**: Smooth GPU-aware transitions (`picom` GLX `dual_kawase` blur vs `picom-lite.conf` XRender fallback), restrained dock magnification and launch feedback, monotonic easing curves, Mission Control-style virtual desktop overview (`Super+Tab`), automatic low-end hardware scaling, and explicit **Reduce Motion** toggle synced with Power Saver.
- **Native APK Installation (`sanos-apk-installer` & `sanos-android-launch`)**: Pure-Python AXML parser + ZIP/ABI/signature inspection, `.apk` MIME association, double-click / right-click / drag-and-drop installation from the Rust-powered File Manager, mandatory user confirmation, real Waydroid package management, auto `.desktop` launcher registration, and windowed/fullscreen Android app launching.
- **Wayland + X11 Fallback**: `labwc` (Wayland, rounded corners) primary + `openbox` (X11) fallback.
- **File Managers**: `sanos-files` (GTK3 multi-tab GUI with USB mounts, preview incl. APK metadata/icon, `.exe`/`.msi`/`.deb`/`.AppImage` integration, ZIP with Zip Slip guard, DnD, `chmod`) + `sanos-files-rs` (native Rust search, checksum, copy, move, Trash, POSIX & APK inspection engine).
- **Centralized Settings (17 sections) & 7 System Centres**: `sanos-settings` (incl. Animation quality, Reduce Motion & **Windows Apps / Wine Prefixes**) + `sanos-updates`, `sanos-recovery`, `sanos-backup` (real `rsync`), `sanos-drivers`, `sanos-privacy`, optional `sanos-android-centre`, and `sanos-gaming-centre`.
- **Low-End Hardware Ready**: `zram-tools` (`zstd` 50% RAM), sysctl tuning, Firefox ESR low-RAM defaults, 3 performance modes (`Power Saver`, `Balanced`, `Performance`).
- **Native Windows Setup (`SanOS-Setup.exe`)**: Downloads & verifies ISO via built-in FIPS 180-4 SHA-256, safe dual-boot preflight checks, bootable USB writer requiring explicit `ERASE` confirmation.
- **Live-to-Disk OS Installer (`sanos-installer`)**: Language, keyboard, timezone, user creation, safe disk selection protecting live medium, automatic & manual partitioning, explicit confirmation, real ext4 + GRUB (BIOS & UEFI) install.

## Rebuilding Everything

```bash
/usr/bin/python3 scripts/generate-assets.py
cargo build --release --manifest-path crates/sanos-files-rs/Cargo.toml
cargo build --release --target x86_64-pc-windows-gnu --manifest-path windows/sanos-setup/Cargo.toml
./build/build-iso.sh
```
