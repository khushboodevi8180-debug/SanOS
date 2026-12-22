# SanOS 1.0 — Free & Open-Source Software (FOSS) License Audit

SanOS strictly uses **100% Free and Open-Source Software**. It contains:
- **No** paid APIs, paid SDKs, paid UI libraries, or commercial licensing dependencies.
- **No** mandatory cloud accounts, subscriptions, telemetry services, or usage fees.
- **No** proprietary OS assets, copied Windows icons/wallpapers/sounds, or unauthorized components.
- **Default APT repository**: Debian 13 (`trixie`) `main` only (100% Debian Free Software Guidelines — DFSG compliant).

## Custom SanOS Components (Source Included)

| Package | Purpose | License |
|---------|---------|---------|
| `sanos-branding` | Original prism logo, procedural Cairo wallpapers, custom SVG icons, synthesized WAV sounds, Fluent CSS, GRUB/Plymouth/LightDM themes | MIT (original work) |
| `sanos-desktop` | `sanos-shell`, `sanos-power`, `sanos-screenshot`, `sanos-lock`, `sanos-welcome`, session configs | MIT (original work) |
| `sanos-files` | SanOS File Manager | MIT (original work) |
| `sanos-settings` | Centralized 16-section System Settings | MIT (original work) |
| `sanos-store` | Graphical APT Application Manager | MIT (original work) |
| `sanos-installer` | Live-to-Disk OS Installer & Backend | MIT (original work) |
| `sanos-meta` | Metapackage manifest | MIT (original work) |

## Core System & Desktop Dependencies

| Component | License | Notes |
|-----------|---------|-------|
| Linux kernel (`linux-image-amd64`) | GPL-2.0 | Standard Debian 13 kernel |
| Debian `firmware-linux-free` | GPL-2.0 / BSD / DFSG-free | Free firmware only (no proprietary blobs) |
| `systemd` | LGPL-2.1+ | Init & session/service manager |
| GNU GRUB 2 | GPL-3.0+ | Hybrid BIOS + UEFI bootloader |
| APT / `dpkg` | GPL-2.0+ | Package management |
| PipeWire / WirePlumber | MIT | Low-latency audio & Bluetooth audio |
| NetworkManager / BlueZ | GPL-2.0+ / LGPL-2.1+ | Networking & Bluetooth stacks |
| UDisks2 / GVfs / Polkit | GPL-2.0+ / LGPL-2.0+ | Unprivileged storage & privilege elevation |
| UFW / `unattended-upgrades` | GPL-3.0 / GPL-2.0+ | Firewall & automatic security updates |
| `zram-tools` | BSD / GPL | Compressed RAM swap for low-end PCs |
| `labwc` (Wayland compositor) | GPL-2.0 | wlroots stacking Wayland compositor |
| `openbox` / `picom` (X11 fallback) | GPL-2.0 / MPL-2.0 & MIT | Lightweight X11 fallback |
| `lightdm` + `lightdm-gtk-greeter` | GPL-3.0 | Login display manager |
| GTK 3 / PyGObject / `gtk-layer-shell` | LGPL-2.1+ / MIT | Desktop UI toolkit & Wayland layer-shell |
| Python 3 | PSF License (FOSS) | Core shell & system app language |
| Papirus / Adwaita icon themes | GPL-3.0 / LGPL-3.0 | Open-source icon sets |
| Inter / Noto / DejaVu / Liberation fonts | SIL OFL-1.1 / Bitstream | Open-source fonts |

## Pre-Installed Application Ecosystem

| Application | Package | License |
|-------------|---------|---------|
| Web Browser | `firefox-esr` | MPL-2.0 |
| Text Editor | `mousepad` | GPL-2.0+ |
| Calculator | `galculator` | GPL-2.0+ |
| Image Viewer | `ristretto` | GPL-2.0+ |
| Video Player | `celluloid` / `mpv` | GPL-3.0+ / GPL-2.0+ |
| Music Player | `audacious` | BSD-2-Clause |
| Terminal | `xfce4-terminal` | GPL-2.0+ |
| System Monitor | `xfce4-taskmanager` | GPL-2.0+ |
| Archive Manager | `xarchiver` | GPL-2.0+ |
| Screenshot Tools | `grim` / `slurp` / `scrot` | MIT / BSD |
| PDF Viewer | `atril` | GPL-2.0+ |

## Build Toolchain

All build tools are FOSS: `debootstrap` (MIT), `squashfs-tools` (GPL-2.0+), `xorriso` (GPL-3.0+), `grub-mkrescue` (GPL-3.0+), `dpkg-deb` / `fakeroot` (GPL-2.0+), `python3-cairo` (LGPL/MPL), `librsvg2-bin` (LGPL-2.1+), `qemu-system-x86` (GPL-2.0).

## Optional Non-Free Hardware Note

Some third-party laptop Wi-Fi/Bluetooth chipsets only function with proprietary vendor microcode. SanOS ships **strictly free firmware (`main` only)** by default; users who explicitly wish to install proprietary firmware for such hardware can manually enable Debian's `non-free-firmware` component in `/etc/apt/sources.list`.
