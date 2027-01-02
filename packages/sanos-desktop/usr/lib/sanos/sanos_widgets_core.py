#!/usr/bin/env python3
"""SanOS Desktop Widgets Core — Pure-Python persistence, catalog, and real Linux telemetry helpers.

100% local storage under ~/.config/sanos/widgets.json and ~/.config/sanos/notes/.
Zero telemetry, zero browser engine, zero arbitrary code execution.
"""

import datetime
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_DIR = Path.home() / ".config" / "sanos"
WIDGETS_FILE = CONFIG_DIR / "widgets.json"
NOTES_DIR = CONFIG_DIR / "notes"
WEATHER_CACHE_FILE = CONFIG_DIR / "weather-cache.json"

SIZE_PRESETS = {
    "small": (210, 145),
    "medium": (256, 200),
    "large": (320, 265),
}

STICKY_STYLES = {
    "slate": "#1e293b",
    "amber": "#78350f",
    "sage": "#14532d",
    "sky": "#0c4a6e",
}

ANALOG_STYLES = ("classic-dark", "minimal-light", "precision-blue")

WIDGET_CATALOG = [
    {
        "type": "digital-clock",
        "name": "Digital Clock",
        "category": "Time",
        "icon": "preferences-system-time-symbolic",
        "description": "Time, date, and weekday with 12-hour and 24-hour formats.",
        "default_size": "small",
        "default_pos": (990, 48),
        "default_cfg": {"format_24h": False},
    },
    {
        "type": "analog-clock",
        "name": "Analog Clock",
        "category": "Time",
        "icon": "alarm-symbolic",
        "description": "Smooth Cairo analog clock with 3 original dial styles.",
        "default_size": "small",
        "default_pos": (990, 210),
        "default_cfg": {"style": "classic-dark"},
    },
    {
        "type": "calendar",
        "name": "Calendar",
        "category": "Time",
        "icon": "x-office-calendar-symbolic",
        "description": "Monthly calendar with today highlight and month navigation.",
        "default_size": "medium",
        "default_pos": (980, 380),
        "default_cfg": {},
    },
    {
        "type": "weather",
        "name": "Weather",
        "category": "Info",
        "icon": "weather-clear-symbolic",
        "description": "Optional Open-Meteo weather with offline last-known cache.",
        "default_size": "small",
        "default_pos": (755, 48),
        "default_cfg": {"location": "New Delhi", "lat": 28.6139, "lon": 77.2090},
    },
    {
        "type": "system-monitor",
        "name": "System Monitor",
        "category": "System",
        "icon": "utilities-system-monitor-symbolic",
        "description": "Live CPU, RAM, disk, network speed, and sensors if present.",
        "default_size": "medium",
        "default_pos": (980, 220),
        "default_cfg": {},
    },
    {
        "type": "cpu-ram-gauge",
        "name": "CPU & RAM Gadget",
        "category": "System",
        "icon": "cpu-symbolic",
        "description": "Compact dual-ring resource gauge with configurable interval.",
        "default_size": "small",
        "default_pos": (755, 210),
        "default_cfg": {},
    },
    {
        "type": "battery",
        "name": "Battery",
        "category": "System",
        "icon": "battery-good-symbolic",
        "description": "Charge percentage, status, and ETA (auto-hides without battery).",
        "default_size": "small",
        "default_pos": (755, 370),
        "default_cfg": {"auto_hide_if_absent": True},
    },
    {
        "type": "notes",
        "name": "Notes",
        "category": "Productivity",
        "icon": "accessories-text-editor-symbolic",
        "description": "Quick multi-note pad with local autosave.",
        "default_size": "medium",
        "default_pos": (40, 240),
        "default_cfg": {"active_note": "Quick Note"},
    },
    {
        "type": "photo-slideshow",
        "name": "Photo Slideshow",
        "category": "Media",
        "icon": "image-x-generic-symbolic",
        "description": "Local folder slideshow with pause/resume (never uploads).",
        "default_size": "medium",
        "default_pos": (320, 240),
        "default_cfg": {"folder": str(Path.home() / "Pictures"), "interval_s": 8, "paused": False},
    },
    {
        "type": "music",
        "name": "Music Control",
        "category": "Media",
        "icon": "audio-x-generic-symbolic",
        "description": "Play/pause, skip, and track title via MPRIS (playerctl).",
        "default_size": "small",
        "default_pos": (320, 48),
        "default_cfg": {},
    },
    {
        "type": "disk-monitor",
        "name": "Disk Monitor",
        "category": "System",
        "icon": "drive-harddisk-symbolic",
        "description": "Available/used root storage visualization.",
        "default_size": "small",
        "default_pos": (540, 48),
        "default_cfg": {"mount": "/"},
    },
    {
        "type": "world-clock",
        "name": "World Clock",
        "category": "Time",
        "icon": "preferences-desktop-locale-symbolic",
        "description": "Compare multiple IANA time zones side by side.",
        "default_size": "medium",
        "default_pos": (540, 210),
        "default_cfg": {"zones": ["Asia/Kolkata", "UTC", "America/New_York", "Europe/London"]},
    },
    {
        "type": "network",
        "name": "Network",
        "category": "System",
        "icon": "network-wireless-symbolic",
        "description": "Connection status, Wi-Fi signal strength, and RX/TX speed.",
        "default_size": "small",
        "default_pos": (540, 430),
        "default_cfg": {},
    },
    {
        "type": "sticky-note",
        "name": "Sticky Notes",
        "category": "Productivity",
        "icon": "text-x-generic-symbolic",
        "description": "Editable desktop sticky note with color styles and autosave.",
        "default_size": "small",
        "default_pos": (40, 460),
        "default_cfg": {"style": "amber", "note_id": "sticky-1"},
    },
    {
        "type": "launcher",
        "name": "App Launcher",
        "category": "Productivity",
        "icon": "view-grid-symbolic",
        "description": "Compact quick-launch tile pad with drag-and-drop shortcuts.",
        "default_size": "small",
        "default_pos": (265, 460),
        "default_cfg": {
            "apps": [
                {"name": "Files", "exec": "sanos-files", "icon": "sanos-files"},
                {"name": "Browser", "exec": "firefox-esr", "icon": "firefox-esr"},
                {"name": "Terminal", "exec": "xfce4-terminal", "icon": "xfce4-terminal"},
                {"name": "Settings", "exec": "sanos-settings", "icon": "sanos-settings"},
            ]
        },
    },
]

CATALOG_BY_TYPE = {item["type"]: item for item in WIDGET_CATALOG}

DEFAULT_APPEARANCE = {
    "transparency": 0.86,
    "bg_color": "",
    "theme": "auto",  # "dark" | "light" | "auto"
    "font_size": 11,
    "border_radius": 14,
    "shadow_intensity": 0.45,
    "refresh_s": 2,
    "always_on_top": False,
}


def make_widget_instance(wtype: str, wid: str | None = None, x: int | None = None, y: int | None = None) -> dict:
    spec = CATALOG_BY_TYPE.get(wtype)
    if not spec:
        raise ValueError(f"Unknown widget type: {wtype}")
    dx, dy = spec["default_pos"]
    sz = spec["default_size"]
    w, h = SIZE_PRESETS[sz]
    import uuid
    inst_id = wid or f"{wtype}-{uuid.uuid4().hex[:6]}"
    return {
        "id": inst_id,
        "type": wtype,
        "x": dx if x is None else int(x),
        "y": dy if y is None else int(y),
        "size": sz,
        "width": w,
        "height": h,
        "appearance": dict(DEFAULT_APPEARANCE),
        "config": json.loads(json.dumps(spec["default_cfg"])),
    }


def default_widgets_state() -> dict:
    return {
        "visible": True,
        "widgets": [
            make_widget_instance("digital-clock", wid="default-clock", x=1016, y=46),
            make_widget_instance("system-monitor", wid="default-sysmon", x=1016, y=208),
            make_widget_instance("calendar", wid="default-calendar", x=1016, y=424),
        ],
    }


def load_widgets_state() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if WIDGETS_FILE.exists():
        try:
            data = json.loads(WIDGETS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("widgets"), list):
                data.setdefault("visible", True)
                return data
        except Exception:
            pass
    st = default_widgets_state()
    save_widgets_state(st)
    return st


def save_widgets_state(state: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = WIDGETS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(WIDGETS_FILE)


# ---------- Notes & Sticky Notes local storage ----------
def _safe_note_path(name: str) -> Path:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    slug = "".join(ch if ch.isalnum() or ch in ("-", "_", " ") else "_" for ch in (name or "note")).strip()[:48]
    if not slug:
        slug = "note"
    return NOTES_DIR / f"{slug}.txt"


def list_notes() -> list[str]:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    names = sorted(p.stem for p in NOTES_DIR.glob("*.txt") if not p.stem.startswith("sticky-"))
    return names or ["Quick Note"]


def read_note(name: str) -> str:
    p = _safe_note_path(name)
    try:
        return p.read_text(encoding="utf-8") if p.exists() else ""
    except Exception:
        return ""


def write_note(name: str, text: str) -> None:
    p = _safe_note_path(name)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(p)


# ---------- Real Linux Telemetry Helpers ----------
def read_cpu_times() -> tuple[int, int]:
    try:
        vals = list(map(int, Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0].split()[1:]))
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        return idle, sum(vals)
    except Exception:
        return 0, 1


def read_mem_info() -> tuple[float, int, int]:
    """Return (fraction_used, used_mb, total_mb)."""
    try:
        info = {}
        for ln in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            p = ln.split(":")
            if len(p) == 2:
                info[p[0]] = int(p[1].strip().split()[0])
        tot = max(1, info.get("MemTotal", 1))
        avail = info.get("MemAvailable", 0)
        used = max(0, tot - avail)
        return used / tot, used // 1024, tot // 1024
    except Exception:
        return 0.0, 0, 0


def read_disk_info(mount: str = "/") -> tuple[float, float, float, float]:
    """Return (fraction_used, used_gb, free_gb, total_gb)."""
    target = mount if Path(mount).exists() else "/"
    u = shutil.disk_usage(target)
    gb = 1024 ** 3
    return u.used / max(1, u.total), u.used / gb, u.free / gb, u.total / gb


def read_net_bytes() -> tuple[int, int]:
    """Return (rx_bytes, tx_bytes) summed over non-loopback interfaces."""
    rx = tx = 0
    try:
        for ln in Path("/proc/net/dev").read_text(encoding="utf-8").splitlines()[2:]:
            if ":" not in ln:
                continue
            iface, rest = ln.split(":", 1)
            if iface.strip() == "lo":
                continue
            cols = rest.split()
            if len(cols) >= 9:
                rx += int(cols[0])
                tx += int(cols[8])
    except Exception:
        pass
    return rx, tx


def read_cpu_temperature() -> float | None:
    """Return CPU/package temperature in Celsius ONLY if a real thermal sensor exists."""
    base = Path("/sys/class/thermal")
    if not base.exists():
        return None
    for z in sorted(base.glob("thermal_zone*")):
        tf = z / "temp"
        if tf.exists():
            try:
                val = int(tf.read_text(encoding="utf-8").strip())
                c = val / 1000.0 if val > 200 else float(val)
                if 0.0 < c < 130.0:
                    return round(c, 1)
            except Exception:
                pass
    return None


def read_battery_info() -> dict | None:
    """Return real battery details or None on desktops/VMs with no battery."""
    ps = Path("/sys/class/power_supply")
    if not ps.exists():
        return None
    for dev in sorted(ps.iterdir()):
        if dev.name.startswith("BAT"):
            try:
                cap = int((dev / "capacity").read_text(encoding="utf-8").strip())
                status = (dev / "status").read_text(encoding="utf-8").strip()
                eta = ""
                e_now = dev / "energy_now"
                p_now = dev / "power_now"
                if e_now.exists() and p_now.exists():
                    en = int(e_now.read_text().strip())
                    pw = int(p_now.read_text().strip())
                    if pw > 0 and "discharging" in status.lower():
                        hrs = en / pw
                        h = int(hrs)
                        m = int(round((hrs - h) * 60))
                        eta = f"{h}h {m}m remaining"
                return {"percent": max(0, min(100, cap)), "status": status, "eta": eta}
            except Exception:
                pass
    return None


def read_network_status() -> dict:
    """Return real NetworkManager status and Wi-Fi signal strength if available."""
    out = {"connected": False, "name": "Offline", "type": "none", "signal": None}
    if not shutil.which("nmcli"):
        return out
    try:
        r = subprocess.run(
            ["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "dev"],
            capture_output=True, text=True, timeout=2,
        )
        for ln in r.stdout.splitlines():
            parts = ln.split(":")
            if len(parts) >= 3 and parts[1] == "connected":
                out["connected"] = True
                out["type"] = parts[0]
                out["name"] = parts[2] or parts[0]
                break
        if out["connected"] and out["type"] == "wifi":
            rw = subprocess.run(
                ["nmcli", "-t", "-f", "IN-USE,SIGNAL", "dev", "wifi", "list"],
                capture_output=True, text=True, timeout=2,
            )
            for ln in rw.stdout.splitlines():
                if ln.startswith("*:"):
                    sig = ln.split(":")[1].strip()
                    if sig.isdigit():
                        out["signal"] = int(sig)
                    break
    except Exception:
        pass
    return out


def read_world_clock(zones: list[str]) -> list[tuple[str, str, str]]:
    """Return [(city_label, time_str, date_str)] for valid IANA zones."""
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    res = []
    for tz_name in zones[:6]:
        try:
            zi = ZoneInfo(tz_name)
            dt = now_utc.astimezone(zi)
            label = tz_name.split("/")[-1].replace("_", " ")
            res.append((label, dt.strftime("%H:%M"), dt.strftime("%a %b %d")))
        except Exception:
            continue
    return res


def read_mpris_status() -> dict:
    """Query active MPRIS player via playerctl cleanly (never fakes playback)."""
    if not shutil.which("playerctl"):
        return {"available": False, "status": "No media playerctl", "title": "Install playerctl for media controls", "artist": ""}
    try:
        st = subprocess.run(["playerctl", "status"], capture_output=True, text=True, timeout=1)
        if st.returncode != 0:
            return {"available": True, "status": "Idle", "title": "No media playing", "artist": ""}
        t = subprocess.run(["playerctl", "metadata", "--format", "{{title}}||{{artist}}"], capture_output=True, text=True, timeout=1)
        parts = t.stdout.strip().split("||") if t.returncode == 0 else [""]
        return {
            "available": True,
            "status": st.stdout.strip() or "Idle",
            "title": parts[0] or "Unknown Track",
            "artist": parts[1] if len(parts) > 1 else "",
        }
    except Exception:
        return {"available": True, "status": "Idle", "title": "No media playing", "artist": ""}


def list_local_photos(folder: str, limit: int = 80) -> list[Path]:
    p = Path(folder)
    if not p.exists() or not p.is_dir():
        return []
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    out = []
    try:
        for item in sorted(p.iterdir()):
            if item.is_file() and item.suffix.lower() in exts:
                out.append(item)
                if len(out) >= limit:
                    break
    except Exception:
        pass
    return out


# ---------- Optional Offline-Friendly Weather (Open-Meteo, zero API key) ----------
WMO_LABELS = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 71: "Light snow", 73: "Snow",
    75: "Heavy snow", 80: "Rain showers", 95: "Thunderstorm",
}


def load_weather_cache(location: str) -> dict | None:
    if not WEATHER_CACHE_FILE.exists():
        return None
    try:
        data = json.loads(WEATHER_CACHE_FILE.read_text(encoding="utf-8"))
        return data.get(location) if isinstance(data, dict) else None
    except Exception:
        return None


def fetch_weather(location: str, lat: float, lon: float, timeout: float = 4.0) -> dict:
    """Fetch current weather from Open-Meteo (free, no key). Falls back honestly to offline cache."""
    cached = load_weather_cache(location)
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat:.4f}&longitude={lon:.4f}"
        "&current=temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SanOS-Widgets/1.9"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        cur = payload.get("current", {})
        code = int(cur.get("weather_code", 0))
        entry = {
            "location": location,
            "temp_c": cur.get("temperature_2m"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind_kmh": cur.get("wind_speed_10m"),
            "condition": WMO_LABELS.get(code, f"Code {code}"),
            "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "offline": False,
            "error": "",
        }
        all_cache = {}
        if WEATHER_CACHE_FILE.exists():
            try:
                all_cache = json.loads(WEATHER_CACHE_FILE.read_text(encoding="utf-8"))
            except Exception:
                all_cache = {}
        all_cache[location] = entry
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        WEATHER_CACHE_FILE.write_text(json.dumps(all_cache, indent=2), encoding="utf-8")
        return entry
    except Exception as exc:
        if cached:
            out = dict(cached)
            out["offline"] = True
            out["error"] = "Offline — showing last known reading"
            return out
        return {
            "location": location,
            "temp_c": None,
            "humidity": None,
            "wind_kmh": None,
            "condition": "Unavailable offline",
            "updated": "",
            "offline": True,
            "error": "No internet connection and no saved reading yet",
        }


def human_rate(bps: float) -> str:
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.1f} MB/s"


def is_battery_present() -> bool:
    return read_battery_info() is not None
