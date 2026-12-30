# SanOS 1.6

**A lightweight, Windows 11 + macOS-inspired, 100% Free & Open-Source Linux operating system based on Debian 13 Stable (`trixie`, `x86_64`) with unified Linux, Windows (Wine/Proton), and Android (Waydroid) application & gaming support.**

## Deliverables Produced

| Deliverable | Path | Status |
|-------------|------|--------|
| Bootable Hybrid BIOS + UEFI ISO | `output/SanOS-1.0-amd64.iso` | Built & verified (QEMU BIOS boot verified in v1.1; v1.6 rebuilt) |
| Native Windows Installer (`.exe`) | `output/SanOS-Setup.exe` | Cross-compiled PE32+ x86-64 in Rust (359 KB) + unit-tested |
| Checksums | `output/SHA256SUMS` | Generated SHA-256 digests |
| Local `.deb` Package Repo | `output/debs/*.deb` + `Packages.gz` | All 8 SanOS `.deb` packages built & installed cleanly (`desktop/files/settings 1.2.0`, `centres 1.2.0`, `store 2.0.0`) |
| High-Performance Rust File Manager Engine | `crates/sanos-files-rs/` -> `/usr/bin/sanos-files-rs` | Built (native x86_64) + 3/3 unit tests (incl. `.apk` validation) |
| Architecture & Expansion Plan | `docs/ARCHITECTURE.md`, `docs/EXPANSION_ARCHITECTURE.md` | Complete |
| FOSS Licence Audit | `docs/LICENSES.md`, `LICENSE` (MIT) | 100% DFSG `main`, zero non-free/contrib packages |
| Hardware Compatibility & Limitations | `docs/HARDWARE_COMPATIBILITY.md`, `docs/KNOWN_LIMITATIONS.md` | Complete |
| Testing Report | `docs/TESTING_REPORT.md` | Complete |
| User & Build Guide | `docs/USER_GUIDE.md` | Complete |

## Key Features

- **100% Free & Open-Source**: Debian 13 `main` only (zero `contrib`/`non-free` packages, zero paid APIs/SDKs/subscriptions, original Fluent SVG vector icons/wallpapers/sounds, zero emojis enforced by automated tests).
- **Premium Windows 11 + macOS Desktop (`sanos-shell`)**: Translucent macOS-inspired top panel (toggleable), centered dock with right-click pin/unpin/rearrange/shortcut menus, redesigned Start Menu (Search, Pinned, Recently Installed, Recent files, All Apps, subtle platform tooltips, Favourites, Desktop Shortcuts), `SIGUSR2` IPC (`sanos-shell-cmd`), `Win+R` Run dialog (`sanos-run`), virtual desktops (`sanos-workspacectl`), and Automatic day/night + Light/Dark themes.
- **Complete Windows 11 Shortcuts & Editable Manager (`sanos_shortcuts.py`)**: 25 conflict-checked defaults (`Win+D/E/I/L/R/S/Tab/V/W/Shift+S/PrtSc/Arrows`, `Win+Ctrl+Left/Right/D/F4`, `Alt+Tab/F4`) editable in **Settings -> Keyboard Shortcuts** with live `labwc`/`openbox` XML generation and reload.
- **Universal Windows App & Gaming Support (`sanos-win-installer`, `sanos-win-launch`, `sanos_win_compat.py`)**: Real PE32/PE32+/MSI header & Authenticode inspector, isolated 32-bit/64-bit Wine prefix manager (safe deletion with save-data backup), Wine/Proton/DXVK/VKD3D-Proton launch builder (refuses root!), anti-cheat/DRM honesty advisories, `.exe`/`.msi` MIME association, Start menu integration, File Manager right-click options, dedicated **Windows Apps** section in `sanos-settings`, and upgraded **Gaming Centre**.
- **SanOS App Store 2.0 (`sanos-store` & `sanos_store_backend.py`)**: Commercial Fluent 2 unified library spanning **Linux** (APT, Flatpak/Flathub, AppImage, local `.deb`), **Windows** (Wine/Proton apps & non-Steam games), and **Android** (Waydroid, APK, F-Droid, honest Google Play/GMS diagnostics) with plain-language error remediation (`explain_install_error`), one-click **Open Recovery Centre**, real progress bars, cancellation, disk caching, offline mode, and low-resource mode.
- **Modern File Manager (`sanos-files` + `sanos-files-rs`)**: Tabs, **Split View**, **Grid & List views**, **clickable Breadcrumb bar**, **Undo/Redo (`Ctrl+Z`/`Ctrl+Y`)**, complete Windows 11 shortcuts (`Ctrl+C/X/V/A/F/T/W/Shift+N`, `F2`, `Delete`, `Shift+Delete`, `Alt+Left/Right/Enter`), preview pane incl. APK metadata/icon, `.exe`/`.msi`/`.deb`/`.AppImage`/`.apk` graphical installers, ZIP with Zip Slip guard, USB mounts, DnD, and native Rust engine.
- **macOS-Inspired Animation Engine (`sanos-animctl` & `sanos-mission-control`)**: Smooth GPU-aware transitions, restrained dock magnification, Mission Control (`Win+Tab`), automatic low-end scaling, and explicit **Reduce Motion** toggle synced with Power Saver.
- **Centralized Settings (18 sections) & 7 System Centres**: `sanos-settings` (incl. Auto theme, Top Panel toggle, **Keyboard Shortcuts**, Animation quality, Reduce Motion & **Windows Apps / Wine Prefixes**) + `sanos-updates`, `sanos-recovery`, `sanos-backup`, `sanos-drivers`, `sanos-privacy`, optional `sanos-android-centre`, and `sanos-gaming-centre`.
- **Low-End Hardware Ready & Windows Setup**: `zram-tools` (`zstd` 50% RAM), 3 performance modes, `sanos-installer`, and native Rust `SanOS-Setup.exe`.
- **Live-to-Disk OS Installer (`sanos-installer`)**: Language, keyboard, timezone, user creation, safe disk selection protecting live medium, automatic & manual partitioning, explicit confirmation, real ext4 + GRUB (BIOS & UEFI) install.

## Rebuilding Everything

```bash
/usr/bin/python3 scripts/generate-assets.py
cargo build --release --manifest-path crates/sanos-files-rs/Cargo.toml
cargo build --release --target x86_64-pc-windows-gnu --manifest-path windows/sanos-setup/Cargo.toml
./build/build-iso.sh
```
