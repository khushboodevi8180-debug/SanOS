# Changelog

All notable changes to **SanOS** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and release tags correspond to automated GitHub Actions builds publishing `SanOS-1.0-amd64.iso`, `SanOS-Setup.exe`, and `SHA256SUMS`.

## [1.10.0] - 2027-01-02

### Fixed
- **Bootloader Installation (UEFI & Legacy BIOS — `sanos-installer 2.1.0`)**:
  - Bind-mounts host `/sys/firmware/efi/efivars` into chroot during both installation and `--repair-bootloader` so `efibootmgr` registers UEFI NVRAM entries cleanly.
  - Validates the selected EFI System Partition is `vfat`/FAT32 (`blkid`) and mounted before running `grub-install`.
  - Refuses to silently fall back to legacy BIOS `grub-install` when UEFI lacks an ESP; adds `--no-nvram` retry on dual-boot (preserving Windows' `EFI/BOOT/BOOTX64.EFI`) and `--no-nvram --removable` fallback on single-boot.
  - Verifies `/boot/grub/grub.cfg` contains `menuentry`, EFI binaries are valid (`>10 KB`), checks `efibootmgr -v`, and treats `update-initramfs -u -k all` failures as errors.
- **Windows `setup.exe` Launching & False "Wine not installed" (`sanos-centres 1.4.0`, `sanos-files 1.5.0`, `sanos-settings 1.6.0`)**:
  - Added `find_wine_binary()` scanning `PATH` plus Debian/WineHQ alternate paths (`/usr/bin/wine-stable`, `/usr/lib/wine/wine64`, `/opt/wine-*/bin/wine`) and `dpkg-query` 32/64-bit diagnostics; reused in `sanos-win-launch` and `build_launch_cmd()`.
  - Expanded `sanos-win.xml`, `sanos-win-installer.desktop`, and `postinst` with `application/vnd.microsoft.portable-executable`, `application/x-dosexec`, and `application/x-msdownload`.
  - Safely `shlex.quote()`d paths in `sanos-files` and upgraded `launch_app()` in `sanos_config.py` to log failures to `~/.local/state/sanos/launch.log` and show desktop error notifications instead of silently failing.
  - Fixed `AttributeError` crash in `sanos-settings` where the Windows Apps page called nonexistent `self.show_page("windows")` instead of `self.show_section("windows")`.
- **Wayland Live Preview & Software-GPU Fallback (`sanos-desktop 1.6.0`)**:
  - Preserved `v1.7.2` unprivileged `sanos-live` autologin + `v1.9.0` `WLR_RENDERER=pixman` VM crash fix and extended `sanos-session-wayland` to also fall back to `pixman` whenever `/dev/dri/renderD*` is absent.

### Added
- **AMD A6 / Legacy APU Detection & Tuning (`sanos_anim.py`)**: Detects CPU model (`AMD A4`/`A6`/`E1`/`E2`, `Celeron`, `Atom`, `Pentium`, `QEMU`/`virtual`), GPU driver (`/sys/class/drm/*/device/driver`), and DRI nodes to select `light` mode automatically.
- **Display Scaling (`sanos-displayctl`) & Smooth Desktop Magnifier (`sanos-magnifier`)**:
  - Interactive per-monitor Resolution, Refresh Rate, and Scaling (`100%`, `125%`, `150%`, `175%`, `200%`) in `Settings → Display` via `wlr-randr`/`xrandr` with crisp `Xft.dpi` sync.
  - Native GTK3/Cairo Magnifier (`1.0x–4.0x`, eased zoom, mouse-follow, lens/fullscreen, Reduce Motion, `Super+=` / `Super+-` / `Super+0` shortcuts).
- **Window Management & macOS Minimize/Restore Helpers (`sanos-workspacectl`, `sanos_anim.py`, `labwc/openbox rc.xml`)**: Added `minimize`, `restore`, `maximize`, `fullscreen`, 4-edge `snap`, `W-S-Up`/`W-S-Down`/`W-f` bindings, and hardware-aware `animate_minimize_window()` / `animate_restore_window()`.
- **Interactive Wi-Fi (`sanos-wifi-panel`), Bluetooth Control Centre & Mobile Hotspot (`sanos-settings 1.6.0`, `iw`)**:
  - Clicking Menu Bar Wi-Fi opens native `sanos-wifi-panel` (scan, signal icons, masked password dialog, connect/disconnect/forget, RF-kill & driver diagnostics).
  - Full interactive Wi-Fi, Mobile Hotspot (`nmcli dev wifi hotspot`, `iw list` AP+STA check, band selector, station dump), and BlueZ Bluetooth (`Power`, `Scan 6s`, `Pair`, `Connect`, `Disconnect`, `Remove`) in Settings.
- **Built-in Productivity Suite**:
  - **LibreOffice `26.8.3.1`** (`Writer`, `Calc`, `Impress`, `Draw`, `Math`, `Base`, `GTK3`) pre-installed in ISO + `LibreOffice.desktop` shortcut.
  - **SanOS Clock (`sanos-clock`)**: Digital, Cairo Analog, Alarms (local JSON + notifications), Timer, Stopwatch with laps, World Clock.
  - **SanOS Calendar (`sanos-calendar`)**: Month/Week/Day views, local JSON event CRUD, reminders, `.ics` export.

### Verified
- `python3 scripts/test-apps.py` (including Section 14 checks and negative UEFI-without-ESP guard) & `bash scripts/test-security.sh` (`6/6`): **ALL PASSED**.
- Live QEMU AMD `EPYC-v1` (`2` vCPU, `2048 MB` RAM, `virtio-vga`, full silent `quiet splash`):
  - Booted cleanly through Plymouth (`v110b-50s.png`) directly into `sanos-live` Wayland desktop (`v110b-desktop.png`, `0` failed systemd units, `4%` CPU).
  - RAM: **`429–435 MB` used / `1973 MB` total (`1543 MB` available)**, **`986 MB` ZRAM swap** active (`0` used).
  - Boot time (2-core TCG): `33.100s` (kernel) + `1min 45.738s` (userspace) = `2min 18.839s` (`graphical.target` `1min 40.019s`).
  - Confirmed `LibreOffice 26.8.3.1 680(Build:1)`, `iw version 6.9`, `enp0s2 ethernet connected`, and `.exe`/`.msi` → `sanos-win-installer.desktop`.
- Rebuilt hybrid BIOS + UEFI ISO: `output/SanOS-1.0-amd64.iso` (`1.1 GB`, SHA-256 `4b0a43105ea8d5b8c9624ad6f7619abe5ecf455feed6e630533bff4ca3a4813e`).

---

## [1.9.0] - 2027-01-02

### Added
- **Silent Graphical Boot & Troubleshooting Entry (`build/build-iso.sh`, `build/config/99-sanos.conf`, `sanos-installer 2.0.2`)**:
  - Normal Wayland and X11 GRUB entries (and installed-system `GRUB_CMDLINE_LINUX_DEFAULT`) suppress kernel/systemd terminal output via `quiet splash loglevel=0 rd.systemd.show_status=false systemd.show_status=false rd.udev.log_level=0 udev.log_level=0 vt.global_cursor_default=0 plymouth.ignore-serial-consoles` plus `kernel.printk = 3 3 3 3`.
  - Full `dmesg` / `journalctl` logging remains preserved, alongside a dedicated **`SanOS 1.9 (Troubleshooting / Verbose Diagnostics)`** GRUB entry (`loglevel=7 systemd.show_status=true`).
- **Cinematic Plymouth Splash & Login Welcome Overlay (`sanos-branding 1.4.0`, `sanos-desktop 1.5.0`)**:
  - Upgraded `sanos.script` with ambient radial glow (`glow.png`), 6 drifting particles (`particle.png`), softened diagonal liquid-glass sheen sweep (`sheen.png`), `"Welcome to SanOS"` typography, animated loading dots, and zero-delay `"Restarting SanOS..."` / `"Shutting down SanOS..."` closing screens.
  - Added non-blocking GTK3/Cairo `sanos-welcome-anim` overlay (~1.65–2.05s, click/key skip, once-per-session lock, automatically skipped under Reduce Motion / Power Saver / `animation_level == "off"`).
- **Startup Sound System (`sanos-config`, `sanos-settings 1.5.0`, `sanos-branding 1.4.0`)**:
  - Added 3 original synthesized chimes (`startup-aurora.wav`, `startup-minimal.wav`, `startup-warm.wav`) alongside `startup.wav`.
  - Added **Startup Sound** card inside `SanOS Settings → Sound` (enable/disable, 0–100% volume slider, built-in theme selector, Preview, custom `.wav`/`.ogg` import with magic-header validation, Remove Custom, Restore Default, mute-aware, once-per-session lock, Cinematic Welcome toggle).
- **Windows 7-Inspired Native Desktop Widget System (`sanos-desktop 1.5.0`)**:
  - Pure GTK3/Cairo native platform (`sanos_widgets_core.py` + `sanos-widgets`, zero browser engine, offline-first local storage under `~/.config/sanos/widgets.json` and `notes/`).
  - 15 built-in widgets: Digital Clock, Analog Clock, Calendar, Weather (optional free Open-Meteo with offline last-known cache), System Monitor, CPU & RAM Gadget, Battery (auto-hides if absent), Notes, Photo Slideshow, Music Control (MPRIS/`playerctl`), Disk Monitor, World Clock, Network, Sticky Notes, and App Launcher.
  - Frosted-glass Cairo rounded cards with hairline border, `Layer.BOTTOM` placement behind normal windows, drag-to-move persistence, monitor bounds clamping, per-widget Appearance/Settings dialog, searchable **Widget Gallery**, and desktop context-menu entries (`Add Widgets`, `Hide Widgets`, `Show Widgets`, `Widget Settings`).
  - `WidgetHost` exits cleanly when widgets are hidden to free RAM on 2 GB target systems.

### Fixed
- **QEMU/VM `labwc` SIGSEGV (Exit `139`) Under `quiet splash` (Root Cause Fix)**: Diagnosed via `lightdm.log` & `dmesg` that `sanos-live` autologin succeeded, but Mesa `25.0.7` `llvmpipe-0` segfaulted inside `labwc`'s `kms_swrast` path on `virtio-vga` (`-virgl`), causing LightDM to fall back to the X11 greeter. Fixed `sanos-session-wayland` to quote `QT_QPA_PLATFORM="wayland;xcb"` and automatically select `WLR_RENDERER=pixman` + `WLR_NO_HARDWARE_CURSORS=1` on virtual software GPUs while retaining hardware GLES2 on bare-metal GPUs.

### Verified
- `python3 scripts/test-apps.py` (including Section 13 checks for silent boot, Plymouth script, 4 startup WAVs, audio validation, Startup Sound UI, and 15-widget platform) and `bash scripts/test-security.sh` (`6/6`): **ALL PASSED**.
- Live QEMU (`q35`, TCG, `virtio-vga`, `2048 MB` RAM, `4` vCPU, `1280×800`, full silent `quiet splash` cmdline):
  - Booted straight through the cinematic Plymouth splash (`v19f-plymouth.png`, zero black terminal output) directly into `sanos-live` Wayland desktop with zero password prompt (`0` failed systemd units, `graphical.target` in `1m 6.3s` userspace under TCG).
  - Verified frosted-glass Cairo desktop widgets (`v19g-desktop.png`), searchable Widget Gallery (`v19g-gallery.png`, widgets staying behind normal windows), and clean `sanos-widgets --hide` host exit (`v19g-hidden.png`).
  - Measured idle RAM: **`418 MB` used** (`1552 MB` available) with widgets hidden vs **`437–440 MB` used** (`1531–1533 MB` available) with 3 live widgets running (~19–22 MB net overhead), **`985 MB` ZRAM swap** active.
- Rebuilt hybrid BIOS + UEFI ISO: `output/SanOS-1.0-amd64.iso` (`986 MB`, SHA-256 `587633824113e69d9cd8f596ebb07448a4d8b64ad4251f8dc651d28dbac5c79b`).

---

## [1.8.0] - 2026-12-31

### Added
- **Full-Screen macOS-Inspired Desktop Redesign (`sanos-desktop 1.4.0`)**:
  - **Translucent Top Menu Bar**: SanOS logo dropdown (`About`, `Settings`, `App Store`, `Update Center`, `Dock Preferences`, `Recent Items`, `Mission Control`, `System Monitor`, power actions), dynamic active app label, working `File`, `Edit`, `View` (Dark/Light, Desktop Icons, Dynamic Wallpaper, Dock Position, Layout Recovery), `Window`, and `Help` menus; right-side Wi-Fi, Bluetooth (honest `Unavailable` when no adapter), Volume, Battery (when present), Search, Control Center, Notification Bell, and Clock/Date.
  - **Floating Glass Dock**: Rounded floating pill anchored bottom/left/right (`compute_dock_metrics` scaling proportionally across `800×600`..`1920×1080+`), Launchpad button, separator, pinned apps with drag-and-drop reordering, hover magnification (`dock_icon_targets` scaled relative to `base_size`), touch-safe tap launching, running indicator dots, auto-hide toggle, right-click context menu, separator, and Trash.
  - **Control Center (`toggle_quick_settings`)**: Anchored top-right below the Menu Bar with Wi-Fi, Bluetooth (honest `Unavailable`), Appearance Dark/Light, Night Light (honest `Unavailable` unless `wlsunset`/`gammastep`/`redshift` installed), Focus/DND, Screenshot, Sound slider, Display brightness (honest `Unavailable` without hardware backlight), and Power Mode selector.
  - **Wide Frosted-Glass Launchpad**: Centered 5–6 column rounded grid (`border-radius: 18px`) with Universal Search, All Apps, Recent Items, User Profile, Settings, and Power menu.
  - **Dynamic Wallpaper & Desktop Menu**: Aspect-preserving `cover_scale_pixbuf`, optional dynamic wallpaper rotation, and `New File` added to the desktop right-click menu.
  - **4-Level Animation Setting**: `Off` / `Reduced` / `Normal` / `Smooth` synced with `sanos_anim.py`, `reduced_motion`, and GTK animations.
  - **Classic Recovery Path Preserved**: Switch back anytime via `Settings → Dock & Desktop → Classic Taskbar (Recovery Fallback)`, Menu Bar `View → Desktop Layout`, or `sanos-shell --classic`.
- **Dock & Desktop Settings (`sanos-settings 1.4.0`)**: Dedicated `Dock & Desktop` page (`desktop_layout`, `dock_position`, `dock_size` 32–68 px, `dock_spacing` 2–14 px, `dock_autohide`, `dock_magnification`, live reload), Dynamic Wallpaper toggle, Animation Level selector, and `980×610` window sizing clearing the floating Dock at `1280×800`.
- **Finder-Inspired Sidebar (`sanos-files 1.4.0`)**: Added `Favorites` section with real `Recent` view (`~/.local/share/recently-used.xbel` + recent home files) while preserving all POSIX operations, Tabs, Split, Grid/List, Preview, and Rust `Tools` menu.
- **Circular macOS Traffic-Light Window Controls (`sanos-branding 1.3.0`)**: Added 12 crisp 16×16 circular SVG button assets (`close`, `iconify`, `max`, `max_toggled` active/inactive/hover) to both `SanOS-Dark/openbox-3/` and `SanOS-Light/openbox-3/`, centered titles, `12px` rounded corners, GTK3 CSD traffic-light CSS, and opaque `menubar` fix.

### Fixed
- **SVG & Symbolic Icon Rendering Across Entire OS (Root Cause Fix)**: `librsvg2-common` (the `gdk-pixbuf` SVG loader) was absent from the `--no-install-recommends` chroot, causing GTK3 to show gray fallback squares for symbolic SVGs. Added `librsvg2-common` (`154 kB`, LGPL) to `build/packages.list`, `sanos-branding` `Depends:`, and `build/build-iso.sh` with `gdk-pixbuf-query-loaders --update-cache` plus `Papirus-Dark`/`Papirus-Light` fallback set to `Inherits=Adwaita,AdwaitaLegacy,hicolor`.

### Verified
- `python3 scripts/test-apps.py` (including new Section 12 macOS desktop checks: `800×600`..`1920×1080` Dock scaling, 4 animation levels, XML well-formedness, CSS rules, Classic recovery) and `bash scripts/test-security.sh` (`6/6`): **ALL PASSED**.
- Live QEMU boot (`q35`, TCG, `virtio-vga`, `2048 MB` RAM, `4` vCPU, `1280×800`): auto-logged in as `sanos-live`, verified Menu Bar SVG icons, all 18 `SanOS Settings` sidebar SVG icons, `SanOS Files` Favorites/Recent & toolbar SVG icons, circular red/yellow/green macOS traffic lights, floating glass Dock, wide rounded Launchpad, and Plymouth splash (`1280×800`).
- Rebuilt hybrid BIOS + UEFI ISO: `output/SanOS-1.0-amd64.iso` (`986 MB`, SHA-256 `bf6b5ed3aca2898e4eb4eae3c6f293f4e88daf2a4151c9f030b4d3c49ab3023e`).

---

## [1.7.2] - 2026-12-30

### Fixed
- **Live Preview Asking for Username & Password (Root Cause Fix)**: `build/packages.list` installed `live-config` with `--no-install-recommends`, omitting Debian's `user-setup`, so `/usr/lib/live/config/0030-user-setup` exited silently without creating a live user. Added condition-gated `sanos-live-session.service` + `/usr/lib/sanos/sanos-live-setup` (`ConditionKernelCommandLine=boot=live`, `ConditionPathExists=/run/live/medium`) that creates an unprivileged, password-locked **`sanos-live`** account (no `sudo`/root!), populates `/home/sanos-live`, writes live-only LightDM autologin into RAM matching Wayland or X11 fallback (`sanos-session=x11`), and scopes a temporary Polkit rule strictly to `org.sanos.installer`.
- **Installed-System Security Hardening**: Removed static `99-sanos-live.conf` from the base rootfs and updated `sanos-install-backend` to disable `sanos-live-session.service`, delete `99-sanos-live.conf`, `50-sanos-live-preview.rules`, AccountsService entry, and run `userdel -r sanos-live` on disk installation.
- **UI Polish Discovered via Real QEMU Desktop Screenshots**:
  - Offset `sanos-shell` desktop icons below the translucent top panel (`margin-top: 44`).
  - Constrained `sanos-settings` sidebar icons uniformly to `16px` (fixing oversized `Windows Apps` icon).
  - Updated `sanos-welcome` to clearly display **SanOS Live Preview** temporary-session notice and use `sanos-logo` window icon (`sanos_centres.py` too).

### Verified
- Real QEMU UEFI (`q35`, OVMF, `virtio-vga`, `2048 MB` RAM, `4` vCPU) boot test reached the usable **SanOS Wayland desktop** automatically as `sanos-live` with **zero login prompt**.
- Live terminal security & perf checks inside QEMU: `uid=1000(sanos-live)` (no `sudo` group), `sudo -n true` blocked (`password is required`), `539 MB` RAM used (`1427 MB` available) with Files + Settings + System Centres + Health Assistant + Run + Terminal open, `983 MB` ZRAM swap active, `0` failed systemd units.
- Legacy BIOS GRUB screenshot (`bios2-grub.png`) and Plymouth splash screenshot (`live-60s.png`) verified visually.
- `python3 scripts/test-apps.py` and `bash scripts/test-security.sh` (`6/6`): **ALL PASSED**.

---

## [1.7.1] - 2026-12-30

### Fixed
- **Critical ISO Boot Panic (`mount: /root/dev: mount point does not exist` / `unknown-block(0, 0)`)**: `build/build-iso.sh` previously passed `-e boot proc sys dev tmp run var/tmp` to `mksquashfs`, which excluded the mount-point directories themselves and `/boot` from `filesystem.squashfs`. Fixed with `-wildcards -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'var/tmp/*' '.debootstrapped'` so empty mount points and `/boot` (kernel + initrd for disk installs) are always preserved.
- **GRUB Root Detection for Rufus / UEFI**: Added `insmod iso9660`, `insmod fat`, `insmod search_fs_file`, and `search --no-floppy --set=root --file /live/filesystem.squashfs` to `boot/grub/grub.cfg`.
- **Automated Squashfs Gate**: Added a build-time verification check (via temp file to avoid `SIGPIPE` under `pipefail`) that aborts ISO creation if any of `/boot`, `/dev`, `/proc`, `/sys`, `/run`, `/tmp`, or `/var/tmp` is missing from `filesystem.squashfs`.

### Verified
- Live QEMU boot test (`qemu-system-x86_64 -m 2048 -smp 2`) mounted `filesystem.squashfs`, switched root cleanly, and booted **Debian 13 / SanOS `systemd` PID 1** with zero kernel panic.
- Rebuilt hybrid BIOS + UEFI ISO: `output/SanOS-1.0-amd64.iso` (`985 MB`, SHA-256 `37c393659baf669048dca7379166d0c9fcb61381aa68360828d05d6711f02874`).

---

## [1.7.0] - 2026-12-30

### Added
- **Original 8-Variant SanOS Logo Suite (`sanos-branding 1.2.0`)**: Minimal geometric glass-and-light `"S"` prism emblem exported as SVG and multi-resolution PNGs (`primary`, `symbol`, `mono`, `light`, `dark`, `app`, `splash`, `installer` — 34 files), synced across hicolor icons, GRUB, Plymouth, Settings About, and the Installer.
- **Upgraded Plymouth Boot & Shutdown Animations**: Fade-in, light sweep sheen, geometric loading dots, restrained shutdown/reboot fade, and `Plymouth.SetQuitFunction`.
- **Animation Customization Controls**: Added `animation_speed` (`0.5x–1.5x`), `blur_intensity` (`0–10`), and Boot/Shutdown animation toggles in `sanos-settings`, `sanos_config.py`, and `sanos_anim.py`.
- **Method A — USB-Free Windows Staging (`SanOS-Setup.exe 2.0.0`)**: Added `prepare_usbfree_staging` (`RECOVERY.txt`, `stage-boot-entry.ps1`, `staging-manifest.json`), BitLocker/Secure Boot/firmware warnings, `STAGE`/`CLEANUP` confirmation guards, and `cleanup_usbfree_staging`.
- **Method B — Post-Write USB Readback Verification (`SanOS-Setup.exe 2.0.0`)**: Added `verify_written_device` SHA-256 readback check after USB image writes (`5/5` Rust unit tests, `381 KB` PE32+ binary).
- **Method C — Existing Linux Migration Launcher (`sanos-linux-migrate`)**: Graphical GTK3 launcher inspecting UEFI/BIOS, Secure Boot, `lsblk`, `/dev/disk/by-id/`, `os-prober`, bootloader tools, local ISO SHA-256 verification, and read-only GRUB loopback entry preview.
- **Upgraded Liquid-Glass Installer (`sanos-installer 2.0.0`, `sanos-install-backend`)**:
  - Welcome accessibility toggles (High Contrast, Larger Text, Reduce Motion) and **Try SanOS** option.
  - **Dual Boot** (preserves existing OS/Windows & EFI, configurable GRUB default OS & timeout), **Single Boot** (stable `/dev/disk/by-id/` display, typed `ERASE` confirmation), and **Manual Partitioning** (optional `/home`, `ZRAM`/`swapfile`, `ext4`/`btrfs`/`xfs`).
  - Optional LUKS2 check/guard, auto-login option, persistent `/var/log/sanos-install.log`, post-install bootloader verification, temp config JSON cleanup, and `--repair-bootloader` recovery mode.
- **Stage 6 — Intelligent Update Center (`sanos_update_backend.py`, `sanos-centres 1.3.0`)**:
  - Non-root liquid-glass dashboard (version/build/kernel, last check, free disk, GPG keyring audit).
  - Categorized **System / Security / Application** updates (APT + Flatpak + honest AppImage/Android/Windows update-source notes), download size estimator, resumable downloads (`Pause Download`), `Update All`, `Security Only`, `Restart Now`/`Later`.
  - Configurable check schedules (`daily`/`weekly`/`manual`, never auto-reboots), honest pre-update `package-state-only` recovery points (never claims a full snapshot without `timeshift`), `/var/log/dpkg.log` history, error remediation, notifications, and sanitized diagnostic export.
- **Stage 6 — Advanced Clipboard Manager (`sanos-clipboard`, `Win+V`)**: Local-only (`0600`) storage, text + PNG image history, live search, pin/unpin, individual delete, configurable history limit, and privacy-sensitive app exclusions.
- **Stage 6 — Notification & Focus Center (`sanos_focus.py`, `sanos-shell`)**: Do Not Disturb, Focus Timer (`25m`/`45m`/`60m`), Quiet Hours (midnight-wrap aware), grouped notifications by app with per-app mute, Clear All, Calendar, and Settings shortcut.
- **Stage 6 — Accessibility Center (`sanos-settings 1.3.0`)**: High contrast, text size (`100%–150%`), cursor size (`24–48 px`), keyboard navigation, reduced motion, visual notification alerts, and native launchers for `orca`, `onboard`, and `kmag`/`xmag`.
- **Stage 6 — Network & Device Center (`sanos-settings 1.3.0`)**: Wi-Fi scan (zero plaintext saved passwords), VPN profiles, Mobile Hotspot launcher, connectivity diagnostics & history, CUPS printers, SANE scanners, external storage (`lsblk`), and mDNS nearby device discovery (`avahi-browse`).
- **Stage 6 — Advanced File Utilities (`sanos-files 1.3.0`, `sanos-files-rs 1.3.0`, `sanos_file_utils.py`)**:
  - Pure-Rust CLI commands: `du-tree`, `large`, `recent`, `dupes`, `compare`, `batch-rename` (dry-run preview + collision guard), and `secure-delete` (3-pass overwrite, explicit `ERASE` guard, SSD/CoW warning).
  - Safe ZIP/TAR/7z archive creation and extraction with Zip Slip & Tar Slip traversal blocking, plus SHA-256/SHA-512/MD5 checksums.
  - Wired into `sanos-files` **Tools** menu with asynchronous dialogs.
- **Stage 6 — SanOS Health Assistant (`sanos-health`, `sanos_health.py`)**: 10-area diagnostic scan (startup, memory, CPU load, storage/SMART, missing drivers, failed systemd services, network, `dpkg` health, pending security updates, battery) separating verified **Detected Problems** from **Advisory Recommendations**, with JSON report export.

### Changed
- Bumped package versions: `sanos-branding 1.2.0`, `sanos-desktop 1.3.0`, `sanos-files 1.3.0`, `sanos-settings 1.3.0`, `sanos-centres 1.3.0`, `sanos-installer 2.0.0`, `sanos-setup 2.0.0`, `sanos-files-rs 1.3.0`.
- Updated GRUB live boot entries to `SanOS 1.7` and refreshed `README.md`, `docs/TESTING_REPORT.md`, and `docs/KNOWN_LIMITATIONS.md`.

### Verified
- `cargo test`: `SanOS-Setup` `5/5`, `sanos-files-rs` `4/4`.
- `python3 scripts/test-apps.py`: all checks passed (zero emojis enforced).
- `bash scripts/test-security.sh`: `6/6` passed.
- Debian 13 chroot FOSS audit: `0 non-free/contrib` packages.
- GitHub Actions release build `v1.7.0` (run `52728663048`): **success**.

---

## [1.6.0] - 2026-12-30

### Added
- Translucent macOS-inspired top panel (toggleable) and dock right-click pin/unpin/rearrange/shortcut menus.
- Redesigned Start Menu with Recently Installed, Favourites, and Desktop Shortcuts sections plus subtle platform tooltips.
- `SIGUSR2` IPC (`sanos-shell-cmd`), `Win+R` Run dialog (`sanos-run`), and virtual desktop controller (`sanos-workspacectl` for `Win+D`, `Win+Ctrl+D/F4`).
- Editable **Keyboard Shortcut Manager** (`sanos_shortcuts.py`) with 25 conflict-checked Windows 11/macOS bindings and live `labwc`/`openbox` XML generation.
- Automatic day/night theme mode alongside Light and Dark themes.
- `sanos-files` Split View, Grid/List toggle, clickable Breadcrumb bar, Undo/Redo (`Ctrl+Z`/`Ctrl+Y`), and full Windows 11 keyboard shortcuts.
- Plain-language App Store error remediation (`explain_install_error`).

### Verified
- GitHub Actions release build `v1.6.0` (run `52663398230`): **success**.

---

## [1.5.0] - 2026-12-30

### Added
- Universal Windows application & gaming compatibility (`sanos_win_compat.py`, `sanos-win-installer`, `sanos-win-launch`).
- Real PE32/PE32+/MSI header & Authenticode inspector, isolated 32-bit/64-bit Wine prefix manager with safe delete and save-data backup.
- Proton/DXVK/VKD3D-Proton launch builder (non-root guard) and honest anti-cheat/DRM compatibility advisories.
- `.exe`/`.msi` MIME associations, Start Menu launcher integration, **Windows Apps** section in Settings, upgraded **Gaming Centre**, and 3 Fluent icons (`sanos-wine`, `sanos-exe`, `sanos-proton`).

### Verified
- GitHub Actions release build `v1.5.0` (run `52661550080`): **success**.

---

## [1.4.0] - 2026-12-30

### Added
- Unified **SanOS App Store 2.0** (`sanos-store 2.0.0`, `sanos_store_backend.py`) integrating Debian APT, `Flatpak 1.16.6`/Flathub, AppImage, local `.deb`, F-Droid offline FOSS catalog, and honest Google Play/GMS diagnostics.
- Disk metadata cache, cross-platform deduplication, real progress parsing, subprocess cancellation, and `fuse3`.
- 4 Fluent SVG icons (`sanos-deb`, `sanos-flatpak`, `sanos-appimage`, `sanos-google-diag`).

### Verified
- GitHub Actions release build `v1.4.0` (run `52659095633`): **success**.

---

## [1.3.0] - 2026-12-29

### Added
- Native **APK Installer** (`sanos-apk-installer`, pure-Python AXML parser `sanos_apk_parser.py`, `sanos-android-launch`, `.apk` MIME association) integrated with optional Waydroid runtime.
- **macOS-Inspired Animation Engine** (`sanos_anim.py`, `sanos-animctl`, `picom` profiles, `sanos-mission-control` for `Win+Tab`) with GPU detection, low-end auto-scaling, and Reduce Motion toggle.

### Verified
- GitHub Actions release build `v1.3.0` (run `52504267659`): **success**.

---

## [1.2.0] - 2026-12-23

### Added
- Commercial Fluent/Mica visual redesign across shell, File Manager, Settings, and system apps.
- Original 24-icon SVG vector icon system and sculpted light/dark/aurora/minimal wallpapers.
- Automated zero-emoji enforcement gate in `scripts/test-apps.py`.

### Verified
- GitHub Actions release build `v1.2.0` (run `51384524372`): **success**.

---

## [1.1.0] - 2026-12-22

### Added
- Initial complete 100% Free & Open-Source **SanOS (Aurora)** Debian 13 Stable (`trixie`, `x86_64`) distribution.
- Hybrid BIOS + UEFI bootable ISO (`output/SanOS-1.0-amd64.iso`), 8 `.deb` packages, Rust `sanos-files-rs` engine, and native Windows `SanOS-Setup.exe` cross-compiled via Rust.
- Centralized 16-section Settings, System Centres (Update, Recovery, Backup, Driver, Privacy, Android, Gaming), and graphical Live-to-Disk installer (`sanos-installer`).
- macOS-inspired dock magnification & launch animations, GitHub Actions ISO release workflow, and interactive HTML live preview.

### Verified
- QEMU BIOS GRUB boot screenshot verified (`build/work/qemu-bios-grub.png`).
- GitHub Actions release build `v1.1.0` (run `51037067895`): **success**.

[1.7.1]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.7.0...v1.7.1
[1.7.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/khushboodevi8180-debug/SanOS/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/khushboodevi8180-debug/SanOS/releases/tag/v1.1.0
