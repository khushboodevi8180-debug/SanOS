# SanOS 1.0 — Hardware Compatibility Report

**Architecture:** `x86_64` (`amd64`)  
**Kernel:** Debian 13 (`trixie`) `linux-image-amd64` + `firmware-linux-free`  

## Verified / Supported Subsystems (Via Standard Linux Kernel & Debian Stack)

| Subsystem | Driver / Service | Status / Notes |
|-----------|------------------|----------------|
| USB Storage & HID (keyboard/mouse) | `xhci_hcd`, `usb_storage`, `usbhid`, `udisks2` | Supported out-of-the-box; auto-mounted in `sanos-files` |
| Ethernet | Kernel NIC drivers + `NetworkManager` | Supported |
| Wi-Fi | `wpasupplicant` + `NetworkManager` + open kernel drivers | Common Intel/Atheros/Realtek open-firmware adapters; proprietary non-free firmware can be installed post-boot from Debian `non-free-firmware` repo (`apt install firmware-iwlwifi firmware-realtek`, etc.) |
| Bluetooth | `bluez` + `libspa-0.2-bluetooth` | Supported via Settings → Bluetooth |
| Audio | `pipewire` + `wireplumber` + `pipewire-pulse` + ALSA | Supported for analog, HDMI, USB, and Bluetooth audio |
| Graphics (Wayland) | `labwc` (wlroots) + `mesa-vulkan-drivers` / `libgl1-mesa-dri` | Intel, AMD, and modern virtio/DRM GPUs |
| Graphics (X11 Fallback) | `openbox` + `fbdev` / `vesa` / `modesetting` | Legacy GPUs, older BIOS systems, or `nomodeset` GRUB entry |
| Printers | `cups` + `printer-driver-all` + `system-config-printer` | Supported via Settings → Devices |
| Touchpads | `libinput` (tap-to-click & natural scrolling enabled) | Configured in both `labwc` and X11 |
| Laptops / Battery / Backlight | `upower`, `acpi`, `brightnessctl`, `/sys/class/power_supply` | Battery indicator & brightness slider appear automatically on laptops |
| Low-RAM (2 GB) Systems | `zram-tools` (`zstd`, 50% RAM) + `Power Saver` mode | Optimized sysctl swappiness, dirty writeback, minimal background services |

## Diagnostics for Unsupported Devices
Open **Settings → Devices** to inspect `lsusb` and `lspci -nn` output, or boot **SanOS 1.0 (Verbose Diagnostic Boot / Serial)** from the GRUB menu.
