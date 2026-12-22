#!/bin/sh
# SanOS Security Audit Script
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "=== SanOS Security Audit ==="
echo "[1] Checking LightDM disables guest login..."
grep -q "allow-guest=false" "$ROOT/packages/sanos-branding/etc/lightdm/lightdm.conf.d/50-sanos.conf" && echo "  PASS"
echo "[2] Checking sysctl kernel hardening..."
grep -q "kernel.kptr_restrict=2" "$ROOT/build/config/99-sanos.conf" && grep -q "kernel.dmesg_restrict=1" "$ROOT/build/config/99-sanos.conf" && echo "  PASS"
echo "[3] Checking Firefox telemetry disabled..."
grep -q 'toolkit.telemetry.enabled", false' "$ROOT/build/config/firefox-sanos.js" && echo "  PASS"
echo "[4] Checking installer refuses unconfirmed wipe..."
grep -q 'confirm_wipe != "YES"' "$ROOT/packages/sanos-installer/usr/lib/sanos/sanos-install-backend" && echo "  PASS"
echo "[5] Checking Polkit policy restricts installer backend to auth_admin..."
grep -q "auth_admin" "$ROOT/build/config/org.sanos.installer.policy" && echo "  PASS"
echo "[6] Checking no ordinary desktop apps invoke sudo automatically..."
if grep -rnE '(\[.*["'\'']sudo["'\'']|exec sudo|system\(.*sudo)' "$ROOT/packages/sanos-files/usr/bin" "$ROOT/packages/sanos-store/usr/bin" "$ROOT/packages/sanos-installer/usr/bin" 2>/dev/null; then
  echo "  WARN: Found direct sudo usage"; exit 1
else
  echo "  PASS (uses pkexec cleanly)"
fi
echo "SECURITY AUDIT PASSED"
