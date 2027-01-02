#!/usr/bin/env python3
"""SanOS Windows Compatibility Engine — Real Wine, Proton, DXVK, VKD3D & PE/MSI Inspector.

Security & honesty invariants:
- NEVER executes Windows applications or installers as root (euid == 0 guard).
- NEVER auto-executes downloaded EXEs without explicit user confirmation.
- NEVER deletes user save data automatically on uninstall or prefix removal.
- NEVER claims all Windows games or kernel anti-cheat titles work.
- Zero paid APIs, zero emojis, zero simulated compatibility results.
"""

import hashlib
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

PREFIXES_ROOT = Path.home() / ".local" / "share" / "sanos" / "wine-prefixes"
PREFIX_REGISTRY = PREFIXES_ROOT / "registry.json"
WIN_APPS_REGISTRY = Path.home() / ".local" / "share" / "sanos" / "win-apps.json"
DESKTOP_APPS_DIR = Path.home() / ".local" / "share" / "applications"
INSTALL_HISTORY_FILE = Path.home() / ".local" / "state" / "sanos" / "install-history.json"

OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

WIN_VERSIONS = [
    ("win11", "Windows 11"),
    ("win10", "Windows 10"),
    ("win81", "Windows 8.1"),
    ("win7", "Windows 7"),
    ("winxp", "Windows XP"),
]

GRAPHICS_BACKENDS = [
    ("wined3d", "WineD3D (OpenGL — best compatibility on older GPUs)"),
    ("dxvk", "DXVK (DirectX 9/10/11 to Vulkan — best gaming speed)"),
    ("vkd3d-proton", "VKD3D-Proton (DirectX 12 to Vulkan)"),
]

RESOLUTIONS = ["off", "1280x720", "1366x768", "1600x900", "1920x1080", "2560x1440"]

WINETRICKS_COMMON = [
    ("vcrun2022", "Visual C++ 2015-2022 Runtime"),
    ("corefonts", "Standard Fonts (compatibility)"),
    ("dxvk", "DXVK (Vulkan DirectX 9-11)"),
    ("d3dx9", "Legacy DirectX 9 Libraries"),
    ("dotnet48", ".NET Framework 4.8 (large)"),
]

# Known kernel-level anti-cheat / incompatible DRM advisories (honest guidance)
UNSUPPORTED_ANTICHEAT_HINTS = {
    "valorant": "Requires Riot Vanguard kernel-mode driver (unsupported on Wine/Proton).",
    "vanguard": "Kernel-mode anti-cheat (Vanguard) is not supported on Linux/Wine.",
    "fortnite": "Requires Easy Anti-Cheat configured for Windows kernel mode (not supported natively on Linux).",
    "league of legends": "Requires Riot Vanguard kernel anti-cheat (unsupported on Linux/Wine).",
    "rainbow six": "BattlEye Linux compatibility is disabled by publisher.",
    "destiny 2": "BattlEye anti-cheat is not enabled for Proton/Wine by publisher.",
    "call of duty": "Requires RICOCHET kernel anti-cheat (unsupported on Wine/Proton).",
    "pubg": "Kernel anti-cheat blocks Linux/Proton execution.",
    "genshin": "Uses kernel anti-cheat; verify current compatibility before installing.",
    "apex legends": "Anti-cheat policy blocks Linux/Proton clients.",
    "roblox": "Hyperion anti-tamper blocks standard Wine execution.",
}


@dataclass
class WinFileInfo:
    path: str
    valid: bool = False
    kind: str = ""  # "pe32" | "pe32+" | "msi"
    kind_label: str = ""
    arch: str = ""  # "x86" | "x86_64" | "arm64" | "unknown"
    arch_bits: int = 0
    arch_compatible: bool = True
    subsystem: str = ""
    is_dotnet: bool = False
    has_authenticode: bool = False
    likely_installer: bool = False
    size_bytes: int = 0
    sha256: str = ""
    warnings: list[str] = field(default_factory=list)
    error: str = ""


def compute_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def format_bytes(n: int | float) -> str:
    if not n or n <= 0:
        return "Unknown"
    val = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{val:.0f} {unit}" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} GB"


def inspect_windows_file(path: str | Path) -> WinFileInfo:
    """Inspect real PE32 / PE32+ executable or OLE2 MSI installer metadata."""
    p = Path(path)
    info = WinFileInfo(path=str(p))

    if not p.exists() or not p.is_file():
        info.error = f"File not found: {p}"
        return info

    info.size_bytes = p.stat().st_size
    if info.size_bytes < 64:
        info.error = "File is too small to be a valid Windows executable or MSI installer."
        return info

    try:
        with open(p, "rb") as f:
            head = f.read(512)
            # Check OLE2 MSI installer first
            if head[:8] == OLE2_MAGIC:
                info.kind = "msi"
                info.kind_label = "Windows Installer Package (.msi)"
                info.arch = "x86/x86_64"
                info.arch_bits = 64
                info.likely_installer = True
                if p.suffix.lower() != ".msi":
                    info.warnings.append("File has MSI/OLE2 header but extension is not .msi.")
                info.warnings.append("MSI packages execute installer scripts inside the isolated Wine prefix.")
                info.sha256 = compute_sha256(p)
                info.valid = True
                return info

            # Check DOS MZ + PE signature
            if head[:2] != b"MZ":
                info.error = "Not a valid Windows EXE (missing MZ/PE header) or MSI (missing OLE2 header)."
                return info

            pe_off = struct.unpack_from("<I", head, 0x3C)[0]
            if pe_off + 24 > info.size_bytes:
                info.error = "Invalid PE header offset (file corrupted or truncated)."
                return info

            f.seek(pe_off)
            pe_hdr = f.read(24)
            if pe_hdr[:4] != b"PE\x00\x00":
                info.error = "Legacy DOS or non-PE executable (missing PE\\0\\0 signature)."
                return info

            machine, _num_sec, _ts, _sym_ptr, _num_sym, opt_sz, _chars = struct.unpack_from("<HHIIIHH", pe_hdr, 4)
            if machine == 0x014C:
                info.arch = "x86"
                info.arch_bits = 32
                info.kind = "pe32"
            elif machine == 0x8664:
                info.arch = "x86_64"
                info.arch_bits = 64
                info.kind = "pe32+"
            elif machine == 0xAA64:
                info.arch = "arm64"
                info.arch_bits = 64
                info.kind = "pe32+"
                info.arch_compatible = False
                info.warnings.append("ARM64 Windows binaries are not natively compatible with x86_64 Wine.")
            else:
                info.arch = f"0x{machine:04x}"
                info.arch_compatible = False
                info.warnings.append(f"Unrecognized Windows CPU architecture ({info.arch}).")

            opt_raw = f.read(min(opt_sz, 256))
            if len(opt_raw) >= 2:
                opt_magic = struct.unpack_from("<H", opt_raw, 0)[0]
                if opt_magic == 0x010B and len(opt_raw) >= 70:  # PE32
                    subsys = struct.unpack_from("<H", opt_raw, 68)[0]
                    info.subsystem = "Windows GUI" if subsys == 2 else ("Console CLI" if subsys == 3 else f"Subsystem {subsys}")
                    if len(opt_raw) >= 136:
                        cert_rva, cert_sz = struct.unpack_from("<II", opt_raw, 128)
                        info.has_authenticode = cert_rva > 0 and cert_sz > 0
                    if len(opt_raw) >= 216:
                        clr_rva, clr_sz = struct.unpack_from("<II", opt_raw, 208)
                        info.is_dotnet = clr_rva > 0 and clr_sz > 0
                elif opt_magic == 0x020B and len(opt_raw) >= 70:  # PE32+
                    subsys = struct.unpack_from("<H", opt_raw, 68)[0]
                    info.subsystem = "Windows GUI" if subsys == 2 else ("Console CLI" if subsys == 3 else f"Subsystem {subsys}")
                    if len(opt_raw) >= 152:
                        cert_rva, cert_sz = struct.unpack_from("<II", opt_raw, 144)
                        info.has_authenticode = cert_rva > 0 and cert_sz > 0
                    if len(opt_raw) >= 232:
                        clr_rva, clr_sz = struct.unpack_from("<II", opt_raw, 224)
                        info.is_dotnet = clr_rva > 0 and clr_sz > 0

        info.kind_label = f"Windows {'64-bit' if info.arch_bits == 64 else '32-bit'} Executable ({info.kind.upper()})"
        low_name = p.name.lower()
        info.likely_installer = any(k in low_name for k in ("setup", "install", "installer", "update", "redist"))
        if info.is_dotnet:
            info.warnings.append(".NET / CLR executable detected — may require winetricks dotnet48 or Mono.")
        if not info.has_authenticode:
            info.warnings.append("No Authenticode signature table detected. Verify publisher & SHA-256 before running.")
        info.sha256 = compute_sha256(p)
        info.valid = True
        return info
    except Exception as exc:
        info.error = f"Failed to inspect Windows file: {exc}"
        return info


def find_proton_builds() -> list[dict]:
    """Scan standard Steam / compatibilitytools.d locations for real Proton installations."""
    search_roots = [
        Path.home() / ".steam" / "steam" / "steamapps" / "common",
        Path.home() / ".local" / "share" / "Steam" / "steamapps" / "common",
        Path.home() / ".local" / "share" / "Steam" / "compatibilitytools.d",
        Path.home() / ".steam" / "root" / "compatibilitytools.d",
        Path("/usr/share/steam/compatibilitytools.d"),
    ]
    found = []
    seen = set()
    for root in search_roots:
        if not root.exists():
            continue
        for entry in sorted(root.iterdir()):
            if not entry.is_dir():
                continue
            proton_bin = entry / "proton"
            if proton_bin.is_file() and str(proton_bin) not in seen:
                seen.add(str(proton_bin))
                found.append({"name": entry.name, "path": str(proton_bin), "dir": str(entry)})
    return found


def find_wine_binary() -> str:
    """Locate a real executable Wine binary across PATH and standard Debian/WineHQ paths."""
    for name in ("wine", "wine64", "wine-stable", "wine-development"):
        found = shutil.which(name)
        if found and os.access(found, os.X_OK):
            return found
    for candidate in (
        "/usr/bin/wine",
        "/usr/bin/wine64",
        "/usr/bin/wine-stable",
        "/usr/bin/wine-development",
        "/usr/lib/wine/wine64",
        "/usr/lib/wine/wine",
        "/opt/wine-stable/bin/wine",
        "/opt/wine-staging/bin/wine",
        "/opt/wine-devel/bin/wine",
    ):
        p = Path(candidate)
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return ""


def _dpkg_installed(pkg: str) -> bool:
    if not shutil.which("dpkg-query"):
        return False
    try:
        r = subprocess.run(
            ["dpkg-query", "-W", "-f=${Status}", pkg],
            capture_output=True, text=True, timeout=3,
        )
        return r.returncode == 0 and "install ok installed" in r.stdout
    except Exception:
        return False


def detect_win_runtime() -> dict:
    """Inspect real host Wine, Proton, DXVK, VKD3D, Vulkan, Steam, Audio & Controller stack."""
    wine_bin = find_wine_binary()
    wine_ver = ""
    wine_32 = bool(shutil.which("wine32") or Path("/usr/lib/wine/wine").is_file() or _dpkg_installed("wine32:i386") or _dpkg_installed("wine32"))
    wine_64 = bool(shutil.which("wine64") or Path("/usr/lib/wine/wine64").is_file() or _dpkg_installed("wine64"))
    wine_pkgs = [p for p in ("wine", "wine64", "wine32:i386", "wine-stable", "wine-development", "winetricks") if _dpkg_installed(p)]
    if wine_bin:
        try:
            r = subprocess.run([wine_bin, "--version"], capture_output=True, text=True, timeout=5)
            wine_ver = (r.stdout or r.stderr).strip()
            if not wine_64 and "64" in wine_bin:
                wine_64 = True
        except Exception:
            pass
    wine_note = ""
    if not wine_bin and wine_pkgs:
        wine_note = f"Packages present ({', '.join(wine_pkgs)}) but executable missing from PATH."
    elif not wine_bin:
        wine_note = "Install 'wine' (and optionally 'wine32:i386' / 'winetricks') via SanOS App Store."
    elif not wine_32:
        wine_note = "64-bit Wine ready; install 'wine32:i386' if running older 32-bit setup.exe installers."

    dri_nodes = sorted(str(p) for p in Path("/dev/dri").glob("renderD*")) if Path("/dev/dri").exists() else []
    gamepads = sorted(str(p.name) for p in Path("/dev/input").glob("js*")) if Path("/dev/input").exists() else []
    vulkan_ok = False
    vulkan_summary = "Not installed (install vulkan-tools)"
    if shutil.which("vulkaninfo"):
        try:
            r = subprocess.run(["vulkaninfo", "--summary"], capture_output=True, text=True, timeout=6)
            if r.returncode == 0 and "Vulkan Instance" in r.stdout:
                vulkan_ok = True
                m = re.search(r"deviceName\s*=\s*(.+)", r.stdout)
                vulkan_summary = m.group(1).strip() if m else "Vulkan driver detected"
            else:
                vulkan_summary = "Vulkan loader present, no hardware GPU ICD detected."
        except Exception as exc:
            vulkan_summary = str(exc)

    dxvk_present = any(
        Path(p).exists()
        for p in ("/usr/share/dxvk", "/usr/lib/dxvk", "/usr/share/wine/dxvk")
    )
    vkd3d_present = any(
        Path(p).exists()
        for p in ("/usr/share/vkd3d-proton", "/usr/lib/vkd3d-proton", "/usr/lib/x86_64-linux-gnu/libvkd3d-1.so.1")
    )
    protons = find_proton_builds()
    steam_bin = shutil.which("steam")
    audio = "PipeWire / PulseAudio" if (shutil.which("pw-play") or shutil.which("pactl")) else ("ALSA" if shutil.which("aplay") else "Not detected")

    return {
        "wine_installed": bool(wine_bin),
        "wine_bin": wine_bin,
        "wine_version": wine_ver or "Not installed",
        "wine_32bit": wine_32,
        "wine_64bit": wine_64,
        "wine_packages": wine_pkgs,
        "wine_note": wine_note,
        "wineboot": bool(shutil.which("wineboot") or (wine_bin and (Path(wine_bin).parent / "wineboot").exists())),
        "winetricks": shutil.which("winetricks") is not None,
        "msiexec": bool(shutil.which("msiexec") or wine_bin),
        "cabextract": shutil.which("cabextract") is not None,
        "proton_builds": protons,
        "proton_available": len(protons) > 0,
        "steam_installed": steam_bin is not None,
        "lutris_installed": shutil.which("lutris") is not None,
        "gamemode": shutil.which("gamemoded") is not None,
        "mangohud": shutil.which("mangohud") is not None,
        "gamescope": shutil.which("gamescope") is not None,
        "vulkan_ok": vulkan_ok,
        "vulkan_summary": vulkan_summary,
        "dxvk_present": dxvk_present,
        "vkd3d_present": vkd3d_present,
        "gpu_dri_nodes": dri_nodes,
        "has_gpu_accel": len(dri_nodes) > 0,
        "gamepads": gamepads,
        "audio": audio,
    }


def check_game_compatibility(title: str, notes: str = "") -> dict:
    """Honest anti-cheat / DRM compatibility advisory (never claims 100% compatibility)."""
    hay = f"{title} {notes}".lower()
    for key, msg in UNSUPPORTED_ANTICHEAT_HINTS.items():
        if key in hay:
            return {"status": "LIKELY_UNSUPPORTED", "warning": msg}
    if any(k in hay for k in ("kernel anti-cheat", "vanguard", "ricochet")):
        return {
            "status": "LIKELY_UNSUPPORTED",
            "warning": "Kernel-mode anti-cheat drivers are generally unsupported under Wine/Proton.",
        }
    return {
        "status": "COMPAT_VARIES",
        "warning": (
            "Windows game compatibility varies by title, GPU Vulkan support, DRM, and anti-cheat policy. "
            "Check ProtonDB/WineHQ AppDB before purchasing or installing."
        ),
    }


# ---------------------------------------------------------------------------
# Install History (Unified across Linux, Windows & Android)
# ---------------------------------------------------------------------------

def record_install_history(action: str, platform_name: str, name: str, source: str, ok: bool, detail: str = "") -> None:
    try:
        INSTALL_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        rows = load_install_history(limit=200)
        rows.insert(0, {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "platform": platform_name,
            "name": name,
            "source": source,
            "ok": bool(ok),
            "detail": detail[:200],
        })
        tmp = INSTALL_HISTORY_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows[:150], indent=2), encoding="utf-8")
        tmp.replace(INSTALL_HISTORY_FILE)
    except Exception:
        pass


def load_install_history(limit: int = 80) -> list[dict]:
    try:
        if INSTALL_HISTORY_FILE.exists():
            data = json.loads(INSTALL_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data[:limit]
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# Isolated Wine Prefix Manager
# ---------------------------------------------------------------------------

def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "default"


class PrefixManager:
    def __init__(self, root: Path = PREFIXES_ROOT, registry_file: Path | None = None):
        self.root = Path(root)
        self.registry_file = Path(registry_file) if registry_file else (self.root / "registry.json")

    def _load(self) -> list[dict]:
        try:
            if self.registry_file.exists():
                data = json.loads(self.registry_file.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    def _save(self, rows: list[dict]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.registry_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        tmp.replace(self.registry_file)

    def list_prefixes(self) -> list[dict]:
        rows = self._load()
        for r in rows:
            p = Path(r.get("path", ""))
            r["exists"] = p.exists()
            r["initialized"] = (p / "drive_c").exists()
        return rows

    def get(self, slug: str) -> dict | None:
        return next((r for r in self.list_prefixes() if r.get("slug") == slug), None)

    def create(
        self,
        name: str,
        arch: str = "win64",
        win_ver: str = "win10",
        graphics: str = "wined3d",
        audio: str = "pulse",
        resolution: str = "off",
        custom_path: str = "",
        init_with_wine: bool = True,
    ) -> tuple[bool, dict | None, str]:
        if arch not in ("win32", "win64"):
            return False, None, "Architecture must be win32 or win64."
        slug = _slug(name)
        if self.get(slug):
            return False, None, f"Prefix '{name}' already exists."
        prefix_dir = Path(custom_path).expanduser().resolve() if custom_path.strip() else (self.root / slug)
        prefix_dir.mkdir(parents=True, exist_ok=True)
        (prefix_dir / "drive_c").mkdir(parents=True, exist_ok=True)

        entry = {
            "slug": slug,
            "name": name.strip() or slug,
            "path": str(prefix_dir),
            "arch": arch,
            "win_ver": win_ver,
            "graphics": graphics,
            "audio": audio,
            "resolution": resolution,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        rows = self._load()
        rows.append(entry)
        self._save(rows)

        if init_with_wine and shutil.which("wineboot"):
            if os.geteuid() == 0:
                return True, entry, "Prefix registered (refused to initialize Wine as root)."
            env = os.environ.copy()
            env["WINEPREFIX"] = str(prefix_dir)
            env["WINEARCH"] = arch
            try:
                r = subprocess.run(["wineboot", "--init"], env=env, capture_output=True, text=True, timeout=90)
                if r.returncode != 0:
                    return True, entry, f"Prefix created, but wineboot returned {r.returncode}: {r.stderr[:200]}"
            except Exception as exc:
                return True, entry, f"Prefix created; wineboot init pending: {exc}"
        return True, entry, f"Created isolated {arch} prefix '{entry['name']}'."

    def update(self, slug: str, **updates) -> tuple[bool, str]:
        rows = self._load()
        for r in rows:
            if r.get("slug") == slug:
                for k in ("win_ver", "graphics", "audio", "resolution", "name"):
                    if k in updates and updates[k] is not None:
                        r[k] = updates[k]
                self._save(rows)
                return True, f"Updated prefix '{r['name']}'."
        return False, f"Prefix '{slug}' not found."

    def delete(self, slug: str, confirm: bool = False, preserve_user_data: bool = True) -> tuple[bool, str]:
        """Safe prefix deletion: requires explicit confirm=True and backs up user data by default."""
        if not confirm:
            return False, "Refused to delete Wine prefix without explicit confirmation."
        rows = self._load()
        target = next((r for r in rows if r.get("slug") == slug), None)
        if not target:
            return False, f"Prefix '{slug}' not found."
        p = Path(target["path"])
        backup_note = ""
        if p.exists() and preserve_user_data:
            users_dir = p / "drive_c" / "users"
            if users_dir.exists():
                bkp_dir = self.root / "_saved-data" / f"{slug}-{int(time.time())}"
                try:
                    bkp_dir.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(users_dir, bkp_dir / "users", ignore_dangling_symlinks=True)
                    backup_note = f" User data preserved at {bkp_dir}."
                except Exception as exc:
                    return False, f"Aborted deletion because save backup failed: {exc}"
        if p.exists():
            # Only remove directories cleanly inside PREFIXES_ROOT or explicitly confirmed
            shutil.rmtree(p, ignore_errors=True)
        rows = [r for r in rows if r.get("slug") != slug]
        self._save(rows)
        return True, f"Deleted prefix '{target['name']}'.{backup_note}"

    def scan_executables(self, slug: str, max_results: int = 40) -> list[Path]:
        """Detect installed .exe launchers inside a prefix (skips uninstallers & Windows sys dirs)."""
        entry = self.get(slug)
        if not entry:
            return []
        dc = Path(entry["path"]) / "drive_c"
        found: list[Path] = []
        skip_words = ("unins", "vcredist", "dxsetup", "redist", "crashhandler", "updater")
        for sub in ("Program Files", "Program Files (x86)"):
            root = dc / sub
            if not root.exists():
                continue
            for p in sorted(root.rglob("*.exe")):
                low = p.name.lower()
                if any(w in low for w in skip_words):
                    continue
                if "windows media player" in str(p).lower() or "internet explorer" in str(p).lower():
                    continue
                found.append(p)
                if len(found) >= max_results:
                    return found
        return found


# ---------------------------------------------------------------------------
# Unified Windows App & Game Registry + Start Menu Integration
# ---------------------------------------------------------------------------

class WinAppRegistry:
    def __init__(self, registry_file: Path = WIN_APPS_REGISTRY, desktop_dir: Path = DESKTOP_APPS_DIR):
        self.registry_file = Path(registry_file)
        self.desktop_dir = Path(desktop_dir)

    def _load(self) -> list[dict]:
        try:
            if self.registry_file.exists():
                data = json.loads(self.registry_file.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    def _save(self, rows: list[dict]) -> None:
        self.registry_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.registry_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        tmp.replace(self.registry_file)

    def list_apps(self) -> list[dict]:
        return self._load()

    def get(self, app_id: str) -> dict | None:
        return next((r for r in self._load() if r.get("id") == app_id), None)

    def register(
        self,
        name: str,
        exe_path: str,
        prefix_slug: str,
        prefix_path: str,
        runner: str = "wine",
        proton_path: str = "",
        is_game: bool = False,
        win_ver: str = "win10",
        graphics: str = "wined3d",
        resolution: str = "off",
        fullscreen: bool = False,
        gamemode: bool = False,
        mangohud: bool = False,
        gamescope: bool = False,
        audio: str = "pulse",
        sha256: str = "",
        create_shortcut: bool = True,
    ) -> dict:
        app_id = _slug(name)
        compat = check_game_compatibility(name) if is_game else {"status": "APP", "warning": ""}
        entry = {
            "id": app_id,
            "name": name.strip() or app_id,
            "exe_path": str(Path(exe_path).resolve()),
            "prefix_slug": prefix_slug,
            "prefix_path": str(Path(prefix_path).resolve()),
            "runner": runner,  # "wine" | "proton"
            "proton_path": proton_path,
            "is_game": bool(is_game),
            "win_ver": win_ver,
            "graphics": graphics,
            "resolution": resolution,
            "fullscreen": bool(fullscreen),
            "gamemode": bool(gamemode),
            "mangohud": bool(mangohud),
            "gamescope": bool(gamescope),
            "audio": audio,
            "sha256": sha256,
            "compat_status": compat["status"],
            "compat_note": compat["warning"],
            "installed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "desktop_file": "",
        }
        if create_shortcut:
            df = self.write_desktop_entry(entry)
            entry["desktop_file"] = str(df)

        rows = [r for r in self._load() if r.get("id") != app_id]
        rows.append(entry)
        self._save(rows)
        record_install_history(
            "install",
            "windows",
            entry["name"],
            f"Windows ({runner.title()})",
            True,
            f"Prefix: {prefix_slug}, graphics: {graphics}",
        )
        return entry

    def write_desktop_entry(self, entry: dict) -> Path:
        self.desktop_dir.mkdir(parents=True, exist_ok=True)
        app_id = entry["id"]
        icon = "sanos-proton" if entry.get("runner") == "proton" else ("sanos-gaming" if entry.get("is_game") else "sanos-wine")
        cats = "Game;Windows;" if entry.get("is_game") else "Windows;Utility;"
        desktop_path = self.desktop_dir / f"sanos-win-{app_id}.desktop"
        content = (
            "[Desktop Entry]\n"
            f"Name={entry['name']}\n"
            f"Comment=Windows {'game' if entry.get('is_game') else 'application'} via {entry.get('runner', 'wine').title()} ({entry.get('prefix_slug', 'default')})\n"
            f"Exec=sanos-win-launch {app_id}\n"
            f"Icon={icon}\n"
            "Terminal=false\n"
            "Type=Application\n"
            f"Categories={cats}\n"
            f"Keywords=windows;exe;wine;{entry.get('runner', 'wine')};\n"
            "Actions=Fullscreen;Configure;\n\n"
            "[Desktop Action Fullscreen]\n"
            "Name=Launch Fullscreen\n"
            f"Exec=sanos-win-launch {app_id} --fullscreen\n\n"
            "[Desktop Action Configure]\n"
            "Name=Configure Wine Environment\n"
            "Exec=sanos-settings windows\n"
        )
        desktop_path.write_text(content, encoding="utf-8")
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(self.desktop_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return desktop_path

    def remove(self, app_id: str, preserve_user_data: bool = True) -> tuple[bool, str]:
        """Unregister Windows app & Start menu entry without deleting user save data."""
        rows = self._load()
        target = next((r for r in rows if r.get("id") == app_id), None)
        if not target:
            return False, f"Windows app '{app_id}' not found."
        df = Path(target.get("desktop_file", "")) if target.get("desktop_file") else (self.desktop_dir / f"sanos-win-{app_id}.desktop")
        if df.exists():
            df.unlink(missing_ok=True)
        rows = [r for r in rows if r.get("id") != app_id]
        self._save(rows)
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(self.desktop_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        record_install_history(
            "remove",
            "windows",
            target.get("name", app_id),
            f"Windows ({target.get('runner', 'wine').title()})",
            True,
            "User saves preserved." if preserve_user_data else "Removed entry.",
        )
        note = " User save data inside the Wine prefix was preserved." if preserve_user_data else ""
        return True, f"Removed launcher for '{target.get('name', app_id)}'.{note}"


# ---------------------------------------------------------------------------
# Safe Non-Root Launch Command Builder
# ---------------------------------------------------------------------------

def build_launch_cmd(
    exe_path: str | Path,
    prefix_path: str | Path,
    runner: str = "wine",
    proton_path: str = "",
    graphics: str = "wined3d",
    resolution: str = "off",
    fullscreen: bool = False,
    gamemode: bool = False,
    mangohud: bool = False,
    gamescope: bool = False,
    is_msi: bool = False,
    allow_root_for_test: bool = False,
) -> tuple[list[str], dict]:
    """Build exact (argv, env) for Wine / MSI / Proton execution. Refuses root."""
    if os.geteuid() == 0 and not allow_root_for_test:
        raise PermissionError("Security block: SanOS refuses to execute Windows EXE/MSI files as root.")

    exe = str(Path(exe_path).resolve())
    prefix = str(Path(prefix_path).resolve())
    env = os.environ.copy()
    env["WINEPREFIX"] = prefix

    if graphics in ("dxvk", "vkd3d-proton"):
        overrides = "d3d9,d3d10core,d3d11,dxgi=n,b"
        if graphics == "vkd3d-proton":
            overrides += ";d3d12,d3d12core=n,b"
        env["WINEDLLOVERRIDES"] = overrides
        env.setdefault("DXVK_LOG_LEVEL", "warn")

    wine_exec = find_wine_binary() or "wine"
    if runner == "proton" and proton_path:
        env["STEAM_COMPAT_DATA_PATH"] = prefix
        steam_root = Path.home() / ".local" / "share" / "Steam"
        env.setdefault("STEAM_COMPAT_CLIENT_INSTALL_PATH", str(steam_root))
        core = [proton_path, "run", exe]
    elif is_msi or exe.lower().endswith(".msi"):
        core = [wine_exec, "msiexec", "/i", exe]
    else:
        if resolution and resolution != "off" and not fullscreen:
            core = [wine_exec, "explorer", f"/desktop=SanOSApp,{resolution}", exe]
        else:
            core = [wine_exec, exe]

    # Optional open-source performance/overlay wrappers
    wrapped = list(core)
    if gamescope and shutil.which("gamescope"):
        gs_flags = ["gamescope"]
        if fullscreen:
            gs_flags.append("-f")
        if resolution and resolution != "off" and "x" in resolution:
            w, h = resolution.split("x", 1)
            gs_flags.extend(["-W", w, "-H", h])
        wrapped = gs_flags + ["--"] + wrapped
    if mangohud and shutil.which("mangohud"):
        wrapped = ["mangohud"] + wrapped
    if gamemode and shutil.which("gamemoderun"):
        wrapped = ["gamemoderun"] + wrapped
    return wrapped, env
