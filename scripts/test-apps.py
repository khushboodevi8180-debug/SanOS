#!/usr/bin/env python3
"""Automated static, syntax, desktop-file, and installer dry-run tests for SanOS."""

import json
import py_compile
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ERRORS = []

# 1. Python syntax verification across every SanOS script
py_files = [
    ROOT / "scripts/generate-assets.py",
    ROOT / "packages/sanos-desktop/usr/lib/sanos/sanos_config.py",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-shell",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-clipboard",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-widgets",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-power",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-screenshot",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-welcome",
    ROOT / "packages/sanos-files/usr/bin/sanos-files",
    ROOT / "packages/sanos-settings/usr/bin/sanos-settings",
    ROOT / "packages/sanos-store/usr/bin/sanos-store",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_centres.py",
    ROOT / "packages/sanos-installer/usr/bin/sanos-installer",
    ROOT / "packages/sanos-installer/usr/lib/sanos/sanos-install-backend",
]
for f in py_files:
    try:
        py_compile.compile(str(f), doraise=True)
        print(f"[PASS] py_compile: {f.relative_to(ROOT)}")
    except Exception as exc:
        ERRORS.append(f"py_compile failed for {f}: {exc}")

# 2. Shell script syntax verification
sh_files = [
    ROOT / "packages/sanos-desktop/usr/bin/sanos-lock",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-session-wayland",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-session-x11",
    ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/labwc/autostart",
    ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/openbox/autostart",
    ROOT / "build/build-debs.sh",
    ROOT / "build/build-iso.sh",
]
for f in sh_files:
    r = subprocess.run(["bash" if f.suffix == ".sh" else "sh", "-n", str(f)], capture_output=True, text=True)
    if r.returncode == 0:
        print(f"[PASS] shell -n: {f.relative_to(ROOT)}")
    else:
        ERRORS.append(f"shell syntax failed for {f}: {r.stderr}")

# 3. Branding asset presence & non-zero size
assets = [
    ROOT / "packages/sanos-branding/usr/share/backgrounds/sanos/sanos-dark.png",
    ROOT / "packages/sanos-branding/usr/share/backgrounds/sanos/sanos-light.png",
    ROOT / "packages/sanos-branding/usr/share/backgrounds/sanos/sanos-aurora.png",
    ROOT / "packages/sanos-branding/usr/share/backgrounds/sanos/sanos-minimal.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-logo.png",
    ROOT / "packages/sanos-branding/usr/share/sounds/sanos/startup.wav",
    ROOT / "packages/sanos-branding/usr/share/sounds/sanos/notification.wav",
]
for a in assets:
    if a.exists() and a.stat().st_size > 100:
        print(f"[PASS] asset ({a.stat().st_size} B): {a.name}")
    else:
        ERRORS.append(f"Missing or empty asset: {a}")

# 4. Installer backend --dry-run test (UEFI + BIOS) + refuse without --confirm-wipe
backend = ROOT / "packages/sanos-installer/usr/lib/sanos/sanos-install-backend"
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
    json.dump({
        "disk": "/dev/vda",
        "username": "alice",
        "password": "StrongPassword123",
        "hostname": "sanos-test",
        "locale": "en_US.UTF-8",
        "timezone": "UTC",
        "keyboard": "us",
        "partition_mode": "auto",
        "force_uefi": True,
    }, tf)
    cfg_path = tf.name

r_safe = subprocess.run([sys.executable, str(backend), "--config", cfg_path], capture_output=True, text=True)
if r_safe.returncode == 2:
    print("[PASS] installer safety guard blocks execution without --confirm-wipe YES")
else:
    ERRORS.append(f"Installer failed safety guard check: rc={r_safe.returncode}")

r_dry = subprocess.run([sys.executable, str(backend), "--config", cfg_path, "--dry-run"], capture_output=True, text=True)
if r_dry.returncode == 0 and "PROGRESS 100" in r_dry.stdout and "grub-install" in r_dry.stdout:
    print("[PASS] installer --dry-run UEFI plan completed cleanly")
else:
    ERRORS.append(f"Installer dry-run failed: {r_dry.stdout} {r_dry.stderr}")
Path(cfg_path).unlink(missing_ok=True)

# 5. Verify Zip Slip guard exists in sanos-files
files_src = (ROOT / "packages/sanos-files/usr/bin/sanos-files").read_text(encoding="utf-8")
if "Unsafe archive entry blocked" in files_src:
    print("[PASS] sanos-files Zip Slip traversal guard present")
else:
    ERRORS.append("Missing Zip Slip guard in sanos-files")

# 6. Zero-Emoji / Zero-Pictograph commercial design gate
import re
emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF]")
emoji_hits = []
for p in sorted(ROOT.rglob("*")):
    if not p.is_file() or any(part in (".git", "work", "target", "output", "__pycache__") for part in p.parts):
        continue
    if p.suffix in (".py", ".sh", ".css", ".txt", ".xml", ".desktop", ".html", ".rs") or p.parent.name == "bin":
        try:
            txt = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            if emoji_re.search(line):
                emoji_hits.append(f"{p.relative_to(ROOT)}:{i}")
if not emoji_hits:
    print("[PASS] zero emoji / pictograph characters across all SanOS source and preview files")
else:
    ERRORS.append(f"Emoji/pictograph characters detected in: {', '.join(emoji_hits[:10])}")

if ERRORS:
    print("\nFAILURES:", *ERRORS, sep="\n - ")
    raise SystemExit(1)
print("\nALL SANOS AUTOMATED APP TESTS PASSED!")
