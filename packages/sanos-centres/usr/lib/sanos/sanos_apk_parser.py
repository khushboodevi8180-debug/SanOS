#!/usr/bin/env python3
"""SanOS real APK validator, Android Binary XML (AXML) parser, and metadata extractor.

Uses pure Python stdlib (100% FOSS, works offline with zero external SDKs).
Optionally enriches label/icon data via aapt2/aapt when installed on the system.
"""

import hashlib
import os
import platform
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

# Android resource chunk types
RES_STRING_POOL_TYPE = 0x0001
RES_XML_TYPE = 0x0003
RES_XML_RESOURCE_MAP_TYPE = 0x0180
RES_XML_START_ELEMENT_TYPE = 0x0102

# Android attribute value types
TYPE_STRING = 0x03
TYPE_INT_DEC = 0x10
TYPE_INT_HEX = 0x11
TYPE_INT_BOOLEAN = 0x12

RES_ID_NAMES = {
    0x01010001: "label",
    0x01010002: "icon",
    0x01010003: "name",
    0x0101020C: "minSdkVersion",
    0x0101021B: "versionCode",
    0x0101021C: "versionName",
    0x01010270: "targetSdkVersion",
}


@dataclass
class ApkMetadata:
    path: str
    valid: bool = False
    error: str = ""
    warnings: list[str] = field(default_factory=list)
    package_name: str = ""
    app_name: str = ""
    version_name: str = ""
    version_code: str = ""
    min_sdk: str = ""
    target_sdk: str = ""
    permissions: list[str] = field(default_factory=list)
    abis: list[str] = field(default_factory=list)
    abi_compatible: bool = True
    signed: bool = False
    sign_info: str = "Unsigned"
    has_dex: bool = False
    size_bytes: int = 0
    sha256: str = ""
    icon_path: str = ""


def _read_string_pool(data: bytes, offset: int) -> tuple[list[str], int]:
    chunk_type, header_size, chunk_size = struct.unpack_from("<HHI", data, offset)
    if chunk_type != RES_STRING_POOL_TYPE or offset + chunk_size > len(data):
        return [], offset
    string_count, _style_count, flags, strings_start, _styles_start = struct.unpack_from(
        "<IIIII", data, offset + 8
    )
    is_utf8 = bool(flags & (1 << 8))
    offsets_base = offset + header_size
    pool_base = offset + strings_start
    strings: list[str] = []
    for i in range(string_count):
        if offsets_base + (i + 1) * 4 > len(data):
            break
        str_off = struct.unpack_from("<I", data, offsets_base + i * 4)[0]
        pos = pool_base + str_off
        if pos >= len(data):
            strings.append("")
            continue
        try:
            if is_utf8:
                # UTF-16 length (1 or 2 bytes), then UTF-8 byte length (1 or 2 bytes)
                u16_len = data[pos]
                pos += 2 if (u16_len & 0x80) else 1
                if pos >= len(data):
                    strings.append("")
                    continue
                u8_len = data[pos]
                if u8_len & 0x80:
                    if pos + 1 >= len(data):
                        strings.append("")
                        continue
                    u8_len = ((u8_len & 0x7F) << 8) | data[pos + 1]
                    pos += 2
                else:
                    pos += 1
                strings.append(data[pos : pos + u8_len].decode("utf-8", errors="replace"))
            else:
                if pos + 2 > len(data):
                    strings.append("")
                    continue
                u16_len = struct.unpack_from("<H", data, pos)[0]
                if u16_len & 0x8000:
                    if pos + 4 > len(data):
                        strings.append("")
                        continue
                    u16_len = ((u16_len & 0x7FFF) << 16) | struct.unpack_from("<H", data, pos + 2)[0]
                    pos += 4
                else:
                    pos += 2
                raw = data[pos : pos + u16_len * 2]
                strings.append(raw.decode("utf-16le", errors="replace"))
        except Exception:
            strings.append("")
    return strings, offset + chunk_size


def parse_axml_manifest(data: bytes) -> dict:
    """Extract manifest metadata (package, version, sdk, label, permissions) from binary AXML."""
    result: dict = {
        "package": "",
        "versionName": "",
        "versionCode": "",
        "minSdkVersion": "",
        "targetSdkVersion": "",
        "label": "",
        "permissions": [],
    }
    if len(data) < 8:
        return result
    chunk_type, header_size, _total_size = struct.unpack_from("<HHI", data, 0)
    if chunk_type != RES_XML_TYPE:
        return result

    pos = header_size
    strings: list[str] = []
    res_ids: list[int] = []

    while pos + 8 <= len(data):
        ctype, chdr, csize = struct.unpack_from("<HHI", data, pos)
        if csize < 8 or pos + csize > len(data):
            break
        if ctype == RES_STRING_POOL_TYPE:
            strings, _ = _read_string_pool(data, pos)
        elif ctype == RES_XML_RESOURCE_MAP_TYPE:
            count = (csize - chdr) // 4
            res_ids = list(struct.unpack_from(f"<{count}I", data, pos + chdr))
        elif ctype == RES_XML_START_ELEMENT_TYPE and pos + 36 <= len(data):
            _ns_idx, name_idx, attr_start, attr_size, attr_count = struct.unpack_from(
                "<IIHHH", data, pos + 16
            )
            tag = strings[name_idx] if 0 <= name_idx < len(strings) else ""
            attrs = {}
            attr_base = pos + 16 + attr_start
            for i in range(attr_count):
                ap = attr_base + i * attr_size
                if ap + 20 > len(data):
                    break
                _a_ns, a_name_idx, a_raw_idx, _val_size, _res0, val_type, val_data = struct.unpack_from(
                    "<IIIHBBI", data, ap
                )
                aname = strings[a_name_idx] if 0 <= a_name_idx < len(strings) else ""
                if not aname and 0 <= a_name_idx < len(res_ids):
                    aname = RES_ID_NAMES.get(res_ids[a_name_idx], "")
                val = ""
                if 0 <= a_raw_idx < len(strings):
                    val = strings[a_raw_idx]
                elif val_type == TYPE_STRING and 0 <= val_data < len(strings):
                    val = strings[val_data]
                elif val_type == TYPE_INT_DEC:
                    val = str(val_data)
                elif val_type == TYPE_INT_HEX:
                    val = f"0x{val_data:x}"
                elif val_type == TYPE_INT_BOOLEAN:
                    val = "true" if val_data != 0 else "false"
                if aname:
                    attrs[aname] = val

            if tag == "manifest":
                result["package"] = attrs.get("package", result["package"])
                result["versionName"] = attrs.get("versionName", result["versionName"])
                result["versionCode"] = attrs.get("versionCode", result["versionCode"])
            elif tag == "uses-sdk":
                result["minSdkVersion"] = attrs.get("minSdkVersion", result["minSdkVersion"])
                result["targetSdkVersion"] = attrs.get("targetSdkVersion", result["targetSdkVersion"])
            elif tag == "uses-permission":
                perm = attrs.get("name", "")
                if perm and perm not in result["permissions"]:
                    result["permissions"].append(perm)
            elif tag == "application" and attrs.get("label"):
                lbl = attrs["label"]
                if not lbl.startswith("@") and not lbl.startswith("0x"):
                    result["label"] = lbl
        pos += csize
    return result


def _detect_apk_v2_signature(apk_path: Path) -> bool:
    """Check for APK Signature Scheme v2/v3 block right before ZIP Central Directory."""
    try:
        size = apk_path.stat().st_size
        if size < 64:
            return False
        with open(apk_path, "rb") as f:
            tail_len = min(size, 65557)
            f.seek(size - tail_len)
            tail = f.read(tail_len)
            eocd_pos = tail.rfind(b"PK\x05\x06")
            if eocd_pos == -1 or eocd_pos + 20 > len(tail):
                return False
            cd_offset = struct.unpack_from("<I", tail, eocd_pos + 16)[0]
            if cd_offset < 24 or cd_offset > size:
                return False
            f.seek(cd_offset - 16)
            return f.read(16) == b"APK Sig Block 42"
    except Exception:
        return False


def _extract_best_icon(zf: zipfile.ZipFile) -> str:
    """Extract highest-resolution launcher PNG icon from APK archive."""
    dpi_rank = {"xxxhdpi": 6, "xxhdpi": 5, "xhdpi": 4, "hdpi": 3, "mdpi": 2, "ldpi": 1}
    candidates = []
    for name in zf.namelist():
        low = name.lower()
        if not low.endswith(".png") or not low.startswith("res/"):
            continue
        if any(k in low for k in ("ic_launcher", "app_icon", "icon")):
            score = 0
            if "ic_launcher." in low:
                score += 20
            elif "ic_launcher_round" in low:
                score += 18
            elif "ic_launcher" in low:
                score += 12
            if "mipmap" in low:
                score += 10
            for dpi, pts in dpi_rank.items():
                if dpi in low:
                    score += pts
                    break
            candidates.append((score, zf.getinfo(name).file_size, name))
    if not candidates:
        return ""
    candidates.sort(reverse=True)
    best = candidates[0][2]
    try:
        out_dir = Path(tempfile.mkdtemp(prefix="sanos-apk-icon-"))
        out_path = out_dir / "icon.png"
        out_path.write_bytes(zf.read(best))
        return str(out_path)
    except Exception:
        return ""


def _enrich_with_aapt(meta: ApkMetadata) -> None:
    tool = shutil.which("aapt2") or shutil.which("aapt")
    if not tool:
        return
    try:
        cmd = [tool, "dump", "badging", meta.path]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        if r.returncode != 0:
            return
        for line in r.stdout.splitlines():
            if line.startswith("application-label:") and not meta.app_name:
                m = re.search(r"'([^']+)'", line)
                if m:
                    meta.app_name = m.group(1)
            elif line.startswith("package:") and not meta.package_name:
                mp = re.search(r"name='([^']+)'", line)
                mv = re.search(r"versionName='([^']+)'", line)
                mc = re.search(r"versionCode='([^']+)'", line)
                if mp:
                    meta.package_name = mp.group(1)
                if mv and not meta.version_name:
                    meta.version_name = mv.group(1)
                if mc and not meta.version_code:
                    meta.version_code = mc.group(1)
    except Exception:
        pass


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_apk(apk_path: str | Path) -> ApkMetadata:
    p = Path(apk_path)
    meta = ApkMetadata(path=str(p))

    if not p.exists():
        meta.error = f"File not found: {p}"
        return meta
    if not p.is_file():
        meta.error = f"Not a regular file: {p}"
        return meta
    if p.suffix.lower() != ".apk":
        meta.warnings.append("File extension is not .apk; validating contents as Android package.")

    meta.size_bytes = p.stat().st_size
    if meta.size_bytes < 64:
        meta.error = "File is too small to be a valid Android APK archive."
        return meta
    if not zipfile.is_zipfile(p):
        meta.error = "Invalid APK: file is corrupted or not a valid ZIP archive."
        return meta

    meta.sha256 = compute_sha256(p)

    try:
        with zipfile.ZipFile(p, "r") as zf:
            names = zf.namelist()
            if "AndroidManifest.xml" not in names:
                meta.error = "Invalid APK: missing AndroidManifest.xml."
                return meta

            meta.has_dex = any(n.startswith("classes") and n.endswith(".dex") for n in names)
            if not meta.has_dex:
                meta.warnings.append("No classes.dex detected (may be a resource/split APK).")

            # Extract native ABIs
            abis = set()
            for n in names:
                parts = n.split("/")
                if len(parts) >= 3 and parts[0] == "lib" and parts[2].endswith(".so"):
                    abis.add(parts[1])
            meta.abis = sorted(abis)

            host_arch = platform.machine().lower()
            if host_arch in ("x86_64", "amd64") and meta.abis:
                if not any(a in ("x86_64", "x86") for a in meta.abis):
                    meta.abi_compatible = False
                    meta.warnings.append(
                        f"Native libraries only target {', '.join(meta.abis)}. "
                        "On x86_64 Waydroid, an ARM translation layer (libndk/libhoudini) is required."
                    )

            # Signature detection (v1 JAR signing + v2/v3 APK Signing Block)
            v1_sig = any(
                n.upper().startswith("META-INF/") and n.upper().endswith((".RSA", ".DSA", ".EC"))
                for n in names
            )
            v2_sig = _detect_apk_v2_signature(p)
            if v1_sig and v2_sig:
                meta.signed = True
                meta.sign_info = "Signed (APK v1 + v2/v3)"
            elif v2_sig:
                meta.signed = True
                meta.sign_info = "Signed (APK Signature Scheme v2/v3)"
            elif v1_sig:
                meta.signed = True
                meta.sign_info = "Signed (JAR v1)"
            else:
                meta.signed = False
                meta.sign_info = "Unsigned / Missing signature"
                meta.warnings.append("APK appears unsigned. Android may reject installation.")

            # Parse binary AndroidManifest.xml
            manifest_raw = zf.read("AndroidManifest.xml")
            parsed = parse_axml_manifest(manifest_raw)
            meta.package_name = parsed["package"]
            meta.version_name = parsed["versionName"]
            meta.version_code = parsed["versionCode"]
            meta.min_sdk = parsed["minSdkVersion"]
            meta.target_sdk = parsed["targetSdkVersion"]
            meta.app_name = parsed["label"]
            meta.permissions = parsed["permissions"]

            # Extract launcher icon
            meta.icon_path = _extract_best_icon(zf)
    except zipfile.BadZipFile:
        meta.error = "Invalid APK: corrupted ZIP central directory."
        return meta
    except Exception as exc:
        meta.error = f"Failed to inspect APK: {exc}"
        return meta

    _enrich_with_aapt(meta)
    if not meta.app_name:
        if meta.package_name:
            meta.app_name = meta.package_name.rsplit(".", 1)[-1].replace("_", " ").replace("-", " ").title()
        else:
            meta.app_name = p.stem
    if not meta.package_name:
        meta.warnings.append("Package name could not be extracted from manifest (aapt2 not installed).")

    meta.valid = True
    return meta


def list_installed_waydroid_apps() -> tuple[bool, list[dict], str]:
    """Return (runtime_ok, [{'name': ..., 'package': ...}], error_or_status)."""
    if not shutil.which("waydroid"):
        return False, [], "Waydroid is not installed."
    try:
        r = subprocess.run(["waydroid", "app", "list"], capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            err = (r.stderr or r.stdout).strip() or "Waydroid session is not running."
            return False, [], err
        apps = []
        cur_name = ""
        for raw in r.stdout.splitlines():
            line = raw.strip()
            if line.startswith("Name:"):
                cur_name = line.split(":", 1)[1].strip()
            elif line.startswith("packageName:"):
                pkg = line.split(":", 1)[1].strip()
                if pkg:
                    apps.append({"name": cur_name or pkg, "package": pkg})
                cur_name = ""
        return True, sorted(apps, key=lambda a: a["name"].lower()), f"{len(apps)} app(s)"
    except Exception as exc:
        return False, [], str(exc)


def register_android_desktop_entry(package_name: str, app_name: str, icon_src: str = "") -> Path:
    """Create FreeDesktop .desktop launcher entry for an installed Android app."""
    safe_pkg = re.sub(r"[^a-zA-Z0-9._-]", "_", package_name)
    apps_dir = Path.home() / ".local" / "share" / "applications"
    icons_dir = Path.home() / ".local" / "share" / "icons" / "sanos-android"
    apps_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    icon_val = "sanos-apk"
    if icon_src and os.path.exists(icon_src):
        dst_icon = icons_dir / f"{safe_pkg}.png"
        try:
            shutil.copy2(icon_src, dst_icon)
            icon_val = str(dst_icon)
        except Exception:
            pass

    desktop_path = apps_dir / f"sanos-android-{safe_pkg}.desktop"
    content = (
        "[Desktop Entry]\n"
        f"Name={app_name}\n"
        f"Comment=Android application ({package_name}) via Waydroid\n"
        f"Exec=sanos-android-launch {safe_pkg}\n"
        f"Icon={icon_val}\n"
        "Terminal=false\n"
        "Type=Application\n"
        "Categories=Android;Application;\n"
        "Keywords=android;apk;waydroid;\n"
        "Actions=Fullscreen;\n\n"
        "[Desktop Action Fullscreen]\n"
        "Name=Launch Fullscreen\n"
        f"Exec=sanos-android-launch {safe_pkg} --fullscreen\n"
    )
    desktop_path.write_text(content, encoding="utf-8")
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(apps_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return desktop_path


def unregister_android_desktop_entry(package_name: str) -> None:
    safe_pkg = re.sub(r"[^a-zA-Z0-9._-]", "_", package_name)
    apps_dir = Path.home() / ".local" / "share" / "applications"
    icons_dir = Path.home() / ".local" / "share" / "icons" / "sanos-android"
    for p in (apps_dir / f"sanos-android-{safe_pkg}.desktop", icons_dir / f"{safe_pkg}.png"):
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(apps_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def check_waydroid_runtime() -> dict:
    """Inspect real Waydroid / binder / Wayland readiness (never simulates ready state)."""
    installed = shutil.which("waydroid") is not None
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "wayland"
    binder = Path("/dev/binder").exists() or Path("/dev/binderfs").exists()
    if not binder:
        try:
            modules = Path("/proc/modules").read_text(encoding="utf-8", errors="ignore")
            binder = "binder_linux" in modules
        except Exception:
            pass
    status_text = "Not installed"
    running = False
    initialized = False
    if installed:
        initialized = Path("/var/lib/waydroid/waydroid.cfg").exists() or Path("/var/lib/waydroid/images/system.img").exists()
        try:
            r = subprocess.run(["waydroid", "status"], capture_output=True, text=True, timeout=5)
            status_text = (r.stdout + r.stderr).strip()
            running = "Session:\tRUNNING" in status_text or "RUNNING" in status_text
        except Exception as exc:
            status_text = str(exc)
    return {
        "installed": installed,
        "initialized": initialized,
        "running": running,
        "wayland": wayland,
        "binder": binder,
        "ready": installed and initialized and wayland,
        "status_text": status_text,
    }
