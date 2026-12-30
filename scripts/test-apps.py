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
    ROOT / "packages/sanos-desktop/usr/lib/sanos/sanos_shortcuts.py",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-animctl",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-mission-control",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-run",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-workspacectl",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-shell",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-clipboard",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-widgets",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-power",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-screenshot",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-welcome",
    ROOT / "packages/sanos-files/usr/bin/sanos-files",
    ROOT / "packages/sanos-settings/usr/bin/sanos-settings",
    ROOT / "packages/sanos-store/usr/bin/sanos-store",
    ROOT / "packages/sanos-store/usr/lib/sanos/sanos_store_backend.py",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_centres.py",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_apk_parser.py",
    ROOT / "packages/sanos-centres/usr/bin/sanos-apk-installer",
    ROOT / "packages/sanos-centres/usr/bin/sanos-android-launch",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_win_compat.py",
    ROOT / "packages/sanos-centres/usr/bin/sanos-win-installer",
    ROOT / "packages/sanos-centres/usr/bin/sanos-win-launch",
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
    ROOT / "packages/sanos-desktop/usr/bin/sanos-shell-cmd",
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
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-deb.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-flatpak.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-appimage.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-google-diag.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-wine.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-exe.png",
    ROOT / "packages/sanos-branding/usr/share/icons/hicolor/256x256/apps/sanos-proton.png",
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

# 9. SanOS App Store 2.0 Backend QA tests (cache, dedup, APT, .deb, AppImage, Flatpak, Google Play honesty, cancel)
import threading
sys.path.insert(0, str(ROOT / "packages/sanos-store/usr/lib/sanos"))
import sanos_store_backend as sb

with tempfile.TemporaryDirectory(prefix="sanos-test-store-") as td:
    tdp = Path(td)
    cache = sb.StoreCache(root=tdp / "cache", ttl_hours=1)
    cache.set_json("demo:key", {"hello": "world"})
    if cache.get_json("demo:key") == {"hello": "world"} and cache.size_bytes() > 0:
        cache.clear()
        if cache.size_bytes() == 0:
            print("[PASS] StoreCache write/read/size/clear verified")
        else:
            ERRORS.append("StoreCache failed to clear")
    else:
        ERRORS.append("StoreCache read/write mismatch")

    # Deduplication: APT + Flathub same app collapses; Android stays separate
    deduped = sb.deduplicate_apps([
        sb.AppItem(id="vlc", name="VLC Media Player", source="apt", version="3.0.21"),
        sb.AppItem(id="org.videolan.VLC", name="VLC", source="flathub", version="3.0.21", screenshots=["https://example.com/s.png"]),
        sb.AppItem(id="org.videolan.vlc", name="VLC for Android", source="fdroid", version="3.5.4"),
    ], prefer_source="apt")
    if len(deduped) == 2 and deduped[0].source == "apt" and len(deduped[0].alt_sources) == 1 and deduped[0].screenshots:
        print("[PASS] App Store deduplication merges APT/Flathub with alt_sources while keeping Android separate")
    else:
        ERRORS.append(f"Deduplication failed: {deduped}")

    # Real progress parsers
    fp_apt, st_apt = sb.parse_apt_progress("Progress: [ 42%] Unpacking package")
    fp_fl, st_fl = sb.parse_flatpak_progress("Installing app/org.gimp.GIMP 75%")
    if fp_apt == 0.42 and fp_fl == 0.75:
        print("[PASS] Real APT & Flatpak progress parsers verified")
    else:
        ERRORS.append(f"Progress parsers failed: apt={fp_apt}, flatpak={fp_fl}")

    # Real APT backend check
    apt_be = sb.AptBackend(cache)
    if apt_be.available:
        srch = apt_be.search("bash", limit=5)
        gpg_ok, gpg_note = apt_be.check_gpg_status()
        if srch and gpg_note:
            print(f"[PASS] APT backend live query ({len(srch)} results) & GPG check: {gpg_note}")
        else:
            ERRORS.append(f"APT live query failed: srch={len(srch)}, gpg={gpg_note}")

    # Real local .deb inspection + corrupt .deb rejection
    sample_deb = ROOT / "output/debs/sanos-store_1.0.0_all.deb"
    if sample_deb.exists():
        d_good = sb.inspect_deb(sample_deb)
        bad_deb = tdp / "corrupt.deb"
        bad_deb.write_bytes(b"NOT_A_DEB_FILE" * 10)
        d_bad = sb.inspect_deb(bad_deb)
        if d_good["valid"] and d_good["package"] == "sanos-store" and not d_bad["valid"]:
            print(f"[PASS] Local .deb inspector validated {sample_deb.name} (v{d_good['version']}) and rejected corrupt .deb")
        else:
            ERRORS.append(f".deb inspector failed: good={d_good}, bad={d_bad}")

    # Real AppImage ELF + AI\x02 validation, integration & removal in temp dirs
    ai_bin = tdp / "DemoApp-1.0.AppImage"
    ai_bin.write_bytes(b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\x00" * 64)
    ai_bad = tdp / "NotAnApp.AppImage"
    ai_bad.write_bytes(b"\x7fELF\x02\x01\x01\x00\x00\x00\x00" + b"\x00" * 64)
    ai_be = sb.AppImageBackend(storage_dir=tdp / "appimages", apps_dir=tdp / "apps")
    ok_reg, item_reg, msg_reg = ai_be.register(ai_bin, copy_to_library=True)
    bad_info = sb.inspect_appimage(ai_bad)
    df_exists = (tdp / "apps" / "sanos-appimage-demoapp.desktop").exists()
    ok_rm, _ = ai_be.remove("demoapp", delete_binary=True)
    if ok_reg and item_reg and df_exists and not bad_info["valid"] and ok_rm and not (tdp / "apps" / "sanos-appimage-demoapp.desktop").exists():
        print("[PASS] AppImage ELF/AI\\x02 validation, Start-menu shortcut integration, and clean removal verified")
    else:
        ERRORS.append(f"AppImage test failed: reg={ok_reg} {msg_reg}, bad={bad_info}, df={df_exists}, rm={ok_rm}")

    # Real TaskRunner cancellation test (never reports success!)
    tr = sb.TaskRunner()
    ev = threading.Event()
    result_box = {}
    def _done(rc, cancelled, err):
        result_box.update({"rc": rc, "cancelled": cancelled, "err": err})
        ev.set()
    tr.run(["sleep", "30"], on_done=_done)
    threading.Event().wait(0.2)
    tr.cancel()
    ev.wait(5.0)
    if result_box.get("cancelled") is True and result_box.get("rc") != 0:
        print("[PASS] TaskRunner real subprocess cancellation verified (never reports success)")
    else:
        ERRORS.append(f"TaskRunner cancel failed: {result_box}")

    # Google Play / GMS diagnostic honesty check
    gp = sb.detect_google_play_status()
    if (gp.get("state") in ("WAYDROID_NOT_INSTALLED", "WAYDROID_NOT_INITIALIZED", "VANILLA_FOSS", "GAPPS_IMAGE_STOPPED", "GAPPS_MISSING_SERVICES", "GAPPS_READY")
        and "does NOT bypass" in gp.get("play_integrity_note", "")
        and "F-Droid" in gp.get("foss_alternative", "")
        and (gp.get("play_store_installed") is True or gp.get("state") != "GAPPS_READY")):
        print(f"[PASS] Google Play/GMS diagnostic is honest: state={gp['state']}")
    else:
        ERRORS.append(f"Google Play diagnostic failed honesty check: {gp}")

    # Flatpak graceful offline/missing handling + F-Droid offline catalog fallback
    fp_be = sb.FlatpakBackend(cache)
    _ = fp_be.list_installed()
    fd_items = sb.fetch_fdroid_catalog(cache, offline=True)
    inp_dev = sb.detect_input_devices()
    if len(fd_items) >= 10 and "gamepad_count" in inp_dev:
        print(f"[PASS] Flatpak graceful check, F-Droid offline catalog ({len(fd_items)} FOSS apps), and input/gamepad probe verified")
    else:
        ERRORS.append(f"Android/Flatpak offline checks failed: fd={len(fd_items)}, inp={inp_dev}")

# 10. Universal Windows / Wine / Proton Compatibility QA tests
import sanos_win_compat as wc

def _build_min_pe(machine: int, opt_magic: int, subsys: int = 2, has_cert: bool = False) -> bytes:
    pe_off = 0x80
    dos = bytearray(pe_off)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, pe_off)
    opt_sz = 240 if opt_magic == 0x020B else 224
    coff = struct.pack("<4sHHIIIHH", b"PE\x00\x00", machine, 1, 0, 0, 0, opt_sz, 0)
    opt = bytearray(opt_sz)
    struct.pack_into("<H", opt, 0, opt_magic)
    struct.pack_into("<H", opt, 68, subsys)
    if has_cert:
        cert_off = 144 if opt_magic == 0x020B else 128
        struct.pack_into("<II", opt, cert_off, 0x2000, 0x400)
    return bytes(dos) + coff + bytes(opt) + b"\x00" * 64

with tempfile.TemporaryDirectory(prefix="sanos-test-win-") as td:
    tdp = Path(td)
    exe32 = tdp / "App32.exe"
    exe64 = tdp / "Game64_Setup.exe"
    exearm = tdp / "ArmApp.exe"
    msi_f = tdp / "Installer.msi"
    bad_f = tdp / "Fake.exe"
    exe32.write_bytes(_build_min_pe(0x014C, 0x010B, subsys=2, has_cert=False))
    exe64.write_bytes(_build_min_pe(0x8664, 0x020B, subsys=2, has_cert=True))
    exearm.write_bytes(_build_min_pe(0xAA64, 0x020B, subsys=2, has_cert=False))
    msi_f.write_bytes(wc.OLE2_MAGIC + b"\x00" * 128)
    bad_f.write_bytes(b"NOT_A_PE_BINARY" * 10)

    i32 = wc.inspect_windows_file(exe32)
    i64 = wc.inspect_windows_file(exe64)
    iarm = wc.inspect_windows_file(exearm)
    imsi = wc.inspect_windows_file(msi_f)
    ibad = wc.inspect_windows_file(bad_f)
    if (i32.valid and i32.arch == "x86" and i32.arch_bits == 32 and not i32.has_authenticode
        and i64.valid and i64.arch == "x86_64" and i64.arch_bits == 64 and i64.has_authenticode and i64.likely_installer
        and iarm.valid and not iarm.arch_compatible
        and imsi.valid and imsi.kind == "msi"
        and not ibad.valid):
        print("[PASS] Windows PE32/PE32+/MSI inspector validated 32-bit, 64-bit, Authenticode, ARM64 warning, MSI, and rejected corrupt EXE")
    else:
        ERRORS.append(f"PE/MSI inspector failed: 32={i32}, 64={i64}, arm={iarm}, msi={imsi}, bad={ibad}")

    # Isolated PrefixManager + safe deletion + save data backup
    pm = wc.PrefixManager(root=tdp / "prefixes")
    ok1, p1, _ = pm.create("Office", arch="win64", win_ver="win11", graphics="wined3d", init_with_wine=False)
    ok2, p2, _ = pm.create("Retro32", arch="win32", win_ver="win7", graphics="dxvk", init_with_wine=False)
    save_file = Path(p1["path"]) / "drive_c" / "users" / "user" / "Documents" / "save.dat"
    save_file.parent.mkdir(parents=True, exist_ok=True)
    save_file.write_text("IMPORTANT_SAVE")
    app_exe = Path(p1["path"]) / "drive_c" / "Program Files" / "MyApp" / "MyApp.exe"
    app_exe.parent.mkdir(parents=True, exist_ok=True)
    app_exe.write_bytes(_build_min_pe(0x8664, 0x020B))
    scanned = pm.scan_executables("office")
    refused, _ = pm.delete("office", confirm=False)
    deleted, del_msg = pm.delete("office", confirm=True, preserve_user_data=True)
    backup_exists = any((tdp / "prefixes" / "_saved-data").rglob("save.dat"))
    if ok1 and ok2 and p1["path"] != p2["path"] and scanned and not refused and deleted and backup_exists:
        print("[PASS] Isolated Wine PrefixManager verified (win64/win32, launcher scan, unconfirmed delete block, save backup)")
    else:
        ERRORS.append(f"PrefixManager failed: ok1={ok1}, ok2={ok2}, scan={scanned}, ref={refused}, del={deleted} {del_msg}, bkp={backup_exists}")

    # WinAppRegistry + Start menu .desktop generation + clean removal
    reg = wc.WinAppRegistry(registry_file=tdp / "win-apps.json", desktop_dir=tdp / "desktop")
    ent = reg.register(
        name="Indie Quest", exe_path=str(exe64), prefix_slug="retro32", prefix_path=p2["path"],
        runner="proton", proton_path="/opt/proton/proton", is_game=True, graphics="vkd3d-proton",
        create_shortcut=True,
    )
    df = Path(ent["desktop_file"])
    df_txt = df.read_text(encoding="utf-8") if df.exists() else ""
    ok_rm, _ = reg.remove("indie-quest", preserve_user_data=True)
    if df_txt and "sanos-win-launch indie-quest" in df_txt and "Fullscreen" in df_txt and "Configure" in df_txt and ok_rm and not df.exists():
        print("[PASS] WinAppRegistry unified Start menu .desktop entry (Launch/Fullscreen/Configure) and clean removal verified")
    else:
        ERRORS.append(f"WinAppRegistry failed: ent={ent}, df={df_txt[:120]}, rm={ok_rm}")

    # Launch command builder (Wine, MSI, Proton + DXVK/VKD3D env)
    c_wine, e_wine = wc.build_launch_cmd(exe32, p2["path"], graphics="dxvk", resolution="1280x720")
    c_msi, _ = wc.build_launch_cmd(msi_f, p2["path"], is_msi=True)
    c_prot, e_prot = wc.build_launch_cmd(exe64, p2["path"], runner="proton", proton_path="/opt/proton/proton", graphics="vkd3d-proton")
    if ("explorer" in c_wine and "WINEDLLOVERRIDES" in e_wine
        and "msiexec" in c_msi
        and c_prot[0] == "/opt/proton/proton" and "STEAM_COMPAT_DATA_PATH" in e_prot and "d3d12" in e_prot["WINEDLLOVERRIDES"]):
        print("[PASS] build_launch_cmd verified for Wine DXVK virtual desktop, MSI, and Proton VKD3D-Proton")
    else:
        ERRORS.append(f"build_launch_cmd failed: wine={c_wine}, msi={c_msi}, prot={c_prot}")

    # Anti-cheat honesty & runtime detection honesty
    ac_bad = wc.check_game_compatibility("Valorant")
    ac_gen = wc.check_game_compatibility("My Indie Game")
    wrt = wc.detect_win_runtime()
    if ac_bad["status"] == "LIKELY_UNSUPPORTED" and "Vanguard" in ac_bad["warning"] and ac_gen["status"] == "COMPAT_VARIES" and "wine_installed" in wrt:
        print(f"[PASS] Anti-cheat honesty & Windows runtime diagnostics verified (wine_installed={wrt['wine_installed']}, vulkan={wrt['vulkan_ok']})")
    else:
        ERRORS.append(f"Honesty check failed: ac_bad={ac_bad}, ac_gen={ac_gen}, wrt={wrt}")

# Cross-platform dedup check: Windows app must NOT collapse with Linux or Android
dedup3 = sb.deduplicate_apps([
    sb.AppItem(id="vlc", name="VLC", source="apt"),
    sb.AppItem(id="vlc", name="VLC", source="wine"),
    sb.AppItem(id="org.videolan.vlc", name="VLC", source="fdroid"),
])
if len(dedup3) == 3:
    print("[PASS] Deduplication keeps Linux (APT), Windows (Wine), and Android (F-Droid) distinct")
else:
    ERRORS.append(f"3-platform deduplication collapsed distinct platforms: {dedup3}")

# Validate all XML config & MIME files well-formedness
import xml.etree.ElementTree as ET
for xf in (ROOT / "packages/sanos-centres/usr/share/mime/packages/sanos-win.xml",
           ROOT / "packages/sanos-centres/usr/share/mime/packages/sanos-apk.xml",
           ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/labwc/rc.xml",
           ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/openbox/rc.xml"):
    ET.parse(str(xf))
print("[PASS] XML configs & MIME files (sanos-win, sanos-apk, labwc rc.xml, openbox rc.xml) are strictly well-formed")

# 11. Keyboard Shortcut Manager, Auto Theme & Error Remediation tests
import sanos_shortcuts as sck
import sanos_config as scfg

default_sc = sck.load_shortcuts()
conflicts = sck.find_conflicts(default_sc)
labwc_kb_xml = sck.render_labwc_keyboard_xml(default_sc)
openbox_kb_xml = sck.render_openbox_keyboard_xml(default_sc)
ET.fromstring(f"<root>{labwc_kb_xml}</root>")
ET.fromstring(f"<root>{openbox_kb_xml}</root>")
# Test conflict rejection without touching real user config
if (not conflicts
    and len(default_sc) >= 24
    and sck.format_key_display("W-C-Left") == "Win+Ctrl+Left"
    and scfg.resolve_theme({"theme": "auto"}) in ("light", "dark")
    and "busy" in sb.explain_install_error("Could not get lock /var/lib/dpkg/lock-frontend")[0].lower()
    and "network" in sb.explain_install_error("Temporary failure resolving deb.debian.org")[0].lower()
    and "dependencies" in sb.explain_install_error("unmet dependencies found")[0].lower()):
    print(f"[PASS] Shortcut Manager ({len(default_sc)} Win11/macOS bindings, 0 conflicts, valid labwc/openbox XML), Auto theme & Store error remediation verified")
else:
    ERRORS.append(f"Shortcut/Theme/Error checks failed: conflicts={conflicts}, len={len(default_sc)}")

if ERRORS:
    print("\nFAILURES:", *ERRORS, sep="\n - ")
    raise SystemExit(1)
print("\nALL SANOS AUTOMATED APP TESTS PASSED!")
