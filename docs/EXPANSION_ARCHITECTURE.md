# SanOS 1.1 — Expansion Architecture, Audits & Roadmap

This document covers Sections **A–G** for the final SanOS expansion requirements.

## A. Updated System Architecture

```mermaid
flowchart TB
    subgraph Win["Windows Host (Optional Migration)"]
        WSetup["SanOS Setup (Rust Native .exe)\nISO Download + SHA-256 Verify\nUSB Writer + Safe Dual-Boot Prep"]
    end

    subgraph Base["Debian 13 Stable (Trixie, x86_64, DFSG main-only)"]
        Kernel["Linux 6.12 + firmware-linux-free\nsysctl hardening + zram (zstd 50%)"]
        Sys["systemd · PipeWire · NetworkManager\nBlueZ · UDisks2 · Polkit · UFW · CUPS"]
        Core["GRUB 2 (BIOS+UEFI) · ext4 · APT/.deb"]
    end

    subgraph DE["SanOS Desktop Environment (Wayland labwc / X11 openbox)"]
        Shell["sanos-shell\nCentered Taskbar · Start Menu\nUniversal Search · Snap Assist"]
        Multi["Virtual Desktops (4) · Task View\nWindow Snapping · Quick Settings"]
        Utils["Clipboard History · Live Widgets\nNotification Center · Calendar"]
    end

    subgraph Apps["Native & Curated FOSS Applications"]
        FM["sanos-files-rs (Rust High-Perf File Manager)\n+ sanos-files GTK3 fallback"]
        Centres["SanOS Centres:\nUpdate · Recovery · Backup (rsync)\nDriver · Privacy Dashboard"]
        Store["sanos-store (APT) · sanos-settings (16 sections)\nsanos-installer (Live-to-Disk)"]
        Prod["Firefox ESR · Mousepad · Galculator\nRistretto · Celluloid · Audacious\nAtril · Xarchiver · Xfce4-Terminal/TaskMgr"]
    end

    subgraph Opt["Optional On-Demand Runtimes (0 MB idle when disabled)"]
        Android["Waydroid (LXC Android)\n+ SanOS Android & Gaming Centre"]
        Gaming["Optional FOSS Linux Gaming\nMesa Vulkan · GameMode · MangoHud · Wine/Lutris"]
    end

    WSetup --> Core
    Base --> DE --> Apps
    Apps -. "On-Demand Only" .-> Opt
```

## B. Dependency & Licence Audit (100% FOSS)

Every essential component uses a verified Free & Open-Source licence with **zero paid APIs, paid SDKs, subscriptions, or commercial licensing dependencies**:

| Component | Technology | Licence | Core/Optional |
|-----------|------------|---------|---------------|
| `SanOS Setup` (Windows) | Rust (`std`, `sha2`, Win32 APIs) | MIT / Apache-2.0 | Optional (migration) |
| `sanos-files-rs` | Rust (GTK3/GIO or fast native core + CLI/UI) | MIT | Core |
| `sanos-shell` / `sanos-clipboard` / `sanos-widgets` | Python 3 + GTK 3 + `gtk-layer-shell` | MIT (SanOS) / LGPL-2.1+ | Core |
| `sanos-centres` (Update/Recovery/Backup/Driver/Privacy) | Python 3 + GTK 3 + `rsync`/`ufw`/`apt`/`lspci` | MIT (SanOS) / GPL-2/3 | Core |
| Base OS & Kernel | Debian 13 `trixie` `main` + Linux 6.12 | GPL-2.0 / DFSG-free | Core |
| Wayland / X11 | `labwc` / `openbox` / `lightdm` | GPL-2.0 / GPL-3.0 | Core |
| Waydroid | LXC-based Android container | GPL-3.0 | Optional (off by default) |
| Linux Gaming Stack | Mesa Vulkan, GameMode, MangoHud, Gamescope, Wine, Lutris | MIT / BSD / LGPL-2.1+ / GPL-3.0 | Optional (off by default) |
| Full table | See `docs/LICENSES.md` | — | Verified |

## C. Windows Installation Architecture (`SanOS Setup`)

1. **Binary**: Native x86_64 Windows executable (`SanOS-Setup.exe`) cross-compiled in Rust (`x86_64-pc-windows-gnu` via `mingw-w64`), zero external runtime DLLs required.
2. **Capabilities**:
   - **Download & Verify**: Fetches release ISO & `SHA256SUMS` (or accepts local offline `.iso`), computes streaming SHA-256 verification before any write.
   - **Bootable USB Creation**: Lists removable drives via PowerShell `Get-Disk` JSON, enforces explicit user confirmation, writes raw ISO bytes to USB with real progress & hash read-back option.
   - **Guided Alongside Windows (Dual-Boot)**: Non-destructive preflight checks for BitLocker, Fast Startup/hibernation, Secure Boot, GPT/MBR layout, and >= 25 GB free space; exports a clear JSON migration plan and safely prepares a USB installer without modifying Windows NTFS partitions automatically.
   - **Replacement / Another Drive**: Requires explicit typed `ERASE` confirmation + exact target disk match before authorizing destructive steps.
3. **Data Safety**: Windows and personal files are never touched unless the user explicitly authorizes a destructive operation and confirms twice.

## D. Updated Desktop Architecture

- **Virtual Desktops**: 4 workspaces configured in both `labwc` (Wayland) and `openbox` (X11), with live taskbar workspace switcher buttons (`1 2 3 4`) and `Super+1..4` / `Super+Ctrl+Left/Right` hotkeys.
- **Window Snapping**: `Super+Left` (left 50%), `Super+Right` (right 50%), `Super+Up` (maximize), `Super+Down` (restore/iconify), plus a **Snap Layouts** quick picker button on the taskbar.
- **Clipboard History (`sanos-clipboard`)**: Polls/captures real clipboard changes (`wl-paste`/`xclip`), persists locally in `~/.local/state/sanos/clipboard.json`, supports **Pin**, **Restore**, **Clear**, and **Pause (Privacy mode)**; triggered via taskbar icon or `Super+V`.
- **Universal Search**: Start Menu search now covers installed `.desktop` apps, user files, all 16 Settings pages, all 5 SanOS Centres, and safe inline arithmetic evaluation (e.g. `128 * 4`).
- **Widgets Panel (`sanos-widgets`)**: Real live Linux telemetry (CPU %, RAM, swap/zram, disk, uptime, battery/power mode, network state) + persistent offline Quick Notes + Date/Calendar.
- **Multitasking**: Workspace switcher + Task View launcher (`Alt+Tab` / `Super+Tab` / `wmctrl` window list on X11).

## E. Android Compatibility Architecture (`Waydroid`)

- **Default State**: **NOT running at boot** (0 MB RAM overhead on 2 GB machines!).
- **Runtime**: Uses **Waydroid** (free GPL-3.0 LXC Android container sharing the host Linux kernel via `binder`/`ashmem`).
- **GUI**: `sanos-android-centre` checks kernel `binder` support, Wayland session status, available RAM (warns below 3 GB), installs/initializes Waydroid cleanly, launches/stops the container on demand, installs local `.apk` files, lists/launches/removes Android apps, and exposes a one-click **Stop Android (Free RAM)** action.
- **Optional Gaming Integration**: `sanos-gaming-centre` inspects Vulkan/OpenGL drivers, `gamemode`, `mangohud`, `gamescope`, `wine`, and `lutris`, offering real APT installation and one-click `Performance` mode switching.

## F. Low-End Hardware Performance Plan (2 GB RAM Target)

- **Idle RAM Budget**: Base desktop ~240–320 MB (Waydroid/Gaming = **0 MB** unless explicitly launched).
- **`zram-tools`**: `zstd` compressed swap at 50% of RAM (`vm.swappiness=60`).
- **Rust File Manager (`sanos-files-rs`)**: Native compiled binary with near-zero startup time and minimal memory footprint (~8–15 MB RSS vs 60–120 MB Electron/heavy alternatives).
- **Minimal Daemons**: Only `NetworkManager`, `lightdm`, `pipewire` (user), `zramswap`, and `dbus` enabled by default.
- **Reduced Effects / Power Saver Mode**: Disables animations, acrylic transparency, and X11 `picom` compositing; switches to `sanos-minimal.png` wallpaper.
- **Offline-First**: Zero cloud background polling or telemetry daemons.

## G. Incremental Implementation Roadmap

1. **Milestone 1 (Complete)**: Base Debian 13 `trixie` DFSG `main` OS, branding, themes, sounds, `sanos-shell` v1.0, `sanos-files`, `sanos-settings` (16 sections), `sanos-store`, `sanos-installer`, `.deb` repo, hybrid BIOS+UEFI ISO.
2. **Milestone 2 (In Progress)**: Verify ISO v3 build + QEMU BIOS & UEFI boot tests.
3. **Milestone 3**: Build native **Rust `sanos-files-rs`** high-performance file manager + unit tests.
4. **Milestone 4**: Build native **Windows `SanOS Setup`** in Rust + cross-compile `SanOS-Setup.exe` + SHA-256 & safety unit tests.
5. **Milestone 5**: Upgrade desktop (`sanos-clipboard`, `sanos-widgets`, virtual desktops, window snapping, universal search, multitasking).
6. **Milestone 6**: Build 5 real **SanOS Centres** (`sanos-updates`, `sanos-recovery`, `sanos-backup`, `sanos-drivers`, `sanos-privacy`) + `sanos-android-centre` + `sanos-gaming-centre`.
7. **Milestone 7**: Package all upgrades as `.deb`s, rebuild final `SanOS-1.1-amd64.iso`, run full test suite (Rust tests, Python tests, security audit, license audit, QEMU boot + screenshot check), and update final reports.
