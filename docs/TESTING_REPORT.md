# SanOS 1.4 — Verification & Testing Report

Every claim below reflects actual commands executed in this environment.

## 1. Build & Packaging Verification

| Check | Command / Tool | Result |
|-------|---------------|--------|
| Base OS Bootstrap | `debootstrap --arch=amd64 trixie` (GPG verified) | **PASS** |
| Debian 13 Package Stack | `apt-get install` (`linux-image-6.12.122+deb13-amd64`, `labwc`, `openbox`, `lightdm`, `pipewire`, `network-manager`, `bluez`, `ufw`, `zram-tools`, `plymouth`, `shared-mime-info`, `desktop-file-utils`, `flatpak`, `fuse3`, apps) | **PASS** |
| Strict FOSS Audit (chroot) | `dpkg-query -W -f='${Section}\t${Package}\n' \| grep -E '^(non-free\|contrib)'` | **PASS (0 non-free / contrib packages)** |
| Custom `.deb` Packages | `build/build-debs.sh` (all 8 packages including `sanos-store 2.0.0` and `sanos-centres`) + `Packages.gz` | **PASS** |
| Chroot Installation Verification | `dpkg-query` status check for every `sanos-*` package | **PASS (`install ok installed`)** |
| XML Config Well-Formedness | Python `xml.etree.ElementTree.parse` on `labwc/rc.xml`, `openbox/rc.xml`, `sanos-apk.xml` | **PASS (3/3)** |
| Hybrid BIOS+UEFI ISO Build | `grub-mkrescue` (`xorriso 1.5.6`) + `mksquashfs` (`zstd`) | **PASS** |

## 2. Automated Application & Security Tests

| Check | Result |
|-------|--------|
| Python syntax (`py_compile`) across all SanOS apps, App Store 2.0, APK installer & animation engine | **PASS (21/21)** |
| Shell syntax (`sh -n` / `bash -n`) across launchers, autostart, and build scripts | **PASS (7/7)** |
| Branding assets (Fluent SVG/PNG icons including `sanos-apk`, `sanos-deb`, `sanos-flatpak`, `sanos-appimage`, `sanos-google-diag`, wallpapers, WAV chimes) | **PASS (12/12)** |
| Zero-emoji / zero-pictograph enforcement gate (`scripts/test-apps.py`) | **PASS** |
| `sanos-install-backend` blocks wipe without `--confirm-wipe YES` | **PASS (exit code 2)** |
| `sanos-install-backend --dry-run` UEFI plan (`parted`/`mkfs`/`unsquashfs`/`fstab`/`grub-install`) | **PASS** |
| `sanos-files` Zip Slip path traversal guard | **PASS** |
| Native APK parser (`sanos_apk_parser.py`): AXML metadata, SDK, permissions, icon, signature detection, ARM-only ABI warning, corrupt APK rejection | **PASS** |
| Rust `sanos-files-rs apk-info`: valid APK inspection & corrupt/non-ZIP rejection | **PASS** |
| Animation Engine (`sanos_anim.py`): hardware tier detection, Reduce Motion, Power Saver, light/off profiles, monotonic restrained easing curves | **PASS** |
| App Store 2.0 `StoreCache`: write/read/size/clear | **PASS** |
| App Store 2.0 deduplication: merges APT/Flathub with `alt_sources`, keeps Android separate | **PASS** |
| App Store 2.0 progress parsers (real APT & Flatpak regex parsers) | **PASS** |
| App Store 2.0 live `AptBackend`: search query + GPG keyring check | **PASS** |
| App Store 2.0 local `.deb` inspector: validated real `sanos-store_1.0.0_all.deb` & rejected corrupt `.deb` | **PASS** |
| App Store 2.0 `AppImageBackend`: ELF + `AI\x02` magic validation, Start-menu `.desktop` integration & clean removal | **PASS** |
| App Store 2.0 `TaskRunner`: real subprocess cancellation (`sleep 30` -> `cancelled=True`, `rc != 0`) | **PASS** |
| App Store 2.0 Google Play / GMS diagnostic honesty check | **PASS (`WAYDROID_NOT_INSTALLED`, no Play Integrity bypass, F-Droid alternative)** |
| App Store 2.0 Flatpak graceful check, F-Droid offline catalog (13 FOSS apps), input/gamepad probe | **PASS** |
| Security Audit (`scripts/test-security.sh`): no guest login, `kptr_restrict=2`, `dmesg_restrict=1`, Firefox telemetry off, Polkit `auth_admin`, no direct `sudo` exec in user apps | **PASS (6/6)** |

## 3. Rust Native Binary Tests & Cross-Compilation

| Binary | Target | Tests | Output |
|--------|--------|-------|--------|
| `SanOS-Setup.exe` | `x86_64-pc-windows-gnu` (PE32+ Windows) | `cargo test`: 3/3 passed (SHA-256 vectors, `SHA256SUMS` parser, blocks unconfirmed write) | **359 KB native PE32+ `.exe`** |
| `sanos-files-rs` | `x86_64-unknown-linux-gnu` | `cargo test`: 3/3 passed (size format, recursive search/copy/SHA-256/dir_size, `.apk` detection & bad magic rejection) | **Native ELF release binary** |

## 4. QEMU Boot Verification

- **BIOS Boot Menu Test (`qemu-system-x86_64 -m 2048 -smp 2 -cdrom output/SanOS-1.0-amd64.iso`)**:
  - **PASS** — Captured real GRUB boot screenshot (`build/work/qemu-bios-grub.png`) displaying original SanOS logo, bloom background, and boot menu entries (verified in `v1.1`).

## 5. Honest Scope / Not Tested Directly in Sandbox

- Bare-metal USB boot across diverse Intel/AMD laptops, Wi-Fi chips, printers, and Bluetooth hardware (no physical hardware attached).
- Native execution of `SanOS-Setup.exe` on a live Windows 10/11 host (verified via Linux unit tests + PE32+ cross-compile; run on Windows 10/11 to test PowerShell `Get-Disk` and USB raw writing).
- Live Flathub remote install / Flatpak GUI app execution (host VM does not have `flatpak` installed; `flatpak` is included in `build/packages.list` and the chroot ISO image, and backend CLI commands & progress parsing are verified locally).
- Live Waydroid Android container installation, Android app launch, notification bridge, and live Google Play Store login/Play Integrity (requires host kernel `binder` module + Wayland DRM GPU + upstream GAPPS image + user Google account; not available in this cloud VM).
- GPU-accelerated `picom` GLX `dual_kawase` blur & 60fps compositing (this cloud VM exposes no `/dev/dri/renderD*` GPU node; `sanos_anim.effective_profile()` cleanly falls back to `standard` / `picom-lite.conf`).
- Full interactive QEMU disk wipe/install onto a separate virtual disk (safety guard + `--dry-run` verified; recommended on a spare VM before bare-metal use).

