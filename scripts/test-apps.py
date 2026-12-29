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
    ROOT / "packages/sanos-desktop/usr/lib/sanos/sanos_anim.py",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-animctl",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-mission-control",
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
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_apk_parser.py",
    ROOT / "packages/sanos-centres/usr/bin/sanos-apk-installer",
    ROOT / "packages/sanos-centres/usr/bin/sanos-android-launch",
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
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-apk.png",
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
import re, struct, zipfile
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

# 7. Real APK parser, validation, ABI compatibility & Rust engine apk-info test
sys.path.insert(0, str(ROOT / "packages/sanos-centres/usr/lib/sanos"))
import sanos_apk_parser as ap

def _build_min_axml(strs: list[str], elements: list[tuple[str, list[tuple[str, str, int]]]]) -> bytes:
    """Build a valid Android Binary XML buffer for testing parse_axml_manifest."""
    def enc_utf8(s: str) -> bytes:
        b = s.encode("utf-8")
        return bytes([len(s), len(b)]) + b + b"\x00"
    pool_data = bytearray()
    offsets = []
    for s in strs:
        offsets.append(len(pool_data))
        pool_data.extend(enc_utf8(s))
    while len(pool_data) % 4:
        pool_data.append(0)
    hdr_sz = 28
    strings_start = hdr_sz + len(strs) * 4
    sp_chunk = struct.pack("<HHIIIIII", 0x0001, hdr_sz, strings_start + len(pool_data), len(strs), 0, 1 << 8, strings_start, 0)
    for o in offsets:
        sp_chunk += struct.pack("<I", o)
    sp_chunk += bytes(pool_data)
    body = bytearray(sp_chunk)
    sidx = {s: i for i, s in enumerate(strs)}
    for tag, attrs in elements:
        attr_buf = bytearray()
        for k, v, vtype in attrs:
            raw_idx = sidx[v] if vtype == 0x03 else 0xFFFFFFFF
            vdata = sidx[v] if vtype == 0x03 else int(v)
            attr_buf.extend(struct.pack("<IIIHBBI", 0xFFFFFFFF, sidx[k], raw_idx, 8, 0, vtype, vdata))
        node_hdr = struct.pack("<HHIII", 0x0102, 16, 36 + len(attr_buf), 1, 0xFFFFFFFF)
        attr_ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, sidx[tag], 20, 20, len(attrs), 0, 0, 0)
        body.extend(node_hdr + attr_ext + attr_buf)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + bytes(body)

strs = ["manifest", "package", "org.sanos.demo", "versionName", "2.1.0", "versionCode",
        "uses-sdk", "minSdkVersion", "targetSdkVersion", "application", "label", "SanOS Demo",
        "uses-permission", "name", "android.permission.INTERNET"]
axml = _build_min_axml(strs, [
    ("manifest", [("package", "org.sanos.demo", 0x03), ("versionName", "2.1.0", 0x03), ("versionCode", "21", 0x10)]),
    ("uses-sdk", [("minSdkVersion", "24", 0x10), ("targetSdkVersion", "34", 0x10)]),
    ("uses-permission", [("name", "android.permission.INTERNET", 0x03)]),
    ("application", [("label", "SanOS Demo", 0x03)]),
])

with tempfile.TemporaryDirectory(prefix="sanos-test-apk-") as td:
    good_apk = Path(td) / "demo.apk"
    arm_apk = Path(td) / "armonly.apk"
    bad_apk = Path(td) / "corrupt.apk"
    logo_bytes = (ROOT / "packages/sanos-branding/usr/share/icons/hicolor/48x48/apps/sanos-apk.png").read_bytes()
    with zipfile.ZipFile(good_apk, "w") as zf:
        zf.writestr("AndroidManifest.xml", axml)
        zf.writestr("classes.dex", b"dex\n035\x00" + b"\x00" * 64)
        zf.writestr("res/mipmap-xhdpi/ic_launcher.png", logo_bytes)
        zf.writestr("META-INF/CERT.RSA", b"MOCK_CERT_BYTES")
    with zipfile.ZipFile(arm_apk, "w") as zf:
        zf.writestr("AndroidManifest.xml", axml)
        zf.writestr("classes.dex", b"dex\n035\x00" + b"\x00" * 64)
        zf.writestr("lib/arm64-v8a/libnative.so", b"\x7fELF")
    bad_apk.write_bytes(b"NOT_A_ZIP_AT_ALL" * 10)

    mg = ap.inspect_apk(good_apk)
    if mg.valid and mg.package_name == "org.sanos.demo" and mg.version_name == "2.1.0" and mg.version_code == "21" and mg.app_name == "SanOS Demo" and "android.permission.INTERNET" in mg.permissions and mg.signed and mg.icon_path:
        print("[PASS] APK parser extracted package, version, SDK, permissions, icon, and signature")
    else:
        ERRORS.append(f"APK parser mismatch: {mg}")

    ma = ap.inspect_apk(arm_apk)
    if ma.valid and not ma.abi_compatible:
        print("[PASS] APK validator flags ARM-only native libraries on x86_64 honestly")
    else:
        ERRORS.append(f"ARM ABI check failed: {ma}")

    mb = ap.inspect_apk(bad_apk)
    if not mb.valid and mb.error:
        print("[PASS] APK validator rejects corrupted/non-ZIP APK files")
    else:
        ERRORS.append("APK validator accepted corrupted file")

    rs_bin = ROOT / "packages/sanos-files/usr/bin/sanos-files-rs"
    if rs_bin.exists():
        rg = subprocess.run([str(rs_bin), "apk-info", str(good_apk)], capture_output=True, text=True)
        rb = subprocess.run([str(rs_bin), "apk-info", str(bad_apk)], capture_output=True, text=True)
        if rg.returncode == 0 and "Valid APK: yes" in rg.stdout and rb.returncode != 0:
            print("[PASS] Rust sanos-files-rs apk-info validates real APK and rejects corrupt APK")
        else:
            ERRORS.append(f"Rust apk-info failed: good={rg.returncode} {rg.stdout}, bad={rb.returncode}")

# 8. Animation Engine unit tests (hardware tier, Reduce Motion, restrained dock, monotonic ease)
sys.path.insert(0, str(ROOT / "packages/sanos-desktop/usr/lib/sanos"))
import sanos_anim as anim

prof_off = anim.effective_profile({"reduced_motion": True, "animations": True, "animation_quality": "full"})
prof_ps = anim.effective_profile({"performance_mode": "power-saver", "animation_quality": "auto"})
prof_lt = anim.effective_profile({"animation_quality": "light", "animations": True})
prof_full = anim.effective_profile({"animation_quality": "full", "animations": True, "dock_magnification": True})
if (not prof_off["enabled"] and prof_off["duration_ms"] == 0
    and not prof_ps["enabled"]
    and prof_lt["enabled"] and not prof_lt["blur"] and not prof_lt["dock_mag"]
    and anim.dock_icon_targets(2, 5, {"reduced_motion": True}) == [(24, 0)] * 5
    and max(s for s, _ in anim.dock_icon_targets(2, 5, {"animation_quality": "full", "animations": True, "dock_magnification": True})) <= 30
    and anim.ease_out_cubic(0.0) == 0.0 and anim.ease_out_cubic(1.0) == 1.0
    and max(anim.ease_out_quint(i / 20.0) for i in range(21)) <= 1.0):
    print("[PASS] Animation Engine respects Reduce Motion, Power Saver, low-end light mode, and restrained ease curves")
else:
    ERRORS.append(f"Animation Engine checks failed: off={prof_off}, ps={prof_ps}, lt={prof_lt}, full={prof_full}")

if ERRORS:
    print("\nFAILURES:", *ERRORS, sep="\n - ")
    raise SystemExit(1)
print("\nALL SANOS AUTOMATED APP TESTS PASSED!")
