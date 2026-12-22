# SanOS 1.1 — Verification & Testing Report

Every claim below reflects actual commands executed in this environment.

## 1. Build & Packaging Verification

| Check | Command / Tool | Result |
|-------|---------------|--------|
| Base OS Bootstrap | `debootstrap --arch=amd64 trixie` (GPG verified) | **PASS** |
| Debian 13 Package Stack | `apt-get install` (`linux-image-6.12.122+deb13-amd64`, `labwc`, `openbox`, `lightdm`, `pipewire`, `network-manager`, `bluez`, `ufw`, `zram-tools`, `plymouth`, apps) | **PASS** |
| Strict FOSS Audit (chroot) | `dpkg-query -W -f='${Section}\t${Package}\n' \| grep -E '^(non-free\|contrib)'` | **PASS (0 non-free / contrib packages)** |
| Custom `.deb` Packages | `build/build-debs.sh` (all 8 packages including `sanos-centres`) + `Packages.gz` | **PASS** |
| Chroot Installation Verification | `dpkg-query` status check for every `sanos-*` package | **PASS (`install ok installed`)** |
| Hybrid BIOS+UEFI ISO Build | `grub-mkrescue` (`xorriso 1.5.6`) + `mksquashfs` (`zstd`) | **PASS** |

## 2. Automated Application & Security Tests

| Check | Result |
|-------|--------|
| Python syntax (`py_compile`) across all SanOS apps & centres | **PASS** |
| Shell syntax (`sh -n` / `bash -n`) across launchers, autostart, and build scripts | **PASS** |
| Branding assets (4 PNG wallpapers, icons, synthesized WAV chimes) | **PASS** |
| `sanos-install-backend` blocks wipe without `--confirm-wipe YES` | **PASS (exit code 2)** |
| `sanos-install-backend --dry-run` UEFI plan (`parted`/`mkfs`/`unsquashfs`/`fstab`/`grub-install`) | **PASS** |
| `sanos-files` Zip Slip path traversal guard | **PASS** |
| Security Audit (`scripts/test-security.sh`): no guest login, `kptr_restrict=2`, `dmesg_restrict=1`, Firefox telemetry off, Polkit `auth_admin`, no direct `sudo` exec in user apps | **PASS (6/6)** |

## 3. Rust Native Binary Tests & Cross-Compilation

| Binary | Target | Tests | Output |
|--------|--------|-------|--------|
| `SanOS-Setup.exe` | `x86_64-pc-windows-gnu` (PE32+ Windows) | `cargo test`: 3/3 passed (SHA-256 vectors, `SHA256SUMS` parser, blocks unconfirmed write) | **359 KB native PE32+ `.exe`** |
| `sanos-files-rs` | `x86_64-unknown-linux-gnu` | `cargo test`: 2/2 passed (size format, recursive search/copy/SHA-256/dir_size) | **389 KB native ELF binary** |

## 4. QEMU Boot Verification

- **BIOS Boot Menu Test (`qemu-system-x86_64 -m 2048 -smp 2 -cdrom output/SanOS-1.0-amd64.iso`)**:
  - **PASS** — Captured real GRUB boot screenshot (`build/work/qemu-bios-grub.png`) displaying original SanOS logo, bloom background, and boot menu entries.
  - **Bug caught & fixed visually**: Replaced Unicode `—`/`↑`/`↓`/`·` glyphs (which rendered as `[?]` in GRUB's default bitmap font) with crisp ASCII characters (`-`, `Up/Down`, `|`) before final ISO rebuild.

## 5. Honest Scope / Not Tested Directly in Sandbox

- Bare-metal USB boot across diverse Intel/AMD laptops, Wi-Fi chips, printers, and Bluetooth hardware (no physical hardware attached).
- Native execution of `SanOS-Setup.exe` on a live Windows 10/11 host (verified via Linux unit tests + PE32+ cross-compile; run on Windows 10/11 to test PowerShell `Get-Disk` and USB raw writing).
- Live Waydroid Android container boot (requires host kernel `binder` module + Wayland DRM GPU; kept cleanly optional and off by default for 2 GB RAM safety).
- Full interactive QEMU disk wipe/install onto a separate virtual disk (safety guard + `--dry-run` verified; recommended on a spare VM before bare-metal use).
