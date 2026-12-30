# SanOS 1.4

**A lightweight, Windows 11-inspired, 100% Free & Open-Source Linux operating system based on Debian 13 Stable (`trixie`, `x86_64`).**

## Deliverables Produced

| Deliverable | Path | Status |
|-------------|------|--------|
| Bootable Hybrid BIOS + UEFI ISO | `output/SanOS-1.0-amd64.iso` | Built & verified (QEMU BIOS boot verified in v1.1; v1.4 rebuilt) |
| Native Windows Installer (`.exe`) | `output/SanOS-Setup.exe` | Cross-compiled PE32+ x86-64 in Rust (359 KB) + unit-tested |
| Checksums | `output/SHA256SUMS` | Generated SHA-256 digests |
| Local `.deb` Package Repo | `output/debs/*.deb` + `Packages.gz` | All 8 SanOS `.deb` packages built & installed cleanly (`sanos-store` 2.0.0) |
| High-Performance Rust File Manager Engine | `crates/sanos-files-rs/` -> `/usr/bin/sanos-files-rs` | Built (native x86_64) + 3/3 unit tests (incl. `.apk` validation) |
| Architecture & Expansion Plan | `docs/ARCHITECTURE.md`, `docs/EXPANSION_ARCHITECTURE.md` | Complete |
| FOSS Licence Audit | `docs/LICENSES.md`, `LICENSE` (MIT) | 100% DFSG `main`, zero non-free/contrib packages |
| Hardware Compatibility & Limitations | `docs/HARDWARE_COMPATIBILITY.md`, `docs/KNOWN_LIMITATIONS.md` | Complete |
| Testing Report | `docs/TESTING_REPORT.md` | Complete |
| User & Build Guide | `docs/USER_GUIDE.md` | Complete |

## Key Features

- **100% Free & Open-Source**: Debian 13 `main` only (zero `contrib`/`non-free` packages, zero paid APIs/SDKs/subscriptions, original Fluent SVG vector icons/wallpapers/sounds, zero emojis enforced by automated tests).
- **SanOS App Store 2.0 (`sanos-store` & `sanos_store_backend.py`)**: Commercial Fluent 2 unified software centre integrating **Debian APT**, **Flatpak / Flathub** (public API v2 + lazy-loaded screenshots + user-scope remote), **AppImage** (ELF + `AI\x02` magic check, FUSE3 fallback, Start-menu `.desktop` integration), **Local `.deb`** (`dpkg-deb` metadata/arch check + APT install), **Android via Waydroid & F-Droid** (open-source catalogue + SHA-256 verified APK handoff to `sanos-apk-installer`), and honest **Google Play Store / GMS Compatibility Diagnostics** (never redistributes proprietary Google APKs or bypasses Play Integrity). Features cross-source deduplication, real progress bars, cancelable operations, disk caching, offline mode, and low-resource mode.
- **Windows 11-Inspired Desktop (`sanos-shell`)**: Centered taskbar, Start Menu with Universal Search (apps, files, Settings, SanOS Centres, App Store 2.0, APK Installer, Mission Control, safe inline calculator), virtual desktops (4 workspaces), window snapping (`Super+Left/Right/Up/Down`), Clipboard History (`Super+V`, local-only, pause/pin), live Widgets panel (`Super+W`, real CPU/RAM/disk/uptime + offline notes), Quick Settings, Notification Center (`org.freedesktop.Notifications` D-Bus daemon + Calendar), and desktop shortcuts.
- **macOS-Inspired Animation Engine (`sanos-animctl` & `sanos-mission-control`)**: Smooth GPU-aware transitions (`picom` GLX `dual_kawase` blur vs `picom-lite.conf` XRender fallback), restrained dock magnification and launch feedback, monotonic easing curves (no bounce overshoot), Mission Control-style virtual desktop overview (`Super+Tab`), automatic low-end hardware scaling, and explicit **Reduce Motion** toggle synced with Power Saver.
- **Native APK Installation (`sanos-apk-installer` & `sanos-android-launch`)**: Pure-Python AXML parser + ZIP/ABI/signature inspection, `.apk` MIME association (`application/vnd.android.package-archive`), double-click / right-click / drag-and-drop installation from the Rust-powered File Manager, mandatory user confirmation, real Waydroid package management (`install`/`remove`/`list`) with streaming logs, auto `.desktop` launcher registration, and windowed/fullscreen Android app launching.
- **Wayland + X11 Fallback**: `labwc` (Wayland, rounded corners) primary + `openbox` (X11) fallback.
- **File Managers**: `sanos-files` (GTK3 multi-tab GUI with USB mounts, preview incl. APK metadata/icon, `.deb`/`AppImage` store launch, ZIP with Zip Slip guard, DnD, `chmod`) + `sanos-files-rs` (blazing-fast native Rust search, checksum, copy, move, Trash, POSIX & APK inspection engine).
- **Centralized Settings & 7 System Centres**: 16-section `sanos-settings` (incl. Animation quality & Reduce Motion) + `sanos-updates`, `sanos-recovery`, `sanos-backup` (real `rsync`), `sanos-drivers`, `sanos-privacy`, optional `sanos-android-centre` (Waydroid — 0 MB idle), and optional `sanos-gaming-centre` (Mesa/Vulkan, GameMode, MangoHud, Gamescope, Wine, Lutris).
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
