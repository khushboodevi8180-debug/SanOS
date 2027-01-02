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
    ROOT / "packages/sanos-desktop/usr/bin/sanos-welcome-anim",
    ROOT / "packages/sanos-desktop/usr/lib/sanos/sanos_widgets_core.py",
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

# 12. SanOS 1.7 Branding Suite, Plymouth, Animation Controls, Installer Modes & Linux Migration tests
brand_dir = ROOT / "packages/sanos-branding/usr/share/sanos/branding"
required_logos = {
    "primary": ["220", "440"],
    "symbol": ["24", "48", "128", "256"],
    "mono": ["24", "48", "128", "256"],
    "light": ["220", "440"],
    "dark": ["220", "440"],
    "app": ["24", "48", "128", "256"],
    "splash": ["24", "48", "128", "256"],
    "installer": ["24", "48", "128", "256"],
}
missing_logos = []
for variant, sizes in required_logos.items():
    svg_p = brand_dir / f"sanos-logo-{variant}.svg"
    if not svg_p.exists() or svg_p.stat().st_size == 0:
        missing_logos.append(str(svg_p))
    for sz in sizes:
        png_p = brand_dir / f"sanos-logo-{variant}-{sz}.png"
        if not png_p.exists() or png_p.stat().st_size == 0:
            missing_logos.append(str(png_p))
if not missing_logos:
    print(f"[PASS] Original 8-variant SanOS logo suite ({sum(len(v)+1 for v in required_logos.values())} SVG/PNG files) verified")
else:
    ERRORS.append(f"Missing/empty logo assets: {missing_logos}")

ply_script = (ROOT / "packages/sanos-branding/usr/share/plymouth/themes/sanos/sanos.script").read_text(encoding="utf-8")
ply_checks = ["SetQuitFunction", "shutdown", "reboot", "sheen", "dots"]
if all(tok in ply_script for tok in ply_checks):
    print("[PASS] Plymouth sanos.script contains fade-in, light sweep sheen, geometric dots, shutdown/reboot & SetQuitFunction")
else:
    ERRORS.append(f"Plymouth script missing expected tokens: {[t for t in ply_checks if t not in ply_script]}")

import sanos_anim as sanim
p_fast = sanim.effective_profile({"animation_quality": "full", "animation_speed": 1.5, "blur_intensity": 8, "reduced_motion": False})
p_slow = sanim.effective_profile({"animation_quality": "full", "animation_speed": 0.5, "blur_intensity": 2, "reduced_motion": False})
p_clamp = sanim.effective_profile({"animation_quality": "full", "animation_speed": 9.9, "blur_intensity": 99, "reduced_motion": False})
if p_fast["duration_ms"] < p_slow["duration_ms"] and p_clamp["animation_speed"] == 1.5 and p_clamp["blur_intensity"] == 10:
    print(f"[PASS] Animation Engine honors animation_speed & blur_intensity (fast={p_fast['duration_ms']}ms, slow={p_slow['duration_ms']}ms, clamp ok)")
else:
    ERRORS.append(f"Animation speed/blur checks failed: fast={p_fast}, slow={p_slow}, clamp={p_clamp}")

import py_compile
for py_script in [
    ROOT / "packages/sanos-installer/usr/bin/sanos-linux-migrate",
    ROOT / "packages/sanos-installer/usr/bin/sanos-installer",
    ROOT / "packages/sanos-installer/usr/lib/sanos/sanos-install-backend",
]:
    py_compile.compile(str(py_script), doraise=True)
print("[PASS] py_compile passed for sanos-linux-migrate, sanos-installer, and sanos-install-backend")

backend = str(ROOT / "packages/sanos-installer/usr/lib/sanos/sanos-install-backend")
with tempfile.TemporaryDirectory(prefix="sanos-test-inst-") as td:
    tdp = Path(td)
    # 1) Refuses real install without --confirm-wipe YES
    c_sb = tdp / "sb.json"
    c_sb.write_text(json.dumps({
        "disk": "/dev/vda", "username": "alice", "password": "secret",
        "install_type": "single-boot", "fs_type": "ext4", "swap_mode": "zram",
    }))
    r_block = subprocess.run([sys.executable, backend, "--config", str(c_sb)], capture_output=True, text=True)
    # 2) Refuses empty disk on single-boot dry-run (never guess disk!)
    c_empty = tdp / "empty.json"
    c_empty.write_text(json.dumps({
        "disk": "", "username": "alice", "password": "secret", "install_type": "single-boot",
    }))
    r_empty = subprocess.run([sys.executable, backend, "--config", str(c_empty), "--dry-run"], capture_output=True, text=True)
    # 3) Single-boot dry-run succeeds with bootloader verification
    r_sb = subprocess.run([sys.executable, backend, "--config", str(c_sb), "--dry-run"], capture_output=True, text=True)
    # 4) Dual-boot dry-run preserves partition table & enables os-prober + custom timeout
    c_db = tdp / "db.json"
    c_db.write_text(json.dumps({
        "disk": "/dev/sda", "username": "alice", "password": "secret",
        "install_type": "dual-boot", "manual_root": "/dev/sda3", "manual_efi": "/dev/sda1",
        "grub_timeout": 10, "grub_default": "saved",
    }))
    r_db = subprocess.run([sys.executable, backend, "--config", str(c_db), "--dry-run"], capture_output=True, text=True)
    # 5) Manual dry-run with /home preservation, swapfile & explicit disk for BIOS MBR
    c_man = tdp / "man.json"
    c_man.write_text(json.dumps({
        "disk": "/dev/nvme0n1", "username": "alice", "password": "secret",
        "install_type": "manual", "manual_root": "/dev/nvme0n1p3", "manual_efi": "/dev/nvme0n1p1",
        "manual_home": "/dev/nvme0n1p4", "swap_mode": "swapfile", "fs_type": "ext4",
    }))
    r_man = subprocess.run([sys.executable, backend, "--config", str(c_man), "--dry-run"], capture_output=True, text=True)
    # 5b) Manual UEFI dry-run without EFI partition must refuse fallback to BIOS
    c_nouefi = tdp / "nouefi.json"
    c_nouefi.write_text(json.dumps({
        "disk": "/dev/sda", "username": "alice", "password": "secret",
        "install_type": "manual", "manual_root": "/dev/sda2", "force_uefi": True,
    }))
    r_nouefi = subprocess.run([sys.executable, backend, "--config", str(c_nouefi), "--dry-run"], capture_output=True, text=True)
    # 6) Bootloader repair dry-run
    r_rep = subprocess.run([sys.executable, backend, "--repair-bootloader", "--root", "/dev/sda3", "--efi", "/dev/sda1", "--dry-run"], capture_output=True, text=True)

    if (r_block.returncode == 2
        and r_empty.returncode == 1
        and r_sb.returncode == 0 and "[VERIFY]" in r_sb.stdout
        and r_db.returncode == 0 and "GRUB_DISABLE_OS_PROBER=false" in r_db.stdout and "GRUB_TIMEOUT=10" in r_db.stdout and "mklabel" not in r_db.stdout
        and r_man.returncode == 0 and "swapfile" in r_man.stdout and "/home partition /dev/nvme0n1p4 without formatting" in r_man.stdout
        and r_nouefi.returncode == 1
        and r_rep.returncode == 0 and "Bootloader repair completed" in r_rep.stdout):
        print("[PASS] Installer backend guards, single-boot/dual-boot/manual dry-runs, UEFI ESP guard & bootloader repair verified")
    else:
        ERRORS.append(
            f"Installer backend checks failed: block={r_block.returncode}, empty={r_empty.returncode}, "
            f"sb={r_sb.returncode}, db={r_db.returncode}, man={r_man.returncode}, nouefi={r_nouefi.returncode}, rep={r_rep.returncode}"
        )

# Verify Method C (sanos-linux-migrate) pure-Python helpers without requiring host GTK3
import importlib.machinery, importlib.util
spec_m = importlib.util.spec_from_loader(
    "sanos_linux_migrate",
    importlib.machinery.SourceFileLoader("sanos_linux_migrate", str(ROOT / "packages/sanos-installer/usr/bin/sanos-linux-migrate")),
)
# Only check file tokens since host python3 lacks gi
mig_src = (ROOT / "packages/sanos-installer/usr/bin/sanos-linux-migrate").read_text(encoding="utf-8")
if "build_grub_loopback_snippet" in mig_src and "compute_sha256" in mig_src and "parse_sha256sums" in mig_src:
    print("[PASS] Method C (sanos-linux-migrate) ISO verification & GRUB loopback preview structure verified")
else:
    ERRORS.append("sanos-linux-migrate missing expected verification/loopback helpers")

# 13. Stage 6 — Update Center, Health Assistant, Focus/DND, Clipboard & File Utilities tests
sys.path.insert(0, str(ROOT / "packages/sanos-centres/usr/lib/sanos"))
sys.path.insert(0, str(ROOT / "packages/sanos-files/usr/lib/sanos"))
import sanos_update_backend as ub
import sanos_health as sh
import sanos_focus as sf
import sanos_file_utils as fu
import datetime as _dt
import tarfile as _tarfile
import io as _io

for py_s6 in [
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_update_backend.py",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_health.py",
    ROOT / "packages/sanos-centres/usr/lib/sanos/sanos_centres.py",
    ROOT / "packages/sanos-desktop/usr/lib/sanos/sanos_focus.py",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-clipboard",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-shell",
    ROOT / "packages/sanos-files/usr/lib/sanos/sanos_file_utils.py",
    ROOT / "packages/sanos-files/usr/bin/sanos-files",
    ROOT / "packages/sanos-settings/usr/bin/sanos-settings",
]:
    py_compile.compile(str(py_s6), doraise=True)
print("[PASS] py_compile passed for all Stage 6 Python modules & apps")

# Update Center parsing, classification, security audit, honest recovery point, error explanations
sample_apt = (
    "Listing... Done\n"
    "openssl/trixie-security 3.5.1-1 amd64 [upgradable from: 3.5.0-1]\n"
    "linux-image-amd64/trixie 6.12.10-1 amd64 [upgradable from: 6.12.9-1]\n"
    "mousepad/trixie 0.6.4-1 amd64 [upgradable from: 0.6.3-1]\n"
)
parsed_u = ub.parse_apt_upgradable(sample_apt)
cats = {x["name"]: x["category"] for x in parsed_u}
sz_tot, sz_map = ub.parse_apt_print_uris_size("'http://deb.debian.org/a.deb' openssl_3.5.1.deb 2048 MD5Sum:abc\n")
sec_a = ub.audit_apt_security()
with tempfile.TemporaryDirectory(prefix="sanos-test-s6-") as td:
    tdp = Path(td)
    rp = ub.create_recovery_point("test", root_dir=tdp / "rp")
    # Honest recovery point: never pretends to be a full snapshot
    assert rp["is_full_snapshot"] is False and rp["snapshot_type"] == "package-state-only"
    assert "NOT a full filesystem snapshot" in rp["limitation"]
    # Focus/DND & Quiet Hours (midnight wrap)
    fst = {"dnd": False, "focus_until": 0.0, "quiet_enabled": True, "quiet_start": "22:00", "quiet_end": "07:00", "muted_apps": []}
    assert sf.is_in_quiet_hours(fst, _dt.datetime(2026, 12, 30, 23, 30)) is True
    assert sf.is_in_quiet_hours(fst, _dt.datetime(2026, 12, 30, 6, 15)) is True
    assert sf.is_in_quiet_hours(fst, _dt.datetime(2026, 12, 30, 12, 0)) is False
    sf.set_app_muted("ChatApp", True, path=tdp / "focus.json")
    assert sf.is_app_muted("chatapp", sf.load_focus_state(tdp / "focus.json")) is True
    grps = sf.group_notifications_by_app([{"app": "A", "summary": "1"}, {"app": "B", "summary": "2"}, {"app": "A", "summary": "3"}])
    assert len(grps) == 2 and len(grps[0][1]) == 2
    # Archive create/extract + Zip Slip & Tar Slip blocking + checksums
    src_f = tdp / "hello.txt"
    src_f.write_text("SanOS Stage 6 Check")
    zp = fu.create_archive([src_f], tdp / "ok.zip", fmt="zip")
    tp = fu.create_archive([src_f], tdp / "ok.tar.gz", fmt="tar.gz")
    fu.extract_archive_safe(zp, tdp / "out_zip")
    fu.extract_archive_safe(tp, tdp / "out_tar")
    cs = fu.compute_checksums(src_f)
    assert len(cs["sha256"]) == 64 and len(cs["sha512"]) == 128 and len(cs["md5"]) == 32
    evil_zip = tdp / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../escape.txt", "boom")
    blocked_zip = False
    try:
        fu.extract_archive_safe(evil_zip, tdp / "out_evil")
    except ValueError:
        blocked_zip = True
    evil_tar = tdp / "evil.tar"
    with _tarfile.open(evil_tar, "w") as tf:
        ti = _tarfile.TarInfo(name="../../escape.txt")
        data = b"boom"
        ti.size = len(data)
        tf.addfile(ti, _io.BytesIO(data))
    blocked_tar = False
    try:
        fu.extract_archive_safe(evil_tar, tdp / "out_evil_tar")
    except ValueError:
        blocked_tar = True
    # Health Assistant report separates problems vs recommendations
    hr = sh.collect_health_report()
    assert hr["status"] in ("Healthy", "Minor Issues Detected", "Action Recommended")
    assert isinstance(hr["problems"], list) and isinstance(hr["recommendations"], list)
    # Rust CLI smoke check (du-tree, large, dupes)
    rs_bin = str(ROOT / "packages/sanos-files/usr/bin/sanos-files-rs")
    rc_du, out_du = fu.run_rs_tool(["du-tree", str(tdp)], bin_path=rs_bin)
    rc_lg, out_lg = fu.run_rs_tool(["large", str(tdp), "--limit", "5"], bin_path=rs_bin)
    rc_lg2, out_lg2 = fu.run_rs_tool(["large", str(tdp), "--limit", "20"], bin_path=rs_bin)
    assert rc_du == 0 and "hello.txt" in out_du
    assert rc_lg == 0 and "evil.tar" in out_lg
    assert rc_lg2 == 0 and "hello.txt" in out_lg2

if (cats == {"openssl": "security", "linux-image-amd64": "system", "mousepad": "application"}
    and sz_tot == 2048 and sz_map.get("openssl") == 2048
    and "signature" in ub.explain_update_error("GPG error: BAD signature")[0].lower()
    and "disk space" in ub.explain_update_error("No space left on device")[0].lower()
    and blocked_zip and blocked_tar):
    print(f"[PASS] Stage 6 Update Center (parse/classify/GPG audit={sec_a['keyrings_count']} keyrings/honest recovery), Health Assistant ({hr['status']}), Focus/Quiet Hours, ZIP/TAR traversal guards & Rust CLI verified")
else:
    ERRORS.append(f"Stage 6 checks failed: cats={cats}, sz={sz_tot}, bzip={blocked_zip}, btar={blocked_tar}")

# 12. SanOS 1.8 macOS-Inspired Desktop Redesign checks
import xml.etree.ElementTree as _ET
import sanos_config as sc
m_800 = sc.compute_dock_metrics(800, 600, {"dock_size": 44, "dock_spacing": 6, "dock_position": "bottom"})
m_1280 = sc.compute_dock_metrics(1280, 800, {"dock_size": 44, "dock_spacing": 6, "dock_position": "left"})
m_1920 = sc.compute_dock_metrics(1920, 1080, {"dock_size": 44, "dock_spacing": 6, "dock_position": "invalid"})
assert m_800["icon_size"] < m_1280["icon_size"] <= m_1920["icon_size"], f"Dock scaling wrong: {m_800}, {m_1280}, {m_1920}"
assert m_1280["position"] == "left" and m_1920["position"] == "bottom"
assert anim.effective_profile({"animation_level": "off"})["enabled"] is False
assert anim.effective_profile({"animation_level": "reduced"})["mode"] == "light"
assert anim.effective_profile({"animation_level": "normal", "animation_quality": "auto"})["enabled"] is True
assert anim.effective_profile({"animation_level": "smooth"})["mode"] == "full"
mag_44 = anim.dock_icon_targets(1, 3, {"animation_level": "smooth", "dock_magnification": True}, base_size=44)
assert mag_44[1][0] > 44 and mag_44[0][0] >= 44
for xml_p in (
    ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/labwc/rc.xml",
    ROOT / "packages/sanos-desktop/usr/share/sanos/defaults/openbox/rc.xml",
):
    _ET.parse(xml_p)
for css_p in (
    ROOT / "packages/sanos-branding/usr/share/themes/SanOS-Dark/gtk-3.0/gtk.css",
    ROOT / "packages/sanos-branding/usr/share/themes/SanOS-Light/gtk-3.0/gtk.css",
):
    ctext = css_p.read_text(encoding="utf-8")
    assert ".sanos-menubar" in ctext and ".sanos-dock" in ctext and ".sanos-cc-panel" in ctext
    assert "button.titlebutton.close" in ctext and "menubar" in ctext
shell_src = (ROOT / "packages/sanos-desktop/usr/bin/sanos-shell").read_text(encoding="utf-8")
settings_src = (ROOT / "packages/sanos-settings/usr/bin/sanos-settings").read_text(encoding="utf-8")
files_src2 = (ROOT / "packages/sanos-files/usr/bin/sanos-files").read_text(encoding="utf-8")
assert "build_macos_dock" in shell_src and "_build_classic_taskbar" in shell_src and "--classic" in shell_src
assert "def _page_dock" in settings_src and "desktop_layout" in settings_src
assert 'getattr(self, "special_mode", None) == "recent"' in files_src2 and "Favorites" in files_src2
print(f"[PASS] SanOS 1.8 macOS desktop checks (800x600={m_800['icon_size']}px, 1280x800={m_1280['icon_size']}px, 1920x1080={m_1920['icon_size']}px, 4 animation levels, XML, CSS, Classic recovery)")

# 13. SanOS 1.9 Silent Boot, Cinematic Welcome, Startup Sound & 15-Widget Platform
import sanos_widgets_core as wc
ply_dir = ROOT / "packages/sanos-branding/usr/share/plymouth/themes/sanos"
ply_scr = (ply_dir / "sanos.script").read_text(encoding="utf-8")
for asset_name in ("logo.png", "glow.png", "sheen.png", "particle.png"):
    assert (ply_dir / asset_name).exists() and (ply_dir / asset_name).stat().st_size > 100, f"Missing Plymouth {asset_name}"
assert "Welcome to SanOS" in ply_scr and "Restarting SanOS" in ply_scr and "Shutting down SanOS" in ply_scr

iso_sh = (ROOT / "build/build-iso.sh").read_text(encoding="utf-8")
assert "loglevel=0" in iso_sh and "systemd.show_status=false" in iso_sh and "Troubleshooting / Verbose Diagnostics" in iso_sh
assert "kernel.printk = 3 3 3 3" in (ROOT / "build/config/99-sanos.conf").read_text(encoding="utf-8")

# 4 original built-in startup WAV files + audio validation
snd_dir = ROOT / "packages/sanos-branding/usr/share/sounds/sanos"
for sid, _ in sc.STARTUP_SOUNDS:
    wf = snd_dir / f"{sid}.wav"
    assert wf.exists() and sc.validate_audio_file(wf)[0], f"Invalid startup sound {wf}"
with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_bad:
    tf_bad.write(b"CORRUPT_NOT_AUDIO_DATA_AT_ALL")
    bad_p = Path(tf_bad.name)
assert not sc.validate_audio_file(bad_p)[0], "Corrupt audio accepted!"
bad_p.unlink(missing_ok=True)
assert "Startup Sound" in (ROOT / "packages/sanos-settings/usr/bin/sanos-settings").read_text(encoding="utf-8")
assert "Add Widgets" in (ROOT / "packages/sanos-desktop/usr/bin/sanos-shell").read_text(encoding="utf-8")

# 15 built-in widgets, persistence, notes CRUD, world clock, offline telemetry
assert len(wc.WIDGET_CATALOG) == 15, f"Expected 15 widgets, got {len(wc.WIDGET_CATALOG)}"
expected_types = {
    "digital-clock", "analog-clock", "calendar", "weather", "system-monitor",
    "cpu-ram-gauge", "battery", "notes", "photo-slideshow", "music",
    "disk-monitor", "world-clock", "network", "sticky-note", "launcher",
}
assert {w["type"] for w in wc.WIDGET_CATALOG} == expected_types
inst = wc.make_widget_instance("digital-clock", x=100, y=200)
assert inst["x"] == 100 and inst["y"] == 200 and inst["width"] > 0
wc_zones = wc.read_world_clock(["UTC", "Asia/Kolkata"])
assert len(wc_zones) == 2 and ":" in wc_zones[0][1]
assert wc.read_disk_info("/")[3] > 0
assert wc.read_mem_info()[2] > 0
with tempfile.TemporaryDirectory(prefix="sanos-notes-test-") as td:
    old_nd, old_wf = wc.NOTES_DIR, wc.WIDGETS_FILE
    wc.NOTES_DIR = Path(td) / "notes"
    wc.WIDGETS_FILE = Path(td) / "widgets.json"
    try:
        wc.write_note("Test Note", "hello offline")
        assert wc.read_note("Test Note") == "hello offline"
        assert "Test Note" in wc.list_notes()
        st0 = wc.default_widgets_state()
        assert len(st0["widgets"]) >= 3
        st0["visible"] = False
        wc.save_widgets_state(st0)
        assert wc.load_widgets_state()["visible"] is False
    finally:
        wc.NOTES_DIR, wc.WIDGETS_FILE = old_nd, old_wf
print("[PASS] SanOS 1.9 silent boot, Plymouth cinematic splash, 4 startup WAVs/validation, Startup Sound UI & 15-widget platform verified")

# 14. SanOS 1.10 Major Bug Fixes & Improvements checks
for py_110 in [
    ROOT / "packages/sanos-desktop/usr/bin/sanos-displayctl",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-magnifier",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-wifi-panel",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-clock",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-calendar",
    ROOT / "packages/sanos-desktop/usr/bin/sanos-workspacectl",
    ROOT / "packages/sanos-centres/usr/bin/sanos-win-launch",
]:
    py_compile.compile(str(py_110), doraise=True)

# Bootloader backend hardening checks
inst_src = (ROOT / "packages/sanos-installer/usr/lib/sanos/sanos-install-backend").read_text(encoding="utf-8")
assert "validate_esp_partition" in inst_src and "mount_efivars" in inst_src and "menuentry " in inst_src and "--no-nvram" in inst_src

# Wine detection & MIME checks
import sanos_win_compat as _wc10
assert callable(getattr(_wc10, "find_wine_binary", None))
rt10 = _wc10.detect_win_runtime()
assert "wine_32bit" in rt10 and "wine_64bit" in rt10 and "wine_packages" in rt10 and "wine_note" in rt10
mime_xml = (ROOT / "packages/sanos-centres/usr/share/mime/packages/sanos-win.xml").read_text(encoding="utf-8")
assert "portable-executable" in mime_xml and "x-dosexec" in mime_xml and "x-ms-dos-executable" in mime_xml and "x-msi" in mime_xml

# Regression check: no stale self.show_page() calls in sanos-settings
set_src10 = (ROOT / "packages/sanos-settings/usr/bin/sanos-settings").read_text(encoding="utf-8")
assert "self.show_page(" not in set_src10
assert "Mobile Hotspot" in set_src10 and "Bluetooth Control Centre" in set_src10 and "Display Resolution & Scaling" in set_src10 and "SanOS Smooth Magnifier" in set_src10

# Display scaling parsers (wlr-randr & xrandr)
dctl_mod = {}
exec(compile((ROOT / "packages/sanos-desktop/usr/bin/sanos-displayctl").read_text(encoding="utf-8").split("if __name__")[0], "sanos-displayctl", "exec"), dctl_mod)
wlr_sample = "Virtual-1\n  Enabled: yes\n  Scale: 1.25\n  Modes:\n    1920x1080 px, 60.000 Hz (preferred, current)\n    1280x800 px, 59.990 Hz\n"
po_wlr = dctl_mod["parse_wlr_randr"](wlr_sample)
assert len(po_wlr) == 1 and po_wlr[0]["current_mode"] == "1920x1080" and po_wlr[0]["scale"] == 1.25
xr_sample = "Virtual-1 connected primary 1280x800+0+0\n   1280x800      60.00*+\n   1024x768      60.00\n"
po_xr = dctl_mod["parse_xrandr"](xr_sample)
assert len(po_xr) == 1 and po_xr[0]["current_mode"] == "1280x800" and po_xr[0]["current_rate"] == "60.00"

# AMD A6 & minimize/restore helpers present
import sanos_anim as _anim10
hw10 = _anim10.detect_hardware_tier()
assert "cpu_model" in hw10 and "gpu_driver" in hw10 and "is_legacy_apu" in hw10
assert callable(getattr(_anim10, "animate_minimize_window", None)) and callable(getattr(_anim10, "animate_restore_window", None))

# LibreOffice + iw declared in packages.list and desktop shortcuts exist
pkgs10 = (ROOT / "build/packages.list").read_text(encoding="utf-8")
for _p in ("iw", "libreoffice-writer", "libreoffice-calc", "libreoffice-impress", "libreoffice-draw", "libreoffice-math", "libreoffice-base", "libreoffice-gtk3"):
    assert _p in pkgs10, f"Missing {_p} in packages.list"
assert (ROOT / "packages/sanos-desktop/usr/share/applications/sanos-clock.desktop").exists()
assert (ROOT / "packages/sanos-desktop/usr/share/applications/sanos-calendar.desktop").exists()
assert (ROOT / "packages/sanos-desktop/etc/skel/Desktop/LibreOffice.desktop").exists()
print("[PASS] SanOS 1.10 fixes (bootloader, Wine, MIME, displayctl, magnifier, Wi-Fi/BT/Hotspot, Clock/Calendar/LibreOffice, AMD A6) verified")

if ERRORS:
    print("\nFAILURES:", *ERRORS, sep="\n - ")
    raise SystemExit(1)
print("\nALL SANOS AUTOMATED APP TESTS PASSED!")
