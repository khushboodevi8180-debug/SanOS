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
| Original 8-variant SanOS logo suite (`primary`, `symbol`, `mono`, `light`, `dark`, `app`, `splash`, `installer` — 34 SVG/PNG files) | **PASS** |
| Plymouth `sanos.script` fade-in, light sweep sheen, geometric dots, `shutdown`/`reboot`, `SetQuitFunction` | **PASS** |
| Animation Engine `animation_speed` (`0.5x–1.5x`) & `blur_intensity` (`0–10`) clamping (`fast=133ms`, `slow=400ms`) | **PASS** |
| Installer backend guards (`--confirm-wipe YES`, empty-disk rejection), `single-boot`/`dual-boot`/`manual` dry-runs & `--repair-bootloader` | **PASS** |
| Method C (`sanos-linux-migrate`) `py_compile`, ISO SHA-256 verification & GRUB loopback preview structure | **PASS** |
| Stage 6 Update Center: `apt list --upgradable` classification (`security`/`system`/`application`), download size parser, GPG audit (`28` keyrings), honest `package-state-only` recovery point, error explanations | **PASS** |
| Stage 6 Health Assistant: 10-area diagnostic scan separating verified `problems` from `recommendations` | **PASS** |
| Stage 6 Focus / DND / Quiet Hours (midnight wrap), per-app mute, notification grouping | **PASS** |
| Stage 6 File Utilities: ZIP/TAR create & extract, Zip Slip & Tar Slip traversal blocking, SHA-256/SHA-512/MD5 checksums, Rust `du-tree` & `large` CLI | **PASS** |

## 3. Rust Native Binary Tests & Cross-Compilation

| Binary | Target | Tests | Output |
|--------|--------|-------|--------|
| `SanOS-Setup.exe` `v2.0.0` | `x86_64-pc-windows-gnu` (PE32+ Windows) | `cargo test`: **5/5 passed** (SHA-256 vectors, `SHA256SUMS` parser, blocks unconfirmed write & unconfirmed USB-free stage, stages & cleans up safely) | **381 KB native PE32+ `.exe`** |
| `sanos-files-rs` `v1.3.0` | `x86_64-unknown-linux-gnu` | `cargo test`: **4/4 passed** (size format, recursive search/copy/SHA-256/dir_size, `.apk` detection & bad magic rejection, Stage 6 dupes/compare/batch-rename preview & apply/secure-delete `ERASE` guard) | **498 KB native ELF release binary** |

## 4. QEMU Boot Verification

- **BIOS Boot Menu Test (`qemu-system-x86_64 -m 2048 -smp 2 -cdrom output/SanOS-1.0-amd64.iso`)**:
  - **PASS** — Captured real GRUB boot screenshot (`build/work/qemu-bios-grub.png`) displaying original SanOS logo, bloom background, and boot menu entries (verified in `v1.1`).

## 5. Honest Scope / Not Tested Directly in Sandbox

- Bare-metal USB boot across diverse Intel/AMD laptops, Wi-Fi chips, printers, SANE scanners, mDNS LAN peers, and Bluetooth hardware (no physical hardware attached).
- Native execution of `SanOS-Setup.exe` on a live Windows 10/11 host, including real BitLocker suspension, Secure Boot enrollment, `bcdedit` boot-entry registration, and raw USB block writing/readback (verified via Linux unit tests + PE32+ cross-compile).
- Live Plymouth framebuffer boot/shutdown animation rendering (cloud VM has no `plymouth` or DRM display).
- Live `sanos-linux-migrate` multi-OS `os-prober` scan and GRUB loopback boot on an existing bare-metal Linux host.
- Live bare-metal/VM dual-boot installation, LUKS2 interactive passphrase unlock, and real `apt-get upgrade` / `flatpak update` transactions against a disposable test VM (backend validated via `--dry-run`, safety guards, and parser unit tests; never mutated host production OS).
- Live GTK3 GUI rendering of updated `sanos-clipboard` PNG image history, `sanos-shell` Focus Center popups, `sanos-updates`, `sanos-health`, and `sanos-settings` Accessibility/Network pages (host VM lacks `gi`/`Gtk`; GTK3 exists inside Debian 13 chroot).
- Live Flathub remote install / Flatpak GUI app execution (host VM does not have `flatpak` installed; `Flatpak 1.16.6` is installed inside the chroot ISO image).
- Live Wine/MSI/EXE execution, Proton game launch, DXVK/VKD3D-Proton Vulkan rendering, audio, and physical controller input.
- Live Waydroid Android container installation, Android app launch, notification bridge, and live Google Play Store login/Play Integrity.
- GPU-accelerated `picom` GLX `dual_kawase` blur & 60fps compositing (this cloud VM exposes no `/dev/dri/renderD*` GPU node).
- Full interactive QEMU disk wipe/install onto a separate virtual disk (safety guard + `--dry-run` verified; recommended on a spare VM before bare-metal use).

## 6. SanOS 1.8 macOS-Inspired Desktop QEMU Verification (2026-12-31)

- **Environment**: `qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu max -smp 4 -m 2048 -vga virtio` (`1280×800`).
- **ISO Tested**: `output/SanOS-1.0-amd64.iso` (`986 MB`, SHA-256 `bf6b5ed3aca2898e4eb4eae3c6f293f4e88daf2a4151c9f030b4d3c49ab3023e`).
- **Live Boot & Autologin**: Verified direct boot to `sanos-live` desktop (`TTY_READY` at `75s`) with `SanOS Live Preview` notice and circular red/yellow/green macOS traffic lights; Plymouth splash verified at `1280×800`.
- **Visual Defects Caught & Fixed During QEMU Testing**:
  1. Missing `librsvg2-common` caused gray square fallbacks for SVG symbolic icons across Menu Bar, Settings, Files, and Launchpad — fixed (`154 kB`, verified `libpixbufloader_svg.so` in `loaders.cache`) + `Papirus-Dark`/`Papirus-Light` `Inherits=Adwaita,AdwaitaLegacy,hicolor`.
  2. Square `openbox-3` titlebar buttons — replaced with 12 circular SVG macOS traffic-light assets in `SanOS-Dark` and `SanOS-Light`.
  3. Narrow Launchpad flowbox & Settings overlapping Dock — widened Launchpad into rounded 5–6 column frosted-glass panel (`border-radius: 18px`) and sized `sanos-settings` to `980×610`.
- **Verified in Final Screenshots**: Menu Bar symbolic icons (Wi-Fi, Bluetooth-disabled, Volume, Search, Control Center, Bell), all 18 `SanOS Settings` sidebar SVG icons, `SanOS Files` Favorites/Recent & toolbar SVG icons, floating glass Dock, wide rounded Launchpad, and circular red/yellow/green titlebar buttons.
- **Not Yet Tested Live**: Physical touchscreen gestures, dynamic `wlr-randr` multi-resolution live switching across `800×600`–`1920×1080` (validated by `compute_dock_metrics` unit tests), real-hardware Bluetooth/Night Light/backlight controls, and `quiet splash` + Wayland DRM handoff timing across diverse bare-metal GPUs.

## 7. SanOS 1.9 Silent Boot, Cinematic Splash & Desktop Widgets QEMU Verification (2027-01-02)

- **Environment**: `qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu max -smp 4 -m 2048 -vga virtio` (`1280×800`, full production `quiet splash loglevel=0 ...` kernel parameters).
- **ISO Tested**: `output/SanOS-1.0-amd64.iso` (`986 MB`, SHA-256 `587633824113e69d9cd8f596ebb07448a4d8b64ad4251f8dc651d28dbac5c79b`).
- **Automated Checks**: `python3 scripts/test-apps.py` (including Section 13 silent boot, Plymouth, 4 startup WAVs, validation, Startup Sound UI, 15-widget platform) and `bash scripts/test-security.sh` (`6/6`) — **ALL PASSED**.
- **Critical Defect Found & Fixed During Testing**:
  1. `quiet splash` runs initially landed on the LightDM greeter (`v19-130s.png`, `v19d-185s.png`). Inspecting `/var/log/lightdm/lightdm.log` & `dmesg` on `tty9` proved `sanos-live` autologin succeeded, but `labwc` hit a Mesa `25.0.7` `llvmpipe-0` SIGSEGV (exit `139`) on software `virtio-vga` (`-virgl`), plus an unquoted semicolon in `QT_QPA_PLATFORM=wayland;xcb`. Fixed in `sanos-session-wayland` by quoting `QT_QPA_PLATFORM="wayland;xcb"` and auto-selecting `WLR_RENDERER=pixman` + `WLR_NO_HARDWARE_CURSORS=1` on virtual software GPUs.
  2. Default GTK3 `Gtk.Box` widget windows showed invisible backgrounds on `v19f-desktop.png`. Added a crisp Cairo rounded frosted-glass surface renderer (`_draw_glass_surface`), clean right-column alignment (`x=1016`), and clean host exit on `--hide`.
  3. Softened Plymouth diagonal sheen sweep opacity (`0.55` → `0.36`) and aligned vertically with logo.
- **Live QEMU Results**:
  - **Silent Boot & Plymouth (`v19f-plymouth.png`)**: Zero black terminal text; ambient glow, particles, SanOS prism logo, sheen sweep, `"Welcome to SanOS"`, and animated dots rendered cleanly at `1280×800`.
  - **Direct Live Preview Autologin (`v19g-desktop.png`)**: Landed straight on `sanos-live` Wayland desktop with zero password prompt (`0` failed systemd units).
  - **Boot Time (QEMU TCG)**: `33.099s (kernel) + 1min 11.693s (userspace) = 1min 44.792s` (`graphical.target reached after 1min 6.331s`).
  - **RAM & Process Footprint (`1971 MB` total, `985 MB` ZRAM swap active, `0` swap used)**:
    - Idle desktop with 3 live frosted-glass widgets: **`437–440 MB` used (`1531–1533 MB` available)**.
    - Idle desktop with widgets hidden (`sanos-widgets --hide`, host exited): **`418 MB` used (`1552 MB` available)** (~19–22 MB net overhead for 3 active widgets).
    - Top processes (RSS): `sanos-shell` `84.7 MB`, `sanos-widgets --host` `68.7 MB` (shared pages included), `sanos-welcome` `55.4 MB`, `labwc` (`pixman`) `40.7 MB`, `NetworkManager` `19.7 MB`, `lxpolkit` `18.8 MB`, `wireplumber` `15.6 MB`, `pipewire` `11.7 MB`.
  - **Widget Gallery (`v19g-gallery.png`)**: Verified searchable 15-widget gallery with SVG icons, `Add to Desktop`, `Remove (1)`, `Restore Defaults`, `Widgets Visible` toggle; widgets stay behind normal windows (`Layer.BOTTOM`).
  - **Hide Widgets (`v19g-hidden.png`)**: Verified all 3 widgets disappeared cleanly and `sanos-widgets --host` exited.
- **Not Yet Tested Live**: Audible startup sound playback (cloud QEMU has no audio output device attached), interactive `sanos-settings → Sound` screenshot, visual capture of Plymouth `"Restarting SanOS..."` / `"Shutting down SanOS..."` closing frame on `tty1`, physical battery/thermal sensors, live Open-Meteo weather fetch, MPRIS `playerctl` playback, and bare-metal GPU rendering (`GLES2`).

## 8. SanOS 1.10 Major Bug Fixes & AMD-Class QEMU Verification (2027-01-02)

- **Automated Checks**: `python3 scripts/test-apps.py` (including Section 14 and negative UEFI-without-ESP guard) & `bash scripts/test-security.sh` (`6/6`) — **ALL PASSED**.
- **ISO Tested**: `output/SanOS-1.0-amd64.iso` (`1.1 GB`, SHA-256 `4b0a43105ea8d5b8c9624ad6f7619abe5ecf455feed6e630533bff4ca3a4813e`).
- **QEMU AMD-Class Results**:
  - `-cpu Opteron_G5 -smp 2 -m 2048`: stalled at SeaBIOS `Booting from ROM...` under TCG software emulation (no KVM).
  - `-cpu EPYC-v1 -smp 2 -m 2048 -vga virtio` (`1280×800`, full `quiet splash`): booted cleanly through Plymouth (`v110b-50s.png`) directly into `sanos-live` Wayland desktop (`v110b-desktop.png`) with zero password prompt and **`0` failed systemd units**.
  - **Metrics**: `model name: AMD EPYC Processor`; `33.100s` (kernel) + `1min 45.738s` (userspace) = `2min 18.839s` (`graphical.target` `1min 40.019s`); idle RAM **`429–435 / 1973 MB` (`1543 MB` available)**; `986 MB` ZRAM swap active (`0` used); `4%` idle CPU.
  - **Verified Live**: `LibreOffice 26.8.3.1 680(Build:1)`, `iw version 6.9`, `LibreOffice` desktop shortcut, `enp0s2 ethernet connected`, `.exe` & `.msi` mapped to `sanos-win-installer.desktop`.
- **Not Yet Tested Live**: Physical AMD A6 APU laptop hardware (`radeon`/`amdgpu` DRI), physical Wi-Fi radio / WPA / Mobile Hotspot client connections, physical Bluetooth pairing, Wine EXE/MSI runtime execution (Wine remains optional and not pre-installed in base ISO), live interactive disk wipe/UEFI NVRAM install onto a physical/QCOW2 target disk, live `sanos-clock`/`sanos-calendar` window screenshots (blocked by `bluetoothctl` wait on `tty9`), and `sanos-magnifier` live Wayland screen capture.
