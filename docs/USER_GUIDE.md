# SanOS 1.0 ("Aurora") — User & Build Guide

## Writing the Bootable ISO to a USB Drive

Using Linux/macOS (`dd`):
```bash
sudo dd if=output/SanOS-1.0-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync
```
Or use **Ventoy**, **Rufus** (DD mode), or **BalenaEtcher** on Windows/macOS/Linux.

## Booting in QEMU / VirtualBox
```bash
# BIOS boot (2 GB RAM minimum test):
qemu-system-x86_64 -m 2048 -smp 2 -cdrom output/SanOS-1.0-amd64.iso -boot d

# UEFI boot (with OVMF):
qemu-system-x86_64 -m 2048 -smp 2 -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd -cdrom output/SanOS-1.0-amd64.iso -boot d
```

## Keyboard Shortcuts
- `Super + E` — Open SanOS File Manager
- `Super + I` — Open SanOS Settings
- `Super + L` — Lock Screen
- `Super + Enter` — Open Terminal
- `Print` — Open Screenshot Utility
- `Alt + Tab` — Switch Windows
- `Alt + F4` — Close Active Window

## Performance Modes
Switch via **Quick Settings** (taskbar right tray), **Settings → Power & Battery**, or CLI:
```bash
sanos-power set power-saver   # Low RAM / battery: opaque surfaces, no animations
sanos-power set balanced      # Default everyday experience
sanos-power set performance   # Maximum responsiveness
```

## Rebuilding SanOS From Source
```bash
# 1. Regenerate branding assets (optional)
/usr/bin/python3 scripts/generate-assets.py

# 2. Build all 7 SanOS .deb packages
./build/build-debs.sh

# 3. Rebuild full hybrid BIOS + UEFI bootable ISO
./build/build-iso.sh
```
