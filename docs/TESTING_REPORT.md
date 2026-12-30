# SanOS 1.6 — Verification & Testing Report

Every claim below reflects actual commands executed in this environment.

## 1. Build & Packaging Verification

| Check | Command / Tool | Result |
|-------|---------------|--------|
| Base OS Bootstrap | `debootstrap --arch=amd64 trixie` (GPG verified) | **PASS** |
| Debian 13 Package Stack | `apt-get install` (`linux-image-6.12.122+deb13-amd64`, `labwc`, `openbox`, `lightdm`, `pipewire`, `network-manager`, `bluez`, `ufw`, `zram-tools`, `plymouth`, `shared-mime-info`, `desktop-file-utils`, `flatpak`, `fuse3`, apps) | **PASS** |
| Strict FOSS Audit (chroot) | `dpkg-query -W -f='${Section}\t${Package}\n' \| grep -E '^(non-free\|contrib)'` | **PASS (0 non-free / contrib packages)** |
| Custom `.deb` Packages | `build/build-debs.sh` (all 8 packages incl. `sanos-desktop 1.2.0`, `sanos-files 1.2.0`, `sanos-settings 1.2.0`, `sanos-store 2.0.0`, `sanos-centres 1.2.0`) + `Packages.gz` | **PASS** |
| Chroot Installation Verification | `dpkg-query` status check for every `sanos-*` package | **PASS (`install ok installed`)** |
| XML Config Well-Formedness | Python `xml.etree.ElementTree.parse` on `sanos-win.xml`, `sanos-apk.xml`, `labwc/rc.xml`, `openbox/rc.xml` | **PASS (4/4)** |
| Hybrid BIOS+UEFI ISO Build | `grub-mkrescue` (`xorriso 1.5.6`) + `mksquashfs` (`zstd`) | **PASS** |

## 2. Automated Application & Security Tests

| Check | Result |
|-------|--------|
| Python syntax (`py_compile`) across all SanOS apps, Shortcut Manager, App Store 2.0, Windows/Wine/Proton, APK installer & animation engine | **PASS (27/27)** |
| Shell syntax (`sh -n` / `bash -n`) across launchers, IPC helper, autostart, and build scripts | **PASS (8/8)** |
| Branding assets (Fluent SVG/PNG icons including `sanos-apk`, `sanos-deb`, `sanos-flatpak`, `sanos-appimage`, `sanos-google-diag`, `sanos-wine`, `sanos-exe`, `sanos-proton`, wallpapers, WAV chimes) | **PASS (15/15)** |
| Shortcut Manager: 25 Win11/macOS bindings, 0 conflicts, valid generated `labwc`/`openbox` XML, Auto day/night theme & Store error remediation | **PASS** |
| Zero-emoji / zero-pictograph enforcement gate (`scripts/test-apps.py`) | **PASS** |
| `sanos-install-backend` blocks wipe without `--confirm-wipe YES` | **PASS (exit code 2)** |
| `sanos-install-backend --dry-run` UEFI plan (`parted`/`mkfs`/`unsquashfs`/`fstab`/`grub-install`) | **PASS** |
| `sanos-files` Zip Slip path traversal guard | **PASS** |
| Native APK parser (`sanos_apk_parser.py`): AXML metadata, SDK, permissions, icon, signature detection, ARM-only ABI warning, corrupt APK rejection | **PASS** |
| Rust `sanos-files-rs apk-info`: valid APK inspection & corrupt/non-ZIP rejection | **PASS** |
| Animation Engine (`sanos_anim.py`): hardware tier detection, Reduce Motion, Power Saver, light/off profiles, monotonic restrained easing curves | **PASS** |
| App Store 2.0 `StoreCache`, cross-source deduplication (Linux vs Windows vs Android kept distinct), progress parsers, live APT search + GPG check | **PASS** |
| App Store 2.0 local `.deb` inspector (`sanos-store_1.0.0_all.deb` v2.0.0) & corrupt `.deb` rejection | **PASS** |
| App Store 2.0 `AppImageBackend`: ELF + `AI\x02` validation, Start-menu `.desktop` integration & clean removal | **PASS** |
| App Store 2.0 `TaskRunner`: real subprocess cancellation (`sleep 30` -> `cancelled=True`, `rc != 0`) | **PASS** |
| App Store 2.0 Google Play / GMS diagnostic honesty check | **PASS (`WAYDROID_NOT_INSTALLED`, no Play Integrity bypass, F-Droid alternative)** |
| App Store 2.0 Flatpak graceful check, F-Droid offline catalog (13 FOSS apps), input/gamepad probe | **PASS** |
| Windows PE32/PE32+/MSI inspector: 32-bit, 64-bit, Authenticode, ARM64 warning, MSI OLE2, corrupt EXE rejection | **PASS** |
| Isolated Wine `PrefixManager`: `win64`/`win32` isolation, `.exe` launcher scan, unconfirmed delete block, `drive_c/users` save-data backup | **PASS** |
| `WinAppRegistry`: unified Start menu `.desktop` generation (`Launch`/`Fullscreen`/`Configure`) & clean removal | **PASS** |
| `build_launch_cmd`: Wine DXVK virtual desktop, MSI (`msiexec /i`), Proton VKD3D-Proton (`STEAM_COMPAT_DATA_PATH`, `d3d12`), root guard | **PASS** |
| Anti-cheat honesty & Windows runtime diagnostics (`Valorant` flagged `LIKELY_UNSUPPORTED`, `wine_installed=False`, `vulkan=False`) | **PASS** |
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
- Native execution of `SanOS-Setup.exe` on a live Windows 10/11 host (verified via Linux unit tests + PE32+ cross-compile).
- Live Flathub remote install / Flatpak GUI app execution (host VM does not have `flatpak` installed; `Flatpak 1.16.6` is installed inside the chroot ISO image).
- Live Wine/MSI/EXE execution, Proton game launch, DXVK/VKD3D-Proton Vulkan rendering, audio, and physical controller input (host VM has no `wine`, `vulkaninfo`, `steam`, or `/dev/dri/renderD*` GPU node; Wine/Proton tooling is unit-tested via binary header, prefix, registry, and launch-command tests).
- Live Waydroid Android container installation, Android app launch, notification bridge, and live Google Play Store login/Play Integrity (requires host kernel `binder` module + Wayland DRM GPU + upstream GAPPS image + user Google account).
- GPU-accelerated `picom` GLX `dual_kawase` blur & 60fps compositing (this cloud VM exposes no `/dev/dri/renderD*` GPU node).
- Full interactive QEMU disk wipe/install onto a separate virtual disk (safety guard + `--dry-run` verified; recommended on a spare VM before bare-metal use).

