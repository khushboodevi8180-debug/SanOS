# SanOS 1.0 — Known Limitations & Transparency Notes

To remain honest and accurate about what is verified versus hardware-dependent:

1. **Non-free Wi-Fi/GPU Firmware Blobs**: The default Live ISO ships `firmware-linux-free` to keep ISO size lean and redistributable. Certain proprietary Wi-Fi/Bluetooth cards (e.g. Broadcom, newer Intel AX, Realtek USB dongles) may require installing `firmware-iwlwifi`, `firmware-realtek`, or `firmware-misc-nonfree` from Debian's enabled `non-free-firmware` APT repository over Ethernet/USB tethering.
2. **Wayland Window Tracking in Taskbar**: While `sanos-shell` tracks launched pinned apps and reads X11 windows via `wmctrl`, full `wlr-foreign-toplevel` live grouping for external Wayland apps not launched via the taskbar/menu can be further enhanced in a future C/Python protocol helper.
3. **No Hardware KVM in Sandbox**: ISO boot testing in this cloud environment uses QEMU TCG software emulation rather than bare-metal or KVM virtualization. Real-hardware testing on Intel/AMD laptops and USB sticks is recommended before production deployment.
4. **Live-to-Disk Testing Scope**: The installer backend (`sanos-install-backend`) has been validated via automated safety-guard and `--dry-run` UEFI plan checks; performing an interactive end-to-end wipe/install against a virtual QCOW2 disk or spare VM is recommended before installing onto a PC containing important data.
5. **Dual-Boot Resizing**: Manual partitioning launches `gparted` so users can safely resize existing NTFS/ext4 partitions before selecting the target SanOS root/EFI partitions.
6. **Boot Splash / Rounded Corners**: Rounded window corners are supported on Wayland (`labwc` `cornerRadius: 10`); X11 Openbox fallback renders clean flat borders for maximum compatibility and lower CPU usage.
