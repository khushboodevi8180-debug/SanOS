#!/bin/bash
# SanOS QEMU Boot Test (BIOS + UEFI modes, serial console log + screendump capture)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ISO="$ROOT/output/SanOS-1.0-amd64.iso"
MODE="${1:-bios}"
LOG="$ROOT/build/work/qemu-${MODE}.log"
PPM="$ROOT/build/work/qemu-${MODE}.ppm"
PNG="$ROOT/build/work/qemu-${MODE}.png"
MON_SOCK="$ROOT/build/work/qemu-${MODE}.sock"

if [ ! -f "$ISO" ]; then
  echo "ERROR: ISO not found at $ISO" >&2
  exit 1
fi

rm -f "$LOG" "$PPM" "$PNG" "$MON_SOCK"
echo "Starting QEMU (${MODE}) boot test with 2048 MB RAM, 2 vCPUs..."

COMMON_ARGS=(
  -m 2048
  -smp 2
  -cdrom "$ISO"
  -boot d
  -vga std
  -display none
  -serial "file:$LOG"
  -monitor "unix:$MON_SOCK,server,nowait"
  -no-reboot
)

if [ "$MODE" = "uefi" ]; then
  OVMF=""
  for c in /usr/share/OVMF/OVMF_CODE.fd /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/ovmf/OVMF.fd; do
    [ -f "$c" ] && OVMF="$c" && break
  done
  if [ -z "$OVMF" ]; then
    echo "OVMF firmware not found, skipping UEFI test." >&2
    exit 1
  fi
  COMMON_ARGS+=(-drive "if=pflash,format=raw,readonly=on,file=$OVMF")
fi

# Note: Inside sandbox without /dev/kvm, QEMU uses TCG software emulation
qemu-system-x86_64 "${COMMON_ARGS[@]}" &
QPID=$!

# Capture GRUB menu screenshot at 12s, then wait up to 75s for kernel/live boot markers
sleep 12
if [ -S "$MON_SOCK" ]; then
  echo "screendump ${ROOT}/build/work/qemu-${MODE}-grub.ppm" | socat - "UNIX-CONNECT:$MON_SOCK" >/dev/null 2>&1 || \
    python3 -c "import socket; s=socket.socket(socket.AF_UNIX); s.connect('$MON_SOCK'); s.sendall(b'screendump ${ROOT}/build/work/qemu-${MODE}-grub.ppm\n'); s.close()" 2>/dev/null || true
fi

# Send Return via QEMU monitor to boot default GRUB entry immediately!
python3 -c "import socket; s=socket.socket(socket.AF_UNIX); s.connect('$MON_SOCK'); s.sendall(b'sendkey ret\n'); s.close()" 2>/dev/null || true

for i in $(seq 1 18); do
  sleep 5
  if ! kill -0 "$QPID" 2>/dev/null; then
    break
  fi
  if [ -f "$LOG" ] && grep -qE "(SanOS|Debian|Linux version|login:)" "$LOG"; then
    echo "Kernel/boot output detected at $((12 + i*5))s."
  fi
done

# Capture desktop/boot screenshot before stopping
python3 -c "import socket; s=socket.socket(socket.AF_UNIX); s.connect('$MON_SOCK'); s.sendall(b'screendump $PPM\n'); s.close()" 2>/dev/null || true
sleep 2
kill "$QPID" 2>/dev/null || true
wait "$QPID" 2>/dev/null || true

for p in "${ROOT}/build/work/qemu-${MODE}-grub.ppm" "$PPM"; do
  if [ -f "$p" ]; then
    out_png="${p%.ppm}.png"
    convert "$p" "$out_png" 2>/dev/null || pnmtopng "$p" > "$out_png" 2>/dev/null || true
    echo "Captured screenshot: $out_png"
  fi
done
echo "QEMU_${MODE}_TEST_COMPLETE"
