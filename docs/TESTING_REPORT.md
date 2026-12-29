# SanOS 1.3 — Verification & Testing Report

Every claim below reflects actual commands executed in this environment.

## 1. Build & Packaging Verification

| Check | Command / Tool | Result |
|-------|---------------|--------|
| Base OS Bootstrap | `debootstrap --arch=amd64 trixie` (GPG verified) | **PASS** |
| Debian 13 Package Stack | `apt-get install` (`linux-image-6.12.122+deb13-amd64`, `labwc`, `openbox`, `lightdm`, `pipewire`, `network-manager`, `bluez`, `ufw`, `zram-tools`, `plymouth`, `shared-mime-info`, `desktop-file-utils`, apps) | **PASS** |
| Strict FOSS Audit (chroot) | `dpkg-query -W -f='${Section}\t${Package}\n' \| grep -E '^(non-free\|contrib)'` | **PASS (0 non-free / contrib packages)** |
| Custom `.deb` Packages | `build/build-debs.sh` (all 8 packages including `sanos-centres`) + `Packages.gz` | **PASS** |
| Chroot Installation Verification | `dpkg-query` status check for every `sanos-*` package | **PASS (`install ok installed`)** |
| XML Config Well-Formedness | Python `xml.etree.ElementTree.parse` on `labwc/rc.xml`, `openbox/rc.xml`, `sanos-apk.xml` | **PASS (3/3)** |
| Hybrid BIOS+UEFI ISO Build | `grub-mkrescue` (`xorriso 1.5.6`) + `mksquashfs` (`zstd`) | **PASS** |

## 2. Automated Application & Security Tests

| Check | Result |
|-------|--------|
| Python syntax (`py_compile`) across all SanOS apps, APK installer & animation engine | **PASS (20/20)** |
| Shell syntax (`sh -n` / `bash -n`) across launchers, autostart, and build scripts | **PASS (7/7)** |
| Branding assets (Fluent SVG/PNG icons including `sanos-apk.png`, wallpapers, WAV chimes) | **PASS (8/8)** |
| Zero-emoji / zero-pictograph enforcement gate (`scripts/test-apps.py`) | **PASS** |
| `sanos-install-backend` blocks wipe without `--confirm-wipe YES` | **PASS (exit code 2)** |
| `sanos-install-backend --dry-run` UEFI plan (`parted`/`mkfs`/`unsquashfs`/`fstab`/`grub-install`) | **PASS** |
| `sanos-files` Zip Slip path traversal guard | **PASS** |
| Native APK parser (`sanos_apk_parser.py`): AXML metadata, SDK, permissions, icon, signature detection, ARM-only ABI warning, corrupt APK rejection | **PASS** |
| Rust `sanos-files-rs apk-info`: valid APK inspection & corrupt/non-ZIP rejection | **PASS** |
| Animation Engine (`sanos_anim.py`): hardware tier detection, Reduce Motion, Power Saver, light/off profiles, monotonic restrained easing curves | **PASS** |
| Security Audit (`scripts/test-security.sh`): no guest login, `kptr_restrict=2`, `dmesg_restrict=1`, Firefox telemetry off, Polkit `auth_admin`, no direct `sudo` exec in user apps | **PASS (6/6)** |

## 3. Rust Native Binary Tests & Cross-Compilation

| Binary | Target | Tests | Output |
|--------|--------|-------|--------|
| `SanOS-Setup.exe` | `x86_64-pc-windows-gnu` (PE32+ Windows) | `cargo test`: 3/3 passed (SHA-256 vectors, `SHA256SUMS` parser, blocks unconfirmed write) | **359 KB native PE32+ `.exe`** |
| `sanos-files-rs` | `x86_64-unknown-linux-gnu` | `cargo test`: 3/3 passed (size format, recursive search/copy/SHA-256/dir_size, `.apk` detection & bad magic rejection) | **Native ELF release binary** |

## 4. QEMU Boot Verification

- **BIOS Boot Menu Test (`qemu-system-x86_64 -m 2048 -smp 2 -cdrom output/SanOS-1.0-amd64.iso`)**:
  - **PASS** — Captured real GRUB boot screenshot (`build/work/qemu-bios-grub.png`) displaying original SanOS logo, bloom background, and boot menu entries (verified in `v1.1`).
  - **Bug caught & fixed visually**: Replaced Unicode `—`/`↑`/`↓`/`·` glyphs (which rendered as `[?]` in GRUB's default bitmap font) with crisp ASCII characters (`-`, `Up/Down`, `|`).

## 5. Honest Scope / Not Tested Directly in Sandbox

- Bare-metal USB boot across diverse Intel/AMD laptops, Wi-Fi chips, printers, and Bluetooth hardware (no physical hardware attached).
- Native execution of `SanOS-Setup.exe` on a live Windows 10/11 host (verified via Linux unit tests + PE32+ cross-compile; run on Windows 10/11 to test PowerShell `Get-Disk` and USB raw writing).
- Live Waydroid Android container installation & app launch (requires host kernel `binder` module + Wayland DRM GPU; not available in this cloud VM. APK parsing, validation, ABI checking, icon extraction, signature detection, and Rust file manager handoff are tested locally; actual `waydroid app install` / `remove` / `list` execution requires a Waydroid-enabled host).
- GPU-accelerated `picom` GLX `dual_kawase` blur & 60fps compositing (this cloud VM exposes no `/dev/dri/renderD*` GPU node; `sanos_anim.effective_profile()` cleanly falls back to `standard` / `picom-lite.conf` without errors).
- Full interactive QEMU disk wipe/install onto a separate virtual disk (safety guard + `--dry-run` verified; recommended on a spare VM before bare-metal use).

