# SanOS — Architecture & Component Selection

**Version:** 1.0.0 ("Aurora")  
**Base Distribution:** Debian 13.8 Stable (`trixie`) — `amd64` (`x86_64`)  
**Target Hardware:** 2 GB RAM minimum (4 GB recommended), dual-core x86_64 CPU, integrated graphics, HDD/SSD.

## 1. Core System Stack

| Layer | Component | Rationale | Est. Idle RAM |
|-------|-----------|-----------|---------------|
| Kernel | Debian `linux-image-amd64` + firmware | Proven driver coverage (Wi-Fi, USB, GPU, audio, storage) | ~80–120 MB |
| Init | `systemd` | Standard Debian init, fast parallel boot, `loginctl`/`timedatectl`/`localectl` | ~15 MB |
| Bootloader | GRUB 2 (BIOS + UEFI hybrid ISO) | Universal x86_64 boot support with custom SanOS theme | — |
| Live System | `live-boot` + `live-config` + squashfs (`zstd`) | Fast decompression on dual-core CPUs, genuine Live USB boot | — |
| Filesystem | `ext4` (default install) + `vfat` ESP | Reliable, journaled, low overhead on HDD/SSD | — |
| Audio | `pipewire` + `wireplumber` + `pipewire-pulse` | Modern low-latency audio supporting Bluetooth & PulseAudio apps | ~12 MB |
| Network | `network-manager` + `wpasupplicant` | Full Wi-Fi, Ethernet, VPN, DNS management via `nmcli`/D-Bus | ~10 MB |
| Bluetooth | `bluez` | Standard Linux Bluetooth stack via `bluetoothctl`/D-Bus | ~4 MB |
| Storage/USB | `udisks2` + `gvfs` + `gvfs-backends` | Safe unprivileged USB auto-mount & Trash support | ~6 MB |
| Auth/Security | `polkitd` + `ufw` + `unattended-upgrades` | Standard non-root privilege elevation, firewall, security updates | ~8 MB |
| Swap/Memory | `zram-tools` (`zstd`, 50% RAM) | Essential for smooth multitasking on 2 GB RAM machines | — |
| Display Manager | `lightdm` + `lightdm-gtk-greeter` | Ultra-light (~18 MB), custom Fluent CSS, supports Wayland & X11 sessions | ~18 MB |
| Compositor (Primary) | `labwc` (Wayland, wlroots) | Lightweight stacking WM, XWayland, rounded SSD corners, layer-shell | ~20 MB |
| WM (Fallback) | `openbox` (X11) + optional `picom` | Ultra-light X11 fallback for older GPUs without Wayland/DRM | ~12 MB |
| Desktop Shell | `sanos-shell` (Python 3 + GTK 3 + `gtk-layer-shell`) | Single codebase works on both Wayland & X11; centered taskbar, Start menu, search, tray, notifications, desktop icons | ~35–45 MB |
| Package Format | APT + `.deb` | All SanOS components ship as real installable `.deb` packages | — |

**Estimated Total Idle RAM (Fresh Boot):** **~230–320 MB** (leaving ~1.7 GB free on a 2 GB RAM machine!).

## 2. Custom SanOS Packages (`.deb`)

1. **`sanos-branding`**: Original SanOS emblem logo (SVG/PNG), Light & Dark Fluent wallpapers, Fluent GTK3 CSS themes, Labwc & Openbox window decoration themes, GRUB & Plymouth themes, LightDM greeter theme, original synthesized WAV system sounds, and custom SVG app icons.
2. **`sanos-desktop`**: `sanos-shell` (centered taskbar, Start menu, app/file search, desktop icons, Quick Settings, Notification Center daemon implementing `org.freedesktop.Notifications`, Calendar popup), `sanos-power` (Power Saver / Balanced / Performance profiles), `sanos-lock` (screen locker wrapper), `sanos-screenshot` (Wayland `grim`+`slurp` / X11 `scrot` GUI tool), `sanos-welcome` (Live session Try/Install welcome dialog), Wayland & X11 session launchers, and default user configs.
3. **`sanos-files`**: Full GTK3 Linux file manager (multi-tab, sidebar, USB drives, trash, search, inline preview, ZIP create/extract, properties/chmod, DnD, context menus, hidden files).
4. **`sanos-settings`**: Centralized 16-section System Settings app wired directly to systemd, PipeWire, NetworkManager, BlueZ, CUPS, UFW, UDisks2, `wlr-randr`/`xrandr`, APT, and `sanos-power`.
5. **`sanos-store`**: Real graphical APT/`dpkg` application store with live streaming progress, honest error handling, search, categories, installed view, and updates.
6. **`sanos-installer`**: Real Live-to-Disk OS installer (Language, Keyboard, Timezone, User, Disk selection protecting live medium, Auto/Manual partitioning, explicit wipe confirmation, real `unsquashfs`/`ext4`/`fstab`/`grub-install`, `--dry-run` testing mode).
7. **`sanos-meta`**: Metapackage declaring the full SanOS runtime dependencies and lightweight application ecosystem.

## 3. Application Ecosystem (Debian 13 Maintained Packages)

- **Web Browser**: `firefox-esr` (tuned for low RAM via single/limited content processes & disk cache caps)
- **Text Editor**: `mousepad`
- **Calculator**: `galculator`
- **Calendar**: `sanos-calendar` (built into shell popup + standalone view) / `orage` fallback
- **File Manager**: `sanos-files`
- **Image Viewer**: `ristretto`
- **Video Player**: `celluloid` (GTK3 frontend for `mpv`)
- **Music Player**: `audacious`
- **Terminal**: `xfce4-terminal`
- **System Monitor**: `xfce4-taskmanager`
- **Archive Manager**: `xarchiver` (+ `zip`, `unzip`, `p7zip-full`, `tar`, `gzip`, `xz-utils`)
- **Screenshot Utility**: `sanos-screenshot` (`grim` + `slurp` on Wayland, `scrot` on X11)
- **PDF Viewer**: `atril`

## 4. Repository Layout

```
sanos/
├── build/
│   ├── build-debs.sh          # Build all SanOS .deb packages
│   ├── build-iso.sh           # Full reproducible Debian Trixie -> Bootable ISO pipeline
│   ├── packages.list          # Curated Debian 13 package list
│   └── config/                # GRUB, ISOLINUX, live-boot & optimization overlays
├── docs/
│   ├── ARCHITECTURE.md
│   ├── TESTING_REPORT.md
│   ├── HARDWARE_COMPATIBILITY.md
│   ├── KNOWN_LIMITATIONS.md
│   └── USER_GUIDE.md
├── packages/
│   ├── sanos-branding/        # Logos, wallpapers, themes, sounds, GRUB/Plymouth/LightDM
│   ├── sanos-desktop/         # sanos-shell, sanos-power, sanos-screenshot, sessions
│   ├── sanos-files/           # Real Linux file manager
│   ├── sanos-settings/        # 16-section System Settings
│   ├── sanos-store/           # Real APT graphical app manager
│   ├── sanos-installer/       # Real Live-to-Disk OS installer
│   └── sanos-meta/            # Metapackage
├── scripts/
│   ├── generate-assets.py     # Procedural original wallpapers, logos, icons & WAV sounds
│   ├── test-apps.py           # Automated unit & functional checks
│   ├── test-security.sh       # Security audit checklist script
│   └── test-qemu.sh           # QEMU BIOS/UEFI boot & screenshot verification
└── output/                    # Generated .deb repo & SanOS-1.0-amd64.iso
```
