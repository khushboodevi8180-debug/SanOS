#!/bin/sh
# Build all SanOS .deb packages into /home/antigravity/sanos/output/debs
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/output/debs"
mkdir -p "$OUT"
rm -f "$OUT"/*.deb

# Ensure executable bits on all binaries and scripts
for pkg in sanos-desktop sanos-files sanos-settings sanos-store sanos-installer sanos-centres; do
  if [ -d "$ROOT/packages/$pkg/usr/bin" ]; then
    chmod 0755 "$ROOT/packages/$pkg/usr/bin/"*
  fi
  if [ -d "$ROOT/packages/$pkg/usr/lib/sanos" ]; then
    chmod 0755 "$ROOT/packages/$pkg/usr/lib/sanos/"* 2>/dev/null || true
  fi
done

for pkg in sanos-branding sanos-desktop sanos-files sanos-settings sanos-store sanos-installer sanos-centres sanos-meta; do
  echo "Building ${pkg}..."
  fakeroot dpkg-deb --build --root-owner-group "$ROOT/packages/$pkg" "$OUT/${pkg}_1.0.0_all.deb"
done

echo "Generating local APT index (Packages.gz)..."
(cd "$OUT" && dpkg-scanpackages . /dev/null | gzip -9c > Packages.gz)
ls -lh "$OUT"
