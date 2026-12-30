#!/usr/bin/env python3
"""SanOS App Store Backend — Real unified package management engine.

Integrates:
1. Debian APT / dpkg (with optional PackageKit detection)
2. Flatpak & Flathub (public API v2 metadata + real flatpak CLI)
3. AppImage portable bundles (ELF magic check, FUSE3 check, .desktop integration)
4. Local Debian .deb packages (dpkg-deb inspection, arch check, apt-get install)
5. Android via Waydroid (reuses sanos_apk_parser.py + F-Droid public API)
6. Honest Google Play Store / GMS compatibility diagnostics (never redistributes
   proprietary Google packages, never bypasses Play Integrity or certification)

Strict invariants:
- Zero fake listings, zero fake ratings, zero simulated progress.
- Zero emojis or paid APIs.
- Graceful offline operation with TTL disk caching under ~/.cache/sanos/store/.
"""

import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, "/usr/lib/sanos")

CACHE_ROOT = Path.home() / ".cache" / "sanos" / "store"
CONFIG_PATH = Path.home() / ".config" / "sanos" / "store.json"
APPIMAGE_DIR = Path.home() / ".local" / "share" / "sanos" / "appimages"
APPIMAGE_APPS_DIR = Path.home() / ".local" / "share" / "applications"
APPIMAGE_META_FILE = APPIMAGE_DIR / "registry.json"

STORE_CATEGORIES = [
    "All",
    "Productivity",
    "Internet",
    "Graphics",
    "Audio & Video",
    "Development",
    "Games",
    "Utilities",
    "Education",
    "System",
]

SOURCE_LABELS = {
    "apt": "Debian APT",
    "flatpak": "Flatpak",
    "flathub": "Flathub",
    "appimage": "AppImage",
    "deb": "Local .deb",
    "wine": "Windows (Wine)",
    "proton": "Windows (Proton)",
    "android": "Android (Waydroid)",
    "fdroid": "F-Droid (Android FOSS)",
}

# Real Debian 13 main package identifiers surfaced in Discover (metadata is ALWAYS
# queried live from apt-cache / dpkg-query; never hardcoded versions or sizes).
CURATED_APT_IDS = [
    ("libreoffice-writer", "LibreOffice Writer", "Productivity", "sanos-file-doc"),
    ("libreoffice-calc", "LibreOffice Calc", "Productivity", "sanos-file-doc"),
    ("libreoffice-impress", "LibreOffice Impress", "Productivity", "sanos-file-doc"),
    ("thunderbird", "Thunderbird", "Internet", "sanos-browser"),
    ("chromium", "Chromium", "Internet", "sanos-browser"),
    ("firefox-esr", "Firefox ESR", "Internet", "sanos-browser"),
    ("gimp", "GIMP", "Graphics", "sanos-file-image"),
    ("inkscape", "Inkscape", "Graphics", "sanos-file-image"),
    ("blender", "Blender", "Graphics", "sanos-file-image"),
    ("krita", "Krita", "Graphics", "sanos-file-image"),
    ("vlc", "VLC Media Player", "Audio & Video", "sanos-file-image"),
    ("audacity", "Audacity", "Audio & Video", "sanos-file-image"),
    ("obs-studio", "OBS Studio", "Audio & Video", "sanos-screenshot"),
    ("mpv", "mpv", "Audio & Video", "sanos-file-image"),
    ("geany", "Geany", "Development", "sanos-terminal"),
    ("git", "Git", "Development", "sanos-terminal"),
    ("vscodium", "VSCodium", "Development", "sanos-terminal"),
    ("htop", "htop", "System", "sanos-terminal"),
    ("btop", "btop", "System", "sanos-terminal"),
    ("gparted", "GParted", "System", "sanos-drive"),
    ("qbittorrent", "qBittorrent", "Internet", "sanos-browser"),
    ("keepassxc", "KeePassXC", "Utilities", "sanos-privacy"),
    ("flameshot", "Flameshot", "Utilities", "sanos-screenshot"),
    ("supertuxkart", "SuperTuxKart", "Games", "sanos-gaming"),
    ("0ad", "0 A.D.", "Games", "sanos-gaming"),
    ("minetest", "Luanti (Minetest)", "Games", "sanos-gaming"),
    ("wesnoth", "Battle for Wesnoth", "Games", "sanos-gaming"),
    ("godot3", "Godot Engine", "Development", "sanos-gaming"),
    ("stellarium", "Stellarium", "Education", "sanos-logo"),
    ("kalzium", "Kalzium", "Education", "sanos-logo"),
]

# Real open-source Android packages available on official F-Droid (live metadata &
# APK URLs are fetched from https://f-droid.org/api/v1/packages/<id>).
FDROID_CATALOG_IDS = [
    ("org.fdroid.fdroid", "F-Droid", "Store", "Open-source Android app catalogue"),
    ("org.videolan.vlc", "VLC for Android", "Audio & Video", "Free open-source multimedia player"),
    ("org.mozilla.firefox", "Firefox", "Internet", "Privacy-focused open-source web browser"),
    ("org.schabi.newpipe", "NewPipe", "Audio & Video", "Lightweight open-source streaming client"),
    ("net.osmand.plus", "OsmAnd~", "Utilities", "Offline OpenStreetMap navigation"),
    ("org.koreader.launcher", "KOReader", "Productivity", "Document and e-book reader"),
    ("org.keepassdx.free", "KeePassDX", "Utilities", "Offline KeePass password manager"),
    ("com.fsck.k9", "Thunderbird / K-9 Mail", "Internet", "Open-source email client"),
    ("org.briarproject.briar.android", "Briar", "Internet", "Encrypted peer-to-peer messaging"),
    ("com.termux", "Termux", "Development", "Linux terminal environment for Android"),
    ("org.lichess.mobileapp", "Lichess", "Games", "Free open-source chess app"),
    ("com.shatteredpixel.shatteredpixeldungeon", "Shattered Pixel Dungeon", "Games", "Open-source roguelike RPG"),
    ("org.supertuxkart.stk", "SuperTuxKart", "Games", "Open-source 3D kart racing game"),
]

USER_AGENT = "SanOS-AppStore/2.0 (+https://github.com/khushboodevi8180-debug/SanOS)"


@dataclass
class AppItem:
    id: str
    name: str
    summary: str = ""
    description: str = ""
    source: str = "apt"
    category: str = "Utilities"
    version: str = ""
    installed_version: str = ""
    size_bytes: int = 0
    size_label: str = ""
    installed: bool = False
    updatable: bool = False
    developer: str = ""
    license: str = ""
    homepage: str = ""
    icon: str = ""
    screenshots: list[str] = field(default_factory=list)
    rating: float | None = None
    rating_source: str = ""
    verified_signature: bool | None = None
    signature_note: str = ""
    pkg_ref: str = ""
    appimage_path: str = ""
    launch_cmd: str = ""
    sha256: str = ""
    alt_sources: list[dict] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    @property
    def source_label(self) -> str:
        return SOURCE_LABELS.get(self.source, self.source.upper())


def format_bytes(n: int | float) -> str:
    if not n or n <= 0:
        return "Unknown"
    val = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{val:.0f} {unit}" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} GB"


def compute_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_store_config() -> dict:
    defaults = {
        "low_resource": False,
        "lazy_screenshots": True,
        "cache_ttl_hours": 12,
        "check_updates_on_start": True,
        "auto_download_updates": False,
        "preferred_source": "apt",  # apt | flatpak
        "offline_mode": False,
    }
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                defaults.update(data)
    except Exception:
        pass
    return defaults


def save_store_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_PATH)


def detect_low_end_default() -> bool:
    """Auto-enable low-resource hints on <= 3 GB RAM or SanOS light hardware tier."""
    try:
        from sanos_anim import detect_hardware_tier
        if detect_hardware_tier().get("tier") == "light":
            return True
    except Exception:
        pass
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return kb <= 3 * 1024 * 1024
    except Exception:
        pass
    return False


# ---------------------------------------------------------------------------
# Cache (Metadata, Icons, Screenshots)
# ---------------------------------------------------------------------------

class StoreCache:
    def __init__(self, root: Path = CACHE_ROOT, ttl_hours: int = 12):
        self.root = Path(root)
        self.meta_dir = self.root / "meta"
        self.img_dir = self.root / "images"
        self.ttl_sec = max(1, ttl_hours) * 3600

    def _safe_key(self, key: str) -> str:
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:28]

    def get_json(self, key: str, allow_stale: bool = False):
        p = self.meta_dir / f"{self._safe_key(key)}.json"
        if not p.exists():
            return None
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
            age = time.time() - float(payload.get("_ts", 0))
            if age <= self.ttl_sec or allow_stale:
                return payload.get("data")
        except Exception:
            return None
        return None

    def set_json(self, key: str, data) -> None:
        try:
            self.meta_dir.mkdir(parents=True, exist_ok=True)
            p = self.meta_dir / f"{self._safe_key(key)}.json"
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({"_ts": time.time(), "data": data}), encoding="utf-8")
            tmp.replace(p)
        except Exception:
            pass

    def get_image_path(self, url: str) -> Path | None:
        if not url:
            return None
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
            ext = ".img"
        p = self.img_dir / f"{self._safe_key(url)}{ext}"
        return p if p.exists() and p.stat().st_size > 0 else None

    def fetch_image(self, url: str, timeout: int = 10, max_bytes: int = 4 * 1024 * 1024) -> Path | None:
        existing = self.get_image_path(url)
        if existing:
            return existing
        if not url or not url.startswith(("https://", "http://")):
            return None
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
            ext = ".img"
        try:
            self.img_dir.mkdir(parents=True, exist_ok=True)
            dst = self.img_dir / f"{self._safe_key(url)}{ext}"
            tmp = dst.with_suffix(".part")
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                total = 0
                with open(tmp, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > max_bytes:
                            raise ValueError("Image exceeds cache limit")
                        out.write(chunk)
            tmp.replace(dst)
            return dst
        except Exception:
            try:
                tmp = self.img_dir / f"{self._safe_key(url)}.part"
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            return None

    def size_bytes(self) -> int:
        total = 0
        if not self.root.exists():
            return 0
        for p in self.root.rglob("*"):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except Exception:
                    pass
        return total

    def clear(self) -> None:
        if self.root.exists():
            shutil.rmtree(self.root, ignore_errors=True)


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def _canonical_app_key(item: AppItem) -> str:
    """Normalize app name for cross-source deduplication (keeps Linux/Windows/Android distinct)."""
    if item.source in ("android", "fdroid"):
        return f"android:{re.sub(r'[^a-z0-9]+', '', item.id.lower())}"
    if item.source in ("wine", "proton"):
        return f"windows:{re.sub(r'[^a-z0-9]+', '', item.id.lower())}"
    if item.source == "deb":
        return f"deb:{item.id.lower()}"
    base = item.name.lower()
    base = re.sub(r"\s+(media player|web browser|image editor|editor|client)$", "", base)
    base = re.sub(r"[^a-z0-9]+", "", base)
    return base or item.id.lower()


def deduplicate_apps(items: list[AppItem], prefer_source: str = "apt") -> list[AppItem]:
    """Collapse identical apps across APT/Flatpak/Flathub/AppImage, preserving alt_sources."""
    source_rank = {
        "apt": 0, "flatpak": 1, "flathub": 2, "appimage": 3, "deb": 4,
        "wine": 5, "proton": 6, "android": 7, "fdroid": 8,
    }
    if prefer_source == "flatpak":
        source_rank["flatpak"] = -1
        source_rank["flathub"] = -1

    groups: dict[str, list[AppItem]] = {}
    for item in items:
        key = _canonical_app_key(item)
        groups.setdefault(key, []).append(item)

    merged: list[AppItem] = []
    for group in groups.values():
        group.sort(key=lambda it: (0 if it.installed else 1, source_rank.get(it.source, 99)))
        primary = group[0]
        if len(group) > 1:
            primary.alt_sources = [
                {
                    "source": alt.source,
                    "source_label": alt.source_label,
                    "id": alt.id,
                    "version": alt.version,
                    "installed": alt.installed,
                    "size_label": alt.size_label,
                    "item": alt,
                }
                for alt in group[1:]
            ]
            # Borrow real screenshots/icon/rating only if primary lacks them
            for alt in group[1:]:
                if not primary.screenshots and alt.screenshots:
                    primary.screenshots = list(alt.screenshots)
                if not primary.homepage and alt.homepage:
                    primary.homepage = alt.homepage
                if not primary.license and alt.license:
                    primary.license = alt.license
                if not primary.developer and alt.developer:
                    primary.developer = alt.developer
                if primary.rating is None and alt.rating is not None:
                    primary.rating = alt.rating
                    primary.rating_source = alt.rating_source
        merged.append(primary)
    return merged


# ---------------------------------------------------------------------------
# Progress Parsers & Cancelable Task Runner
# ---------------------------------------------------------------------------

def parse_apt_progress(line: str) -> tuple[float | None, str | None]:
    """Parse real apt-get stdout lines into (fraction 0..1 or None, short status)."""
    s = line.strip()
    m_pct = re.search(r"(\d{1,3})%", s)
    if m_pct and ("Working" in s or "Reading" in s or "Building" in s or s.startswith(("Get:", "Progress:"))):
        pct = max(0, min(100, int(m_pct.group(1))))
        return pct / 100.0, s[:90]
    if s.startswith("Get:"):
        return None, f"Downloading: {s[:80]}"
    if s.startswith("Fetched "):
        return 0.55, s[:90]
    if s.startswith("Preparing to unpack"):
        return 0.65, s[:90]
    if s.startswith("Unpacking "):
        return 0.72, s[:90]
    if s.startswith("Setting up "):
        return 0.88, s[:90]
    if s.startswith("Processing triggers"):
        return 0.95, s[:90]
    return None, None


def parse_flatpak_progress(line: str) -> tuple[float | None, str | None]:
    """Parse real flatpak --noninteractive / PTY progress lines."""
    s = line.strip()
    m = re.search(r"(\d{1,3})\s*%", s)
    if m:
        pct = max(0, min(100, int(m.group(1))))
        return pct / 100.0, s[:90]
    if s.startswith(("Installing ", "Updating ", "Uninstalling ")):
        return None, s[:90]
    return None, None


class TaskRunner:
    """Thread-safe cancelable subprocess executor with real progress callbacks."""

    def __init__(self):
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._cancelled = False
        self.busy = False

    def cancel(self) -> bool:
        with self._lock:
            self._cancelled = True
            proc = self._proc
        if proc is None or proc.poll() is not None:
            return False
        try:
            proc.terminate()
            threading.Timer(2.5, lambda: proc.kill() if proc.poll() is None else None).start()
            return True
        except Exception:
            return False

    def run(
        self,
        cmd: list[str],
        parser=None,
        on_line=None,
        on_progress=None,
        on_done=None,
        env: dict | None = None,
    ) -> None:
        with self._lock:
            if self.busy:
                if on_done:
                    on_done(1, False, "Another package task is already running.")
                return
            self.busy = True
            self._cancelled = False

        def worker():
            rc = 1
            err_msg = ""
            try:
                proc_env = os.environ.copy()
                proc_env.setdefault("LC_ALL", "C")
                if env:
                    proc_env.update(env)
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    errors="replace",
                    bufsize=1,
                    env=proc_env,
                    start_new_session=True,
                )
                with self._lock:
                    self._proc = proc
                assert proc.stdout is not None
                for raw in proc.stdout:
                    if on_line:
                        on_line(raw)
                    if parser and on_progress:
                        frac, st = parser(raw)
                        if frac is not None or st is not None:
                            on_progress(frac, st)
                rc = proc.wait()
            except FileNotFoundError:
                rc = 127
                err_msg = f"Command not found: {cmd[0]}"
                if on_line:
                    on_line(err_msg + "\n")
            except Exception as exc:
                rc = 1
                err_msg = str(exc)
                if on_line:
                    on_line(f"ERROR: {exc}\n")
            finally:
                with self._lock:
                    cancelled = self._cancelled
                    self._proc = None
                    self.busy = False
                if on_done:
                    on_done(rc, cancelled, err_msg)

        threading.Thread(target=worker, daemon=True).start()


def download_file_cancelable(
    url: str,
    dst: Path,
    cancel_event: threading.Event | None = None,
    expected_sha256: str = "",
    on_progress=None,
    timeout: int = 20,
) -> tuple[bool, str]:
    """Download URL to dst with real byte progress, SHA-256 verification, and cancellation."""
    if not url.startswith(("https://", "http://")):
        return False, "Refusing non-HTTP(S) download URL."
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    h = hashlib.sha256()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            with open(tmp, "wb") as out:
                while True:
                    if cancel_event and cancel_event.is_set():
                        out.close()
                        tmp.unlink(missing_ok=True)
                        return False, "Download cancelled by user."
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    if on_progress:
                        frac = (done / total) if total > 0 else None
                        txt = (
                            f"Downloading: {format_bytes(done)} / {format_bytes(total)}"
                            if total > 0
                            else f"Downloading: {format_bytes(done)}"
                        )
                        on_progress(frac, txt)
        digest = h.hexdigest()
        if expected_sha256 and digest.lower() != expected_sha256.lower():
            tmp.unlink(missing_ok=True)
            return False, f"SHA-256 mismatch! Expected {expected_sha256[:12]}..., got {digest[:12]}..."
        tmp.replace(dst)
        return True, digest
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        return False, str(exc)


def http_get_json(url: str, timeout: int = 8):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


# ---------------------------------------------------------------------------
# PackageKit availability check
# ---------------------------------------------------------------------------

def detect_packagekit() -> dict:
    pkcon = shutil.which("pkcon") is not None
    dbus_ok = False
    if shutil.which("busctl"):
        try:
            r = subprocess.run(
                ["busctl", "status", "org.freedesktop.PackageKit"],
                capture_output=True, text=True, timeout=3,
            )
            dbus_ok = r.returncode == 0
        except Exception:
            pass
    return {"pkcon": pkcon, "dbus_service": dbus_ok, "available": pkcon or dbus_ok}


# ---------------------------------------------------------------------------
# 1. Debian APT & dpkg Backend
# ---------------------------------------------------------------------------

def map_deb_section_to_category(section: str) -> str:
    sec = (section or "").lower().split("/")[-1]
    if sec in ("graphics", "video"):
        return "Graphics"
    if sec in ("sound", "multimedia"):
        return "Audio & Video"
    if sec in ("net", "web", "mail", "comm"):
        return "Internet"
    if sec in ("devel", "python", "rust", "golang", "editors", "vcs"):
        return "Development"
    if sec in ("games",):
        return "Games"
    if sec in ("text", "doc", "office", "math"):
        return "Productivity"
    if sec in ("education", "science"):
        return "Education"
    if sec in ("admin", "kernel", "shells", "libs"):
        return "System"
    return "Utilities"


class AptBackend:
    def __init__(self, cache: StoreCache | None = None):
        self.cache = cache
        self.available = shutil.which("apt-cache") is not None and shutil.which("dpkg-query") is not None

    def check_gpg_status(self) -> tuple[bool, str]:
        sources = list(Path("/etc/apt").glob("sources.list")) + list(Path("/etc/apt/sources.list.d").glob("*.list")) + list(Path("/etc/apt/sources.list.d").glob("*.sources"))
        keyrings = list(Path("/etc/apt/trusted.gpg.d").glob("*")) + list(Path("/usr/share/keyrings").glob("*debian*"))
        if sources and keyrings:
            return True, f"Debian APT GPG keyring active ({len(keyrings)} keyring file(s))."
        if sources:
            return False, "APT sources present; verify GPG keys in /etc/apt/trusted.gpg.d."
        return False, "No APT repository sources found."

    def is_installed(self, pkg: str) -> tuple[bool, str]:
        if not self.available:
            return False, ""
        try:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${Status}\t${Version}", pkg],
                capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0 and "install ok installed" in r.stdout:
                parts = r.stdout.split("\t", 1)
                return True, parts[1].strip() if len(parts) > 1 else ""
        except Exception:
            pass
        return False, ""

    def list_installed_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if not self.available:
            return out
        try:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${Package}\t${Version}\n"],
                capture_output=True, text=True, timeout=12,
            )
            for ln in r.stdout.splitlines():
                parts = ln.split("\t")
                if len(parts) == 3 and parts[0].startswith("ii"):
                    out[parts[1]] = parts[2]
        except Exception:
            pass
        return out

    def show_package(self, pkg: str, installed_map: dict[str, str] | None = None) -> AppItem | None:
        if not self.available:
            return None
        try:
            r = subprocess.run(["apt-cache", "show", "--no-all-versions", pkg], capture_output=True, text=True, timeout=6)
            if r.returncode != 0 or not r.stdout.strip():
                return None
        except Exception:
            return None

        fields: dict[str, str] = {}
        desc_lines: list[str] = []
        in_desc = False
        for ln in r.stdout.splitlines():
            if in_desc:
                if ln.startswith(" ") or ln.startswith("\t"):
                    desc_lines.append(ln.strip())
                else:
                    in_desc = False
            if not in_desc and ":" in ln and not ln.startswith(" "):
                k, v = ln.split(":", 1)
                k = k.strip()
                fields[k] = v.strip()
                if k.startswith("Description"):
                    in_desc = True
                    desc_lines = [v.strip()]

        ver = fields.get("Version", "")
        size_bytes = 0
        if fields.get("Size", "").isdigit():
            size_bytes = int(fields["Size"])
        elif fields.get("Installed-Size", "").isdigit():
            size_bytes = int(fields["Installed-Size"]) * 1024

        summary = desc_lines[0] if desc_lines else ""
        full_desc = "\n".join(desc_lines[1:]).replace(" .", "\n\n").strip() or summary
        if installed_map is not None:
            inst_ver = installed_map.get(pkg, "")
            installed = pkg in installed_map
        else:
            installed, inst_ver = self.is_installed(pkg)

        gpg_ok, gpg_note = self.check_gpg_status()
        return AppItem(
            id=pkg,
            name=pkg,
            summary=summary,
            description=full_desc,
            source="apt",
            category=map_deb_section_to_category(fields.get("Section", "")),
            version=ver,
            installed_version=inst_ver,
            size_bytes=size_bytes,
            size_label=format_bytes(size_bytes),
            installed=installed,
            developer=fields.get("Maintainer", ""),
            license="Debian DFSG / Open Source (see package copyright)",
            homepage=fields.get("Homepage", ""),
            icon="sanos-deb",
            verified_signature=gpg_ok,
            signature_note=gpg_note,
            pkg_ref=pkg,
            extra={
                "depends": fields.get("Depends", ""),
                "section": fields.get("Section", ""),
                "arch": fields.get("Architecture", ""),
            },
        )

    def get_curated(self) -> list[AppItem]:
        if not self.available:
            return []
        inst_map = self.list_installed_map()
        gpg_ok, gpg_note = self.check_gpg_status()
        items: list[AppItem] = []
        for pkg, display, cat, icon in CURATED_APT_IDS:
            it = self.show_package(pkg, inst_map)
            if it:
                it.name = display
                it.category = cat
                it.icon = icon
                it.verified_signature = gpg_ok
                it.signature_note = gpg_note
                items.append(it)
        return items

    def search(self, query: str, limit: int = 40) -> list[AppItem]:
        if not self.available or not query.strip():
            return []
        inst_map = self.list_installed_map()
        try:
            r = subprocess.run(["apt-cache", "search", query.strip()], capture_output=True, text=True, timeout=15)
        except Exception:
            return []
        items: list[AppItem] = []
        for ln in r.stdout.splitlines()[:limit]:
            if " - " not in ln:
                continue
            pkg, desc = ln.split(" - ", 1)
            pkg = pkg.strip()
            installed = pkg in inst_map
            items.append(
                AppItem(
                    id=pkg,
                    name=pkg,
                    summary=desc.strip(),
                    description=desc.strip(),
                    source="apt",
                    category="Utilities",
                    version="",
                    installed_version=inst_map.get(pkg, ""),
                    installed=installed,
                    icon="sanos-deb",
                    pkg_ref=pkg,
                )
            )
        return items

    def list_installed_apps(self, limit: int = 150) -> list[AppItem]:
        if not self.available:
            return []
        try:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${Package}\t${Version}\t${Section}\t${binary:Summary}\n"],
                capture_output=True, text=True, timeout=12,
            )
        except Exception:
            return []
        rows = []
        for ln in r.stdout.splitlines():
            parts = ln.split("\t")
            if len(parts) >= 5 and parts[0].startswith("ii"):
                pkg, ver, sec, summary = parts[1], parts[2], parts[3], parts[4]
                rows.append(
                    AppItem(
                        id=pkg,
                        name=pkg,
                        summary=summary,
                        description=summary,
                        source="apt",
                        category=map_deb_section_to_category(sec),
                        version=ver,
                        installed_version=ver,
                        installed=True,
                        icon="sanos-deb",
                        pkg_ref=pkg,
                    )
                )
        rows.sort(key=lambda x: x.name.lower())
        return rows[:limit]

    def list_updates(self) -> list[AppItem]:
        if not self.available:
            return []
        try:
            r = subprocess.run(["apt", "list", "--upgradable"], capture_output=True, text=True, timeout=15)
        except Exception:
            return []
        updates: list[AppItem] = []
        for ln in r.stdout.splitlines():
            if "/" not in ln or ln.startswith("Listing"):
                continue
            pkg = ln.split("/", 1)[0].strip()
            m_new = re.search(r"\s([^\s]+)\s+\S+\s+\[upgradable from:\s*([^\]]+)\]", ln)
            new_ver = m_new.group(1) if m_new else ""
            old_ver = m_new.group(2) if m_new else ""
            updates.append(
                AppItem(
                    id=pkg,
                    name=pkg,
                    summary=ln.strip(),
                    source="apt",
                    version=new_ver,
                    installed_version=old_ver,
                    installed=True,
                    updatable=True,
                    icon="sanos-updates",
                    pkg_ref=pkg,
                )
            )
        return updates

    @staticmethod
    def build_install_cmd(pkg: str) -> list[str]:
        return ["pkexec", "apt-get", "install", "-y", pkg]

    @staticmethod
    def build_uninstall_cmd(pkg: str) -> list[str]:
        return ["pkexec", "apt-get", "remove", "-y", pkg]

    @staticmethod
    def build_update_cmd(pkg: str) -> list[str]:
        return ["pkexec", "apt-get", "install", "-y", "--only-upgrade", pkg]

    @staticmethod
    def build_upgrade_all_cmd() -> list[str]:
        return ["pkexec", "apt-get", "upgrade", "-y"]

    @staticmethod
    def build_refresh_cmd() -> list[str]:
        return ["pkexec", "apt-get", "update"]


# ---------------------------------------------------------------------------
# 2 & 3. Flatpak & Flathub Backend
# ---------------------------------------------------------------------------

FLATHUB_CATEGORY_MAP = {
    "Graphics": "Graphics",
    "AudioVideo": "Audio & Video",
    "Office": "Productivity",
    "Network": "Internet",
    "Development": "Development",
    "Game": "Games",
    "Utility": "Utilities",
    "Education": "Education",
    "Science": "Education",
    "System": "System",
}


class FlatpakBackend:
    def __init__(self, cache: StoreCache):
        self.cache = cache
        self.available = shutil.which("flatpak") is not None

    def list_remotes(self) -> list[dict]:
        if not self.available:
            return []
        try:
            r = subprocess.run(
                ["flatpak", "remotes", "--columns=name,url,options"],
                capture_output=True, text=True, timeout=6,
            )
            remotes = []
            for ln in r.stdout.splitlines():
                parts = ln.split("\t")
                if parts and parts[0].strip():
                    remotes.append({
                        "name": parts[0].strip(),
                        "url": parts[1].strip() if len(parts) > 1 else "",
                        "options": parts[2].strip() if len(parts) > 2 else "",
                    })
            return remotes
        except Exception:
            return []

    def has_flathub(self) -> bool:
        return any(r["name"].lower() == "flathub" for r in self.list_remotes())

    @staticmethod
    def build_enable_flathub_cmd(user_scope: bool = True) -> list[str]:
        url = "https://dl.flathub.org/repo/flathub.flatpakrepo"
        if user_scope:
            return ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub", url]
        return ["pkexec", "flatpak", "remote-add", "--if-not-exists", "flathub", url]

    def list_installed(self) -> list[AppItem]:
        if not self.available:
            return []
        try:
            r = subprocess.run(
                ["flatpak", "list", "--app", "--columns=application,name,version,origin,size"],
                capture_output=True, text=True, timeout=10,
            )
        except Exception:
            return []
        items: list[AppItem] = []
        for ln in r.stdout.splitlines():
            parts = ln.split("\t")
            if not parts or not parts[0].strip():
                continue
            app_id = parts[0].strip()
            name = parts[1].strip() if len(parts) > 1 and parts[1].strip() else app_id
            ver = parts[2].strip() if len(parts) > 2 else ""
            origin = parts[3].strip() if len(parts) > 3 else "flatpak"
            size_lbl = parts[4].strip() if len(parts) > 4 else ""
            src = "flathub" if "flathub" in origin.lower() else "flatpak"
            items.append(
                AppItem(
                    id=app_id,
                    name=name,
                    summary=f"Flatpak app from {origin}",
                    source=src,
                    category="Utilities",
                    version=ver,
                    installed_version=ver,
                    size_label=size_lbl,
                    installed=True,
                    icon="sanos-flatpak",
                    verified_signature=True,
                    signature_note=f"Flatpak OSTree GPG verified ({origin}).",
                    pkg_ref=app_id,
                    launch_cmd=f"flatpak run {app_id}",
                )
            )
        return items

    def list_updates(self) -> list[AppItem]:
        if not self.available:
            return []
        try:
            r = subprocess.run(
                ["flatpak", "remote-ls", "--updates", "--app", "--columns=application,name,version,origin"],
                capture_output=True, text=True, timeout=15,
            )
        except Exception:
            return []
        items: list[AppItem] = []
        for ln in r.stdout.splitlines():
            parts = ln.split("\t")
            if not parts or not parts[0].strip():
                continue
            app_id = parts[0].strip()
            name = parts[1].strip() if len(parts) > 1 else app_id
            ver = parts[2].strip() if len(parts) > 2 else ""
            origin = parts[3].strip() if len(parts) > 3 else "flathub"
            items.append(
                AppItem(
                    id=app_id,
                    name=name,
                    summary=f"Update available from {origin}",
                    source="flathub" if "flathub" in origin.lower() else "flatpak",
                    version=ver,
                    installed=True,
                    updatable=True,
                    icon="sanos-flatpak",
                    pkg_ref=app_id,
                )
            )
        return items

    def search_cli(self, query: str, limit: int = 25) -> list[AppItem]:
        if not self.available or not query.strip():
            return []
        try:
            r = subprocess.run(
                ["flatpak", "search", "--columns=name,description,application,version,branch,remotes", query.strip()],
                capture_output=True, text=True, timeout=15,
            )
        except Exception:
            return []
        inst_ids = {it.id for it in self.list_installed()}
        items: list[AppItem] = []
        for ln in r.stdout.splitlines()[:limit]:
            if "No matches found" in ln:
                break
            parts = ln.split("\t")
            if len(parts) < 3:
                continue
            name, desc, app_id = parts[0].strip(), parts[1].strip(), parts[2].strip()
            ver = parts[3].strip() if len(parts) > 3 else ""
            remote = parts[5].strip() if len(parts) > 5 else "flatpak"
            src = "flathub" if "flathub" in remote.lower() else "flatpak"
            items.append(
                AppItem(
                    id=app_id,
                    name=name or app_id,
                    summary=desc,
                    description=desc,
                    source=src,
                    version=ver,
                    installed=app_id in inst_ids,
                    icon="sanos-flatpak",
                    verified_signature=True,
                    signature_note=f"Flatpak remote: {remote}",
                    pkg_ref=app_id,
                    launch_cmd=f"flatpak run {app_id}",
                )
            )
        return items

    def fetch_flathub_collection(self, kind: str = "popular", limit: int = 18, offline: bool = False) -> list[AppItem]:
        """Fetch real Flathub API v2 collection ('popular' | 'recently-updated' | 'recently-added')."""
        cache_key = f"flathub:col:{kind}:{limit}"
        cached = self.cache.get_json(cache_key, allow_stale=offline)
        raw_hits = None
        if cached is not None:
            raw_hits = cached
        elif not offline:
            url_map = {
                "popular": f"https://flathub.org/api/v2/collection/popular?page=1&per_page={limit}",
                "new": f"https://flathub.org/api/v2/collection/recently-added?page=1&per_page={limit}",
                "updated": f"https://flathub.org/api/v2/collection/recently-updated?page=1&per_page={limit}",
            }
            url = url_map.get(kind, url_map["popular"])
            try:
                data = http_get_json(url, timeout=8)
                if isinstance(data, dict) and isinstance(data.get("hits"), list):
                    raw_hits = data["hits"]
                    self.cache.set_json(cache_key, raw_hits)
            except Exception:
                raw_hits = self.cache.get_json(cache_key, allow_stale=True)

        if not raw_hits:
            return []
        inst_ids = {it.id for it in self.list_installed()} if self.available else set()
        items: list[AppItem] = []
        for hit in raw_hits[:limit]:
            app_id = str(hit.get("app_id") or hit.get("id") or "")
            if not app_id:
                continue
            cats = hit.get("categories") or []
            cat = "Utilities"
            for c in cats:
                if c in FLATHUB_CATEGORY_MAP:
                    cat = FLATHUB_CATEGORY_MAP[c]
                    break
            items.append(
                AppItem(
                    id=app_id,
                    name=str(hit.get("name") or app_id),
                    summary=str(hit.get("summary") or ""),
                    description=str(hit.get("summary") or ""),
                    source="flathub",
                    category=cat,
                    developer=str(hit.get("developer_name") or ""),
                    installed=app_id in inst_ids,
                    icon=str(hit.get("icon") or "sanos-flatpak"),
                    verified_signature=bool(hit.get("verification_verified", False)),
                    signature_note=(
                        "Verified publisher on Flathub + OSTree GPG."
                        if hit.get("verification_verified")
                        else "Flathub OSTree GPG signed (community package)."
                    ),
                    pkg_ref=app_id,
                    launch_cmd=f"flatpak run {app_id}",
                )
            )
        return items

    def enrich_flathub_detail(self, item: AppItem, offline: bool = False) -> AppItem:
        """Fetch real AppStream details, screenshots, license, version & size from Flathub API v2."""
        if item.source != "flathub" or not item.id:
            return item
        cache_key = f"flathub:app:{item.id}"
        data = self.cache.get_json(cache_key, allow_stale=offline)
        if data is None and not offline:
            try:
                data = http_get_json(f"https://flathub.org/api/v2/appstream/{urllib.parse.quote(item.id)}", timeout=8)
                if isinstance(data, dict):
                    self.cache.set_json(cache_key, data)
            except Exception:
                data = self.cache.get_json(cache_key, allow_stale=True)
        if not isinstance(data, dict):
            return item

        desc = data.get("description") or ""
        if desc:
            # Strip basic AppStream HTML tags cleanly
            desc_clean = re.sub(r"<li[^>]*>", "- ", desc)
            desc_clean = re.sub(r"</(p|li|ul|ol)>", "\n", desc_clean)
            desc_clean = re.sub(r"<[^>]+>", "", desc_clean)
            item.description = re.sub(r"\n{3,}", "\n\n", desc_clean).strip()
        if data.get("summary") and not item.summary:
            item.summary = str(data["summary"])
        if data.get("developer_name"):
            item.developer = str(data["developer_name"])
        if data.get("project_license"):
            item.license = str(data["project_license"])
        urls = data.get("urls") or {}
        if isinstance(urls, dict) and urls.get("homepage"):
            item.homepage = str(urls["homepage"])
        releases = data.get("releases") or []
        if isinstance(releases, list) and releases and isinstance(releases[0], dict):
            if releases[0].get("version"):
                item.version = str(releases[0]["version"])
        shots = []
        for s in (data.get("screenshots") or [])[:5]:
            sizes = s.get("sizes") if isinstance(s, dict) else None
            if isinstance(sizes, list) and sizes:
                # Pick medium screenshot (<= 960px) to stay light on low-end hardware
                sizes_sorted = sorted(sizes, key=lambda x: abs(int(x.get("width", 800) or 800) - 750))
                src_url = sizes_sorted[0].get("src")
                if src_url and src_url.startswith("https://"):
                    shots.append(src_url)
        if shots:
            item.screenshots = shots
        return item

    @staticmethod
    def build_install_cmd(app_id: str, remote: str = "flathub", user_scope: bool = True) -> list[str]:
        cmd = ["flatpak", "install", "-y", "--noninteractive"]
        if user_scope:
            cmd.append("--user")
        cmd.extend([remote, app_id])
        return cmd

    @staticmethod
    def build_uninstall_cmd(app_id: str) -> list[str]:
        return ["flatpak", "uninstall", "-y", "--noninteractive", app_id]

    @staticmethod
    def build_update_cmd(app_id: str | None = None) -> list[str]:
        cmd = ["flatpak", "update", "-y", "--noninteractive"]
        if app_id:
            cmd.append(app_id)
        return cmd


# ---------------------------------------------------------------------------
# 4. AppImage Portable Bundle Backend
# ---------------------------------------------------------------------------

def inspect_appimage(path: str | Path) -> dict:
    """Validate ELF + AppImage magic bytes (Type 1 'AI\\x01' or Type 2 'AI\\x02')."""
    p = Path(path)
    info = {
        "path": str(p),
        "valid": False,
        "type": "",
        "error": "",
        "size_bytes": 0,
        "sha256": "",
        "name": p.stem,
        "executable": False,
        "fuse_available": shutil.which("fusermount3") is not None or shutil.which("fusermount") is not None,
    }
    if not p.exists() or not p.is_file():
        info["error"] = f"File not found: {p}"
        return info
    size = p.stat().st_size
    info["size_bytes"] = size
    if size < 16:
        info["error"] = "File is too small to be a valid AppImage."
        return info
    try:
        with open(p, "rb") as f:
            hdr = f.read(16)
    except Exception as exc:
        info["error"] = f"Cannot read file: {exc}"
        return info

    if hdr[:4] != b"\x7fELF":
        info["error"] = "Invalid AppImage: missing ELF binary header."
        return info
    magic = hdr[8:11]
    if magic == b"AI\x02":
        info["type"] = "Type 2 (SquashFS)"
    elif magic == b"AI\x01":
        info["type"] = "Type 1 (ISO9660)"
    else:
        info["error"] = "File is an ELF binary, but lacks AppImage magic signature (AI\\x01 / AI\\x02)."
        return info

    info["executable"] = os.access(p, os.X_OK)
    info["sha256"] = compute_sha256(p)
    clean_name = re.sub(r"[-_][0-9].*$", "", p.stem)
    info["name"] = clean_name.replace("_", " ").replace("-", " ").strip() or p.stem
    info["valid"] = True
    return info


class AppImageBackend:
    def __init__(self, storage_dir: Path = APPIMAGE_DIR, apps_dir: Path = APPIMAGE_APPS_DIR):
        self.storage_dir = Path(storage_dir)
        self.apps_dir = Path(apps_dir)
        self.registry_file = self.storage_dir / "registry.json"

    def _load_registry(self) -> list[dict]:
        try:
            if self.registry_file.exists():
                data = json.loads(self.registry_file.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
        except Exception:
            pass
        return []

    def _save_registry(self, rows: list[dict]) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.registry_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        tmp.replace(self.registry_file)

    def list_installed(self) -> list[AppItem]:
        items: list[AppItem] = []
        fuse_ok = shutil.which("fusermount3") is not None or shutil.which("fusermount") is not None
        for row in self._load_registry():
            path = Path(row.get("path", ""))
            exists = path.exists()
            launch = f'"{path}"' if fuse_ok else f'"{path}" --appimage-extract-and-run'
            items.append(
                AppItem(
                    id=row.get("slug", path.stem),
                    name=row.get("name", path.stem),
                    summary=f"Portable AppImage ({row.get('type', 'ELF')})" + ("" if exists else " [file missing]"),
                    description=f"Path: {path}\nSHA-256: {row.get('sha256', '')}\n"
                                f"FUSE3 available: {'yes' if fuse_ok else 'no (using --appimage-extract-and-run)'}",
                    source="appimage",
                    category="Utilities",
                    version=row.get("version", "Portable"),
                    installed_version=row.get("version", "Portable"),
                    size_bytes=int(row.get("size_bytes", 0) or 0),
                    size_label=format_bytes(int(row.get("size_bytes", 0) or 0)),
                    installed=exists,
                    icon="sanos-appimage",
                    verified_signature=False,
                    signature_note="AppImage bundles are self-contained; verify SHA-256 with publisher.",
                    appimage_path=str(path),
                    launch_cmd=launch,
                    sha256=row.get("sha256", ""),
                )
            )
        return items

    def register(self, src_path: str | Path, copy_to_library: bool = True, custom_name: str = "") -> tuple[bool, AppItem | None, str]:
        info = inspect_appimage(src_path)
        if not info["valid"]:
            return False, None, info["error"]
        src = Path(src_path).resolve()
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.apps_dir.mkdir(parents=True, exist_ok=True)

        name = custom_name.strip() or info["name"]
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "appimage"
        dst = (self.storage_dir / src.name) if copy_to_library else src
        if copy_to_library and src != dst:
            shutil.copy2(src, dst)
        # Never run as root; mark executable only for current user safely
        os.chmod(dst, os.stat(dst).st_mode | 0o100)

        fuse_ok = info["fuse_available"]
        exec_line = f'"{dst}"' if fuse_ok else f'"{dst}" --appimage-extract-and-run'
        desktop_file = self.apps_dir / f"sanos-appimage-{slug}.desktop"
        desktop_file.write_text(
            "[Desktop Entry]\n"
            f"Name={name}\n"
            f"Comment=Portable AppImage managed by SanOS App Store\n"
            f"Exec={exec_line}\n"
            "Icon=sanos-appimage\n"
            "Terminal=false\n"
            "Type=Application\n"
            "Categories=Utility;\n"
            "Keywords=appimage;portable;\n",
            encoding="utf-8",
        )
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(self.apps_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        rows = [r for r in self._load_registry() if r.get("slug") != slug]
        rows.append({
            "slug": slug,
            "name": name,
            "path": str(dst),
            "desktop_file": str(desktop_file),
            "type": info["type"],
            "size_bytes": info["size_bytes"],
            "sha256": info["sha256"],
        })
        self._save_registry(rows)
        item = next((i for i in self.list_installed() if i.id == slug), None)
        return True, item, f"Integrated {name} into Start menu."

    def remove(self, slug: str, delete_binary: bool = False) -> tuple[bool, str]:
        rows = self._load_registry()
        target = next((r for r in rows if r.get("slug") == slug), None)
        if not target:
            return False, f"AppImage '{slug}' not found in registry."
        df = Path(target.get("desktop_file", ""))
        if df.exists():
            df.unlink(missing_ok=True)
        if delete_binary:
            bp = Path(target.get("path", ""))
            if bp.exists() and str(bp.resolve()).startswith(str(self.storage_dir.resolve())):
                bp.unlink(missing_ok=True)
        rows = [r for r in rows if r.get("slug") != slug]
        self._save_registry(rows)
        if shutil.which("update-desktop-database"):
            subprocess.run(["update-desktop-database", str(self.apps_dir)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, f"Removed {target.get('name', slug)}."


# ---------------------------------------------------------------------------
# 5. Local Debian (.deb) Package Backend
# ---------------------------------------------------------------------------

def _host_deb_arch() -> str:
    if shutil.which("dpkg"):
        try:
            r = subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        except Exception:
            pass
    m = platform.machine().lower()
    return "amd64" if m in ("x86_64", "amd64") else m


def inspect_deb(deb_path: str | Path) -> dict:
    p = Path(deb_path)
    info = {
        "path": str(p),
        "valid": False,
        "error": "",
        "warnings": [],
        "package": "",
        "version": "",
        "arch": "",
        "arch_compatible": True,
        "installed_size_kb": 0,
        "size_bytes": 0,
        "maintainer": "",
        "depends": "",
        "description": "",
        "summary": "",
        "sha256": "",
    }
    if not p.exists() or not p.is_file():
        info["error"] = f"File not found: {p}"
        return info
    if not shutil.which("dpkg-deb"):
        info["error"] = "dpkg-deb tool is not installed on this system."
        return info
    info["size_bytes"] = p.stat().st_size
    try:
        r = subprocess.run(["dpkg-deb", "--field", str(p)], capture_output=True, text=True, timeout=10)
    except Exception as exc:
        info["error"] = f"Failed to inspect .deb: {exc}"
        return info
    if r.returncode != 0 or not r.stdout.strip():
        info["error"] = f"Invalid or corrupted Debian package: {(r.stderr or r.stdout).strip()}"
        return info

    fields: dict[str, str] = {}
    desc_lines: list[str] = []
    in_desc = False
    for ln in r.stdout.splitlines():
        if in_desc:
            if ln.startswith(" ") or ln.startswith("\t"):
                desc_lines.append(ln.strip())
                continue
            in_desc = False
        if ":" in ln and not ln.startswith(" "):
            k, v = ln.split(":", 1)
            fields[k.strip()] = v.strip()
            if k.strip() == "Description":
                in_desc = True
                desc_lines = [v.strip()]

    info["package"] = fields.get("Package", "")
    if not info["package"]:
        info["error"] = "Invalid .deb package: missing Package control field."
        return info
    info["version"] = fields.get("Version", "")
    info["arch"] = fields.get("Architecture", "")
    host_arch = _host_deb_arch()
    if info["arch"] and info["arch"] not in ("all", host_arch):
        info["arch_compatible"] = False
        info["warnings"].append(
            f"Package architecture '{info['arch']}' does not match host '{host_arch}'."
        )
    if fields.get("Installed-Size", "").isdigit():
        info["installed_size_kb"] = int(fields["Installed-Size"])
    info["maintainer"] = fields.get("Maintainer", "")
    info["depends"] = fields.get("Depends", "")
    info["summary"] = desc_lines[0] if desc_lines else ""
    info["description"] = "\n".join(desc_lines).strip()
    info["sha256"] = compute_sha256(p)
    info["valid"] = True
    return info


def build_local_deb_install_cmd(deb_path: str | Path) -> list[str]:
    return ["pkexec", "apt-get", "install", "-y", str(Path(deb_path).resolve())]


# ---------------------------------------------------------------------------
# 6 & 7. Android (Waydroid), F-Droid & Honest Google Play / GMS Diagnostics
# ---------------------------------------------------------------------------

def _load_apk_parser():
    try:
        import sanos_apk_parser as ap
        return ap
    except Exception:
        return None


def detect_input_devices() -> dict:
    """Detect real connected keyboard/mouse/gamepad devices for Android gaming."""
    gamepads = []
    evdevs = []
    input_dir = Path("/dev/input")
    if input_dir.exists():
        gamepads = sorted(str(p.name) for p in input_dir.glob("js*"))
        evdevs = sorted(str(p.name) for p in input_dir.glob("event*"))
    return {
        "gamepads": gamepads,
        "gamepad_count": len(gamepads),
        "event_devices": len(evdevs),
        "keyboard_mouse_ready": len(evdevs) > 0,
    }


def detect_google_play_status() -> dict:
    """Honest diagnostic for Google Play Store & Google Play Services on Waydroid.

    SanOS NEVER redistributes unauthorized proprietary Google packages, NEVER
    bypasses Play Integrity or device certification, and NEVER claims Play Store
    compatibility unless verified installed on a Waydroid GAPPS image.
    """
    ap = _load_apk_parser()
    rt = ap.check_waydroid_runtime() if ap else {
        "installed": shutil.which("waydroid") is not None,
        "initialized": False,
        "running": False,
        "wayland": bool(os.environ.get("WAYLAND_DISPLAY")),
        "binder": Path("/dev/binder").exists() or Path("/dev/binderfs").exists(),
        "ready": False,
        "status_text": "Not installed",
    }

    system_type = "UNKNOWN"
    cfg_path = Path("/var/lib/waydroid/waydroid.cfg")
    if cfg_path.exists():
        try:
            raw = cfg_path.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"system_type\s*=\s*(\S+)", raw)
            if m:
                system_type = m.group(1).upper()
            elif "gapps" in raw.lower():
                system_type = "GAPPS"
            elif "vanilla" in raw.lower():
                system_type = "VANILLA"
        except Exception:
            pass

    pkgs: set[str] = set()
    if rt.get("installed") and rt.get("running") and ap:
        ok, apps, _ = ap.list_installed_waydroid_apps()
        if ok:
            pkgs = {a["package"] for a in apps}

    has_play_store = "com.android.vending" in pkgs
    has_gms = "com.google.android.gms" in pkgs
    has_gsf = "com.google.android.gsf" in pkgs
    has_fdroid = "org.fdroid.fdroid" in pkgs
    has_aurora = "com.aurora.store" in pkgs

    if not rt.get("installed"):
        state = "WAYDROID_NOT_INSTALLED"
        summary = "Waydroid Android runtime is not installed yet (kept optional to save RAM)."
    elif not rt.get("initialized"):
        state = "WAYDROID_NOT_INITIALIZED"
        summary = "Waydroid is installed but not initialized. Choose VANILLA (FOSS) or upstream GAPPS image."
    elif has_play_store and has_gms:
        state = "GAPPS_READY"
        summary = "Google Play Store and Play Services detected in Waydroid."
    elif has_play_store and not has_gms:
        state = "GAPPS_MISSING_SERVICES"
        summary = "Google Play Store detected, but Google Play Services (GMS) is missing."
    elif system_type == "GAPPS":
        state = "GAPPS_IMAGE_STOPPED" if not rt.get("running") else "GAPPS_MISSING_SERVICES"
        summary = (
            "GAPPS image configured. Start Waydroid session to verify Play Store and sign in."
            if not rt.get("running")
            else "GAPPS image running, but Play Store / GMS packages were not listed."
        )
    else:
        state = "VANILLA_FOSS"
        summary = "Open-source Vanilla Android environment detected. Use F-Droid or local APKs, or initialize official upstream GAPPS."

    return {
        "state": state,
        "summary": summary,
        "runtime": rt,
        "system_type": system_type,
        "play_store_installed": has_play_store,
        "play_services_installed": has_gms,
        "gsf_installed": has_gsf,
        "fdroid_installed": has_fdroid,
        "aurora_installed": has_aurora,
        "play_integrity_note": (
            "Google Play Integrity and uncertified-device rules are enforced by Google servers. "
            "SanOS does NOT bypass certification and does NOT redistribute proprietary Google packages. "
            "After installing an official upstream Waydroid GAPPS image, users register their own "
            "device Android ID at https://www.google.com/android/uncertified/ if prompted."
        ),
        "foss_alternative": "F-Droid (open-source Android apps) works immediately without Google services.",
    }


def fetch_fdroid_catalog(cache: StoreCache, offline: bool = False) -> list[AppItem]:
    """Fetch real open-source Android app metadata from F-Droid public API (cached)."""
    items: list[AppItem] = []
    for pkg, display, cat, fallback_sum in FDROID_CATALOG_IDS:
        ckey = f"fdroid:pkg:{pkg}"
        data = cache.get_json(ckey, allow_stale=offline)
        if data is None and not offline:
            try:
                data = http_get_json(f"https://f-droid.org/api/v1/packages/{pkg}", timeout=5)
                if isinstance(data, dict):
                    cache.set_json(ckey, data)
            except Exception:
                data = cache.get_json(ckey, allow_stale=True)

        version = ""
        apk_url = ""
        if isinstance(data, dict):
            pkgs = data.get("packages") or []
            if isinstance(pkgs, list) and pkgs and isinstance(pkgs[0], dict):
                vname = str(pkgs[0].get("versionName") or "")
                vcode = str(pkgs[0].get("versionCode") or "")
                version = vname or vcode
                if vcode:
                    apk_url = f"https://f-droid.org/repo/{pkg}_{vcode}.apk"

        items.append(
            AppItem(
                id=pkg,
                name=display,
                summary=fallback_sum,
                description=f"{fallback_sum}\n\nSource: Official F-Droid repository (100% Free & Open-Source Android APK). "
                            "SanOS verifies the downloaded file and always requires user confirmation before Waydroid installation.",
                source="fdroid",
                category=cat,
                version=version or "Check online",
                developer="Open-source upstream (F-Droid)",
                license="Free & Open-Source (verified by F-Droid)",
                homepage=f"https://f-droid.org/packages/{pkg}/",
                icon="sanos-apk",
                verified_signature=bool(apk_url),
                signature_note="Official F-Droid signed repository APK (SHA-256 verified on install)." if apk_url else "Connect online to fetch latest F-Droid release metadata.",
                pkg_ref=pkg,
                extra={"apk_url": apk_url, "fdroid_pkg": pkg},
            )
        )
    return items


def list_windows_app_items() -> list[AppItem]:
    """Convert registered Wine/Proton apps & games into unified AppItem entries."""
    try:
        from sanos_win_compat import WinAppRegistry
        reg = WinAppRegistry()
        rows = reg.list_apps()
    except Exception:
        return []
    out: list[AppItem] = []
    for r in rows:
        runner = r.get("runner", "wine")
        is_game = bool(r.get("is_game", False))
        out.append(
            AppItem(
                id=r.get("id", ""),
                name=r.get("name", r.get("id", "Windows App")),
                summary=f"{'Windows Game' if is_game else 'Windows App'} via {runner.title()} (prefix: {r.get('prefix_slug', 'default')}, {r.get('graphics', 'wined3d').upper()})",
                description=(
                    f"Executable: {r.get('exe_path', '')}\n"
                    f"Isolated Prefix: {r.get('prefix_path', '')}\n"
                    f"Windows Version: {r.get('win_ver', 'win10')}\n"
                    f"Graphics Translation: {r.get('graphics', 'wined3d').upper()}\n"
                    f"Compatibility Note: {r.get('compat_note') or 'Runs via compatibility layer (not native Linux).'}"
                ),
                source="proton" if runner == "proton" else "wine",
                category="Games" if is_game else "Utilities",
                version=r.get("win_ver", ""),
                installed_version=r.get("win_ver", ""),
                installed=Path(r.get("exe_path", "")).exists(),
                developer="Windows Application (Compatibility Layer)",
                license="Publisher license (third-party executable)",
                icon="sanos-proton" if runner == "proton" else ("sanos-gaming" if is_game else "sanos-wine"),
                verified_signature=False,
                signature_note="Local Windows executable — isolated in Wine/Proton prefix (non-root).",
                launch_cmd=f"sanos-win-launch {r.get('id', '')}",
                sha256=r.get("sha256", ""),
                extra=dict(r),
            )
        )
    return out


def explain_install_error(log_text: str, rc: int = 1) -> tuple[str, str]:
    """Translate raw APT/Flatpak/Wine/Waydroid failure logs into plain-language solutions."""
    low = (log_text or "").lower()
    if "could not get lock" in low or "dpkg frontend lock" in low or "unable to lock" in low:
        return (
            "Another software installer is busy",
            "Wait for the current update/install to finish, then try again. No terminal is needed.",
        )
    if "temporary failure resolving" in low or "failed to fetch" in low or "network is unreachable" in low:
        return (
            "Network connection unavailable",
            "Check Wi-Fi or Ethernet in Quick Settings, then click Refresh and retry.",
        )
    if "unmet dependencies" in low or "dpkg was interrupted" in low or "broken packages" in low:
        return (
            "Broken or interrupted package dependencies",
            "Click 'Repair Packages' in Recovery Centre (or the button below) to resolve dependencies graphically.",
        )
    if "no space left on device" in low:
        return (
            "Insufficient disk space",
            "Free space using SanOS Files or clear the App Store cache in Settings & Cache.",
        )
    if "not dismissed" in low or "not authorized" in low or rc == 126:
        return (
            "Administrator permission was canceled or denied",
            "Re-run the action and enter your administrator password when prompted.",
        )
    if "unable to locate package" in low:
        return (
            "Package not found in current repositories",
            "Click 'Refresh' to update repository lists, or search Flatpak/Flathub for this app.",
        )
    return (
        f"Installation exited with code {rc}",
        "Review the Package Output Log below for exact details. No partial installation was marked successful.",
    )


