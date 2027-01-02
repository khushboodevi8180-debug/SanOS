#!/bin/bash
# SanOS Bootable Hybrid BIOS + UEFI ISO Builder (Debian 13 Trixie amd64)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$ROOT/build/work"
CHROOT="$WORK/chroot"
ISO_ROOT="$WORK/iso"
DEBS="$ROOT/output/debs"
ISO_OUT="$ROOT/output/SanOS-1.0-amd64.iso"

if [ ! -f "$CHROOT/.debootstrapped" ]; then
  echo "ERROR: Run debootstrap first to create $CHROOT" >&2
  exit 1
fi

echo "[1/6] Building SanOS .deb packages..."
# Fix URL-encoded desktop shortcut name if present
if [ -f "$ROOT/packages/sanos-desktop/etc/skel/Desktop/Install%20SanOS.desktop" ]; then
  mv "$ROOT/packages/sanos-desktop/etc/skel/Desktop/Install%20SanOS.desktop" \
     "$ROOT/packages/sanos-desktop/etc/skel/Desktop/Install SanOS.desktop"
fi
chmod +x "$ROOT/build/build-debs.sh"
"$ROOT/build/build-debs.sh"

echo "[2/6] Installing SanOS .deb packages and configs into chroot..."
sudo mkdir -p "$CHROOT/var/cache/sanos-debs"
sudo cp "$DEBS/"*.deb "$CHROOT/var/cache/sanos-debs/"

for mp in proc sys dev dev/pts; do
  if ! mountpoint -q "$CHROOT/$mp"; then
    case "$mp" in
      proc) sudo mount -t proc proc "$CHROOT/proc" ;;
      sys) sudo mount -t sysfs sysfs "$CHROOT/sys" ;;
      dev) sudo mount --bind /dev "$CHROOT/dev" ;;
      dev/pts) sudo mount --bind /dev/pts "$CHROOT/dev/pts" ;;
    esac
  fi
done

sudo chroot "$CHROOT" sh -c 'DEBIAN_FRONTEND=noninteractive dpkg -i /var/cache/sanos-debs/*.deb' || true
sudo chroot "$CHROOT" apt-get update -qq
sudo chroot "$CHROOT" env DEBIAN_FRONTEND=noninteractive apt-get install -f -y --no-install-recommends
for spkg in sanos-branding sanos-desktop sanos-files sanos-settings sanos-store sanos-installer sanos-centres sanos-meta; do
  STATUS=$(sudo chroot "$CHROOT" dpkg-query -W -f='${Status}' "$spkg" 2>/dev/null || echo "missing")
  if [ "$STATUS" != "install ok installed" ]; then
    echo "ERROR: $spkg is NOT installed properly (status: $STATUS)" >&2
    exit 1
  fi
  echo "  VERIFIED INSTALLED: $spkg"
done

printf '#!/bin/sh\nexit 101\n' | sudo tee "$CHROOT/usr/sbin/policy-rc.d" >/dev/null
sudo chmod +x "$CHROOT/usr/sbin/policy-rc.d"

# OS Branding & identity (retains ID_LIKE=debian for compatibility)
cat <<'EOF' | sudo tee "$CHROOT/etc/apt/sources.list" >/dev/null
# Strictly Free & Open-Source Debian 13 (Trixie) main repositories (DFSG-compliant)
deb https://deb.debian.org/debian trixie main
deb https://deb.debian.org/debian trixie-updates main
deb https://security.debian.org/debian-security trixie-security main
EOF

cat <<'EOF' | sudo tee "$CHROOT/etc/os-release" >/dev/null
PRETTY_NAME="SanOS 1.0 (Aurora)"
NAME="SanOS"
VERSION_ID="1.0"
VERSION="1.0 (Aurora)"
VERSION_CODENAME=trixie
ID=sanos
ID_LIKE=debian
HOME_URL="https://sanos.local/"
EOF
echo "SanOS 1.0 (Aurora) \n \l" | sudo tee "$CHROOT/etc/issue" >/dev/null
echo "sanos" | sudo tee "$CHROOT/etc/hostname" >/dev/null
echo "en_US.UTF-8 UTF-8" | sudo tee "$CHROOT/etc/locale.gen" >/dev/null
echo "LANG=en_US.UTF-8" | sudo tee "$CHROOT/etc/default/locale" >/dev/null
sudo chroot "$CHROOT" locale-gen >/dev/null 2>&1 || true

# Low-end optimization, zram, sysctl, Firefox tuning, Polkit policy
sudo cp "$ROOT/build/config/99-sanos.conf" "$CHROOT/etc/sysctl.d/99-sanos.conf"
sudo cp "$ROOT/build/config/zramswap" "$CHROOT/etc/default/zramswap"
sudo mkdir -p "$CHROOT/etc/firefox-esr/pref"
sudo cp "$ROOT/build/config/firefox-sanos.js" "$CHROOT/etc/firefox-esr/pref/sanos.js"
sudo mkdir -p "$CHROOT/usr/share/polkit-1/actions"
sudo cp "$ROOT/build/config/org.sanos.installer.policy" "$CHROOT/usr/share/polkit-1/actions/org.sanos.installer.policy"

# Ensure NO static autologin file is baked into the rootfs; sanos-live-session.service
# creates it strictly in RAM when booted with boot=live and /run/live/medium present.
sudo rm -f "$CHROOT/etc/lightdm/lightdm.conf.d/99-sanos-live.conf" \
           "$CHROOT/etc/polkit-1/rules.d/50-sanos-live-preview.rules"

# Enable essential lightweight services only
sudo chroot "$CHROOT" systemctl enable NetworkManager lightdm bluetooth zramswap.service >/dev/null 2>&1 || true
sudo chroot "$CHROOT" systemctl enable sanos-live-session.service
sudo chroot "$CHROOT" systemctl set-default graphical.target >/dev/null 2>&1 || true

# Set default Plymouth boot splash theme
if [ -d "$CHROOT/usr/share/plymouth/themes/sanos" ]; then
  sudo chroot "$CHROOT" plymouth-set-default-theme sanos >/dev/null 2>&1 || true
fi

# Ensure librsvg2-common (gdk-pixbuf SVG loader) is present so GTK3 renders all SVG & symbolic icons cleanly
if ! sudo chroot "$CHROOT" dpkg -s librsvg2-common >/dev/null 2>&1; then
  sudo chroot "$CHROOT" apt-get update -qq
  sudo chroot "$CHROOT" apt-get install -y --no-install-recommends librsvg2-common
fi
sudo chroot "$CHROOT" /usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders --update-cache >/dev/null 2>&1 || true

# Ensure iw (Wi-Fi AP+STA hotspot diagnostics) and LibreOffice suite (Writer/Calc/Impress/Draw/Math/Base/GTK3)
_EXTRA_PKGS=""
for _p in iw libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-draw libreoffice-math libreoffice-base libreoffice-gtk3; do
  if ! sudo chroot "$CHROOT" dpkg -s "$_p" >/dev/null 2>&1; then
    _EXTRA_PKGS="$_EXTRA_PKGS $_p"
  fi
done
if [ -n "$_EXTRA_PKGS" ]; then
  sudo chroot "$CHROOT" apt-get update -qq
  # shellcheck disable=SC2086
  sudo chroot "$CHROOT" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $_EXTRA_PKGS
fi

# Fix Papirus icon theme fallback: Debian installs Adwaita (not breeze-dark/breeze),
# so without this every symbolic icon falls back to gray squares.
for _tdir in "$CHROOT/usr/share/icons/Papirus-Dark" "$CHROOT/usr/share/icons/Papirus-Light"; do
  if [ -f "$_tdir/index.theme" ]; then
    sudo sed -i 's/^Inherits=.*/Inherits=Adwaita,AdwaitaLegacy,hicolor/' "$_tdir/index.theme"
    sudo chroot "$CHROOT" gtk-update-icon-cache -f "/usr/share/icons/$(basename "$_tdir")" >/dev/null 2>&1 || true
  fi
done

# Refresh icon cache, MIME database (.apk association), desktop database, and initramfs
sudo chroot "$CHROOT" gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
sudo chroot "$CHROOT" update-mime-database /usr/share/mime >/dev/null 2>&1 || true
sudo chroot "$CHROOT" update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
sudo chroot "$CHROOT" update-initramfs -u -k all

# Clean chroot caches & remove policy-rc.d so installed system runs services normally
sudo rm -rf "$CHROOT/var/cache/sanos-debs" "$CHROOT/usr/sbin/policy-rc.d"
sudo chroot "$CHROOT" apt-get clean
sudo rm -rf "$CHROOT/var/lib/apt/lists/"*

echo "[3/6] Staging ISO directory layout..."
sudo rm -rf "$ISO_ROOT"
sudo mkdir -p "$ISO_ROOT/live" "$ISO_ROOT/boot/grub/themes/sanos" "$ISO_ROOT/EFI/BOOT"

# Find latest kernel & initrd inside chroot
VMLINUZ=$(ls -1 "$CHROOT"/boot/vmlinuz-* | sort -V | tail -n 1)
INITRD=$(ls -1 "$CHROOT"/boot/initrd.img-* | sort -V | tail -n 1)
echo "Using kernel: $(basename "$VMLINUZ")"
sudo cp "$VMLINUZ" "$ISO_ROOT/live/vmlinuz"
sudo cp "$INITRD" "$ISO_ROOT/live/initrd"

# Copy GRUB theme
sudo cp -r "$ROOT/packages/sanos-branding/usr/share/grub/themes/sanos/"* "$ISO_ROOT/boot/grub/themes/sanos/"

cat <<'EOF' | sudo tee "$ISO_ROOT/boot/grub/grub.cfg" >/dev/null
set default=0
set timeout=5
set gfxmode=1280x720,1024x768,auto
insmod all_video
insmod gfxterm
insmod png
insmod iso9660
insmod fat
insmod search_fs_file
terminal_output gfxterm
search --no-floppy --set=root --file /live/filesystem.squashfs
set theme=/boot/grub/themes/sanos/theme.txt

menuentry "Try SanOS (Preview) / Install SanOS 1.9 (Wayland)" {
    linux /live/vmlinuz boot=live components quiet splash loglevel=0 rd.systemd.show_status=false systemd.show_status=false rd.udev.log_level=0 udev.log_level=0 vt.global_cursor_default=0 plymouth.ignore-serial-consoles noroot live-config.noautologin username=sanos-live user-fullname="SanOS Live Preview" sanos-session=wayland
    initrd /live/initrd
}

menuentry "Try SanOS (Preview) / Install SanOS 1.9 (X11 Safe Graphics)" {
    linux /live/vmlinuz boot=live components nomodeset xforcevesa quiet splash loglevel=0 rd.systemd.show_status=false systemd.show_status=false vt.global_cursor_default=0 noroot live-config.noautologin username=sanos-live user-fullname="SanOS Live Preview" sanos-session=x11
    initrd /live/initrd
}

menuentry "SanOS 1.9 (Troubleshooting / Verbose Diagnostics)" {
    linux /live/vmlinuz boot=live components console=tty0 console=ttyS0,115200n8 loglevel=7 systemd.show_status=true noroot live-config.noautologin username=sanos-live user-fullname="SanOS Live Preview" sanos-session=wayland
    initrd /live/initrd
}

menuentry "Reboot" {
    reboot
}

menuentry "Power Off" {
    halt
}
EOF

echo "[4/6] Unmounting chroot pseudo-filesystems..."
for mp in dev/pts dev sys proc; do
  if mountpoint -q "$CHROOT/$mp"; then
    sudo umount -lf "$CHROOT/$mp"
  fi
done
# Ensure critical Linux mount-point directories exist inside the chroot before squashfs
sudo mkdir -p "$CHROOT/boot" "$CHROOT/proc" "$CHROOT/sys" "$CHROOT/dev" "$CHROOT/tmp" "$CHROOT/run" "$CHROOT/var/tmp"
sudo chmod 1777 "$CHROOT/tmp" "$CHROOT/var/tmp"

echo "[5/6] Compressing rootfs into squashfs (zstd)..."
# IMPORTANT: Keep /boot (needed for disk installs) AND keep empty /proc, /sys, /dev, /run, /tmp, /var/tmp mount points!
sudo mksquashfs "$CHROOT" "$ISO_ROOT/live/filesystem.squashfs" \
  -comp zstd -Xcompression-level 12 -b 256K \
  -wildcards \
  -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'var/tmp/*' '.debootstrapped' \
  -noappend

echo "  Verifying critical directories inside filesystem.squashfs..."
SQ_LIST_FILE=$(mktemp)
unsquashfs -l "$ISO_ROOT/live/filesystem.squashfs" > "$SQ_LIST_FILE"
for req_dir in boot dev proc sys run tmp var/tmp; do
  if ! grep -qx "squashfs-root/${req_dir}" "$SQ_LIST_FILE"; then
    rm -f "$SQ_LIST_FILE"
    echo "ERROR: Missing required directory /${req_dir} in filesystem.squashfs!" >&2
    exit 1
  fi
done
rm -f "$SQ_LIST_FILE"
echo "  VERIFIED: /boot, /dev, /proc, /sys, /run, /tmp, /var/tmp present in squashfs."

echo "[6/6] Building hybrid BIOS + UEFI bootable ISO..."
# Use grub-mkrescue for a rock-solid universal hybrid BIOS + UEFI ISO!
mkdir -p "$ROOT/output"
sudo grub-mkrescue -o "$ISO_OUT" "$ISO_ROOT" -- -volid "SANOS_1_0"
sudo chown "$(id -u):$(id -g)" "$ISO_OUT"
ls -lh "$ISO_OUT"
echo "ISO_BUILD_COMPLETE: $ISO_OUT"
