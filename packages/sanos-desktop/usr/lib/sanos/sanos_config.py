#!/usr/bin/env python3
"""Shared configuration, theming, and system helpers for SanOS."""

import json
import os
import shutil
import subprocess
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "sanos"
CONFIG_FILE = CONFIG_DIR / "settings.json"
NOTIF_HISTORY_FILE = CONFIG_DIR / "notifications.json"
STATE_DIR = Path.home() / ".local" / "state" / "sanos"

DEFAULTS = {
    "theme": "dark",  # "dark" | "light" | "auto"
    "desktop_layout": "macos",  # "macos" (default) | "classic" (recovery fallback)
    "accent": "#3b82f6",
    "wallpaper": "/usr/share/backgrounds/sanos/sanos-dark.png",
    "dynamic_wallpaper": False,
    "dynamic_wallpaper_minutes": 15,
    "night_light": False,
    "performance_mode": "balanced",  # "power-saver" | "balanced" | "performance"
    "reduced_effects": False,
    "reduced_motion": False,
    "animation_level": "normal",  # "off" | "reduced" | "normal" | "smooth"
    "animation_quality": "auto",  # "auto" | "full" | "light" | "off"
    "animations": True,
    "macos_animations": True,
    "animation_speed": 1.0,
    "blur_intensity": 4,
    "boot_animation": True,
    "shutdown_animation": True,
    "dock_magnification": True,
    "dock_position": "bottom",  # "bottom" | "left" | "right"
    "dock_size": 44,  # 32..68 px
    "dock_spacing": 6,  # 2..14 px
    "dock_autohide": False,
    "transparency": True,
    "top_panel": True,
    "taskbar_height": 48,
    "taskbar_align": "center",  # "center" | "left"
    "clock_24h": False,
    "show_desktop_icons": True,
    "widgets_visible": True,
    "cinematic_welcome": True,
    "sounds_enabled": True,
    "startup_sound_enabled": True,
    "startup_sound_volume": 70,  # 0..100
    "startup_sound_choice": "startup",  # "startup" | "startup-aurora" | "startup-minimal" | "startup-warm" | "custom"
    "startup_sound_custom_path": "",
    "font_scale": 1.0,
    "display_scale": 1.0,
    "high_contrast": False,
    "cursor_size": 24,
    "keyboard_nav": True,
    "visual_alert": False,
    "favorite_apps": [],
    "recent_apps": [],
    "pinned_apps": [
        "firefox-esr.desktop",
        "sanos-files.desktop",
        "sanos-store.desktop",
        "sanos-settings.desktop",
        "xfce4-terminal.desktop",
        "galculator.desktop",
        "sanos-screenshot.desktop",
    ],
    "lock_timeout_min": 10,
}

STARTUP_SOUNDS = [
    ("startup", "SanOS Horizon (Default)"),
    ("startup-aurora", "Aurora Glass"),
    ("startup-minimal", "Minimal Chime"),
    ("startup-warm", "Warm Ambient"),
]


def compute_dock_metrics(screen_w: int, screen_h: int, cfg: dict | None = None) -> dict:
    """Compute proportional Dock & Menu Bar dimensions across 800x600 .. 1920x1080+."""
    if cfg is None:
        cfg = load_config()
    base = max(32, min(68, int(cfg.get("dock_size", 44) or 44)))
    spacing = max(2, min(14, int(cfg.get("dock_spacing", 6) or 6)))
    # Scale gently for small VM resolutions (800x600 / 1024x768)
    min_dim = min(max(600, screen_w), max(480, screen_h))
    if min_dim <= 620:
        scale = 0.78
    elif min_dim <= 780:
        scale = 0.90
    elif screen_w >= 1920:
        scale = 1.08
    else:
        scale = 1.0
    icon_size = max(28, min(68, int(round(base * scale))))
    dock_pad = max(4, int(round(6 * scale)))
    bar_h = 26 if min_dim <= 620 else 28
    pos = str(cfg.get("dock_position", "bottom")).lower()
    if pos not in ("bottom", "left", "right"):
        pos = "bottom"
    return {
        "icon_size": icon_size,
        "spacing": max(2, int(round(spacing * scale))),
        "padding": dock_pad,
        "bar_height": bar_h,
        "position": pos,
        "scale": scale,
    }


def resolve_theme(cfg: dict | None = None) -> str:
    """Resolve 'dark' | 'light' | 'auto' to active theme ('dark' or 'light')."""
    if cfg is None:
        cfg = load_config()
    t = str(cfg.get("theme", "dark")).lower()
    if t == "auto":
        import datetime
        hour = datetime.datetime.now().hour
        return "light" if 7 <= hour < 19 else "dark"
    return "light" if t == "light" else "dark"

WALLPAPERS = [
    ("SanOS Dark Bloom", "/usr/share/backgrounds/sanos/sanos-dark.png"),
    ("SanOS Light Bloom", "/usr/share/backgrounds/sanos/sanos-light.png"),
    ("SanOS Aurora", "/usr/share/backgrounds/sanos/sanos-aurora.png"),
    ("SanOS Minimal (Low RAM)", "/usr/share/backgrounds/sanos/sanos-minimal.png"),
]

ACCENT_COLORS = [
    ("Ocean Blue", "#3b82f6"),
    ("Fluent Cobalt", "#0067c0"),
    ("Teal Cyan", "#06b6d4"),
    ("Emerald", "#10b981"),
    ("Indigo", "#6366f1"),
    ("Rose", "#f43f5e"),
]


def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg.update(data)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_FILE)
    sync_gtk_settings(cfg)


def sync_gtk_settings(cfg: dict) -> None:
    eff_theme = resolve_theme(cfg)
    theme_name = "SanOS-Dark" if eff_theme == "dark" else "SanOS-Light"
    icon_name = "Papirus-Dark" if eff_theme == "dark" else "Papirus-Light"
    prefer_dark = 1 if eff_theme == "dark" else 0
    anim = 1 if (
        cfg.get("animations", True)
        and not cfg.get("reduced_effects", False)
        and not cfg.get("reduced_motion", False)
        and cfg.get("animation_quality", "auto") != "off"
        and str(cfg.get("animation_level", "normal")).lower() != "off"
    ) else 0

    gtk3_dir = Path.home() / ".config" / "gtk-3.0"
    gtk3_dir.mkdir(parents=True, exist_ok=True)
    ini = (
        "[Settings]\n"
        f"gtk-theme-name={theme_name}\n"
        f"gtk-icon-theme-name={icon_name}\n"
        "gtk-font-name=Inter 10\n"
        f"gtk-application-prefer-dark-theme={prefer_dark}\n"
        f"gtk-enable-animations={anim}\n"
        "gtk-decoration-layout=close,minimize,maximize:menu\n"
    )
    (gtk3_dir / "settings.ini").write_text(ini, encoding="utf-8")

    # Notify running sanos-shell to reload live
    pid_file = STATE_DIR / "shell.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text().strip())
            os.kill(pid, 10)  # SIGUSR1
        except Exception:
            pass


def apply_gtk_theme(cfg: dict | None = None):
    """Apply SanOS Fluent CSS provider to the current GTK3 process."""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, Gdk

    if cfg is None:
        cfg = load_config()
    theme = resolve_theme(cfg)
    accent = cfg.get("accent", "#3b82f6")
    theme_dir = "SanOS-Dark" if theme == "dark" else "SanOS-Light"
    css_path = Path(f"/usr/share/themes/{theme_dir}/gtk-3.0/gtk.css")

    screen = Gdk.Screen.get_default()
    if screen is None:
        return

    provider = Gtk.CssProvider()
    if css_path.exists():
        raw = css_path.read_text(encoding="utf-8")
        # Override accent dynamically
        raw += f"\n@define-color sanos_accent {accent};\n"
        if cfg.get("reduced_effects") or not cfg.get("transparency", True):
            raw += (
                "\n.sanos-taskbar { background-color: "
                + ("#1c1c1c" if theme == "dark" else "#f3f3f3")
                + "; }\n"
                ".sanos-start-panel { background-color: "
                + ("#242424" if theme == "dark" else "#f9f9f9")
                + "; }\n"
            )
        if cfg.get("reduced_motion") or cfg.get("reduced_effects") or cfg.get("animation_quality") == "off":
            raw += "\n* { transition-duration: 0ms; animation-duration: 0ms; }\n"
        if cfg.get("high_contrast"):
            raw += (
                "\n* { border-color: #ffffff; }\n"
                if theme == "dark"
                else "\n* { border-color: #000000; }\n"
            )
        try:
            provider.load_from_data(raw.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
        except Exception:
            pass

    settings = Gtk.Settings.get_default()
    if settings:
        settings.set_property("gtk-application-prefer-dark-theme", theme == "dark")
        settings.set_property(
            "gtk-enable-animations",
            bool(cfg.get("animations", True) and not cfg.get("reduced_effects", False)),
        )


def is_wayland() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "wayland"


def is_live_session() -> bool:
    if Path("/run/live/medium").exists():
        return True
    try:
        cmdline = Path("/proc/cmdline").read_text(encoding="utf-8")
        return "boot=live" in cmdline
    except Exception:
        return False


def validate_audio_file(path: str | Path) -> tuple[bool, str]:
    """Validate WAV (RIFF/WAVE) or OGG (OggS) header to reject corrupt or unsupported files."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        return False, "File does not exist."
    try:
        size = p.stat().st_size
        if size < 16:
            return False, "File is too small to be a valid audio file."
        if size > 25 * 1024 * 1024:
            return False, "Custom startup audio must be under 25 MB."
        hdr = p.read_bytes()[:12]
    except Exception as exc:
        return False, f"Cannot read file: {exc}"
    if hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE":
        return True, "Valid WAV audio"
    if hdr[:4] == b"OggS":
        return True, "Valid OGG audio"
    return False, "Unsupported or corrupted format. Choose a valid .wav or .ogg file."


def is_system_muted() -> bool:
    """Best-effort real audio mute check via PipeWire (wpctl) or PulseAudio (pactl)."""
    if shutil.which("wpctl"):
        try:
            r = subprocess.run(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                capture_output=True, text=True, timeout=2,
            )
            if r.returncode == 0 and "[MUTED]" in r.stdout:
                return True
        except Exception:
            pass
    if shutil.which("pactl"):
        try:
            r = subprocess.run(
                ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                capture_output=True, text=True, timeout=2,
            )
            if r.returncode == 0 and "yes" in r.stdout.lower():
                return True
        except Exception:
            pass
    return False


def resolve_startup_sound_path(cfg: dict | None = None) -> Path | None:
    """Return active startup audio file path, falling back cleanly if custom file is missing."""
    if cfg is None:
        cfg = load_config()
    choice = str(cfg.get("startup_sound_choice", "startup") or "startup")
    if choice == "custom":
        cp = str(cfg.get("startup_sound_custom_path", "") or "")
        if cp and validate_audio_file(cp)[0]:
            return Path(cp)
    valid_ids = {k for k, _ in STARTUP_SOUNDS}
    base = choice if choice in valid_ids else "startup"
    wav = Path(f"/usr/share/sounds/sanos/{base}.wav")
    if wav.exists():
        return wav
    default_wav = Path("/usr/share/sounds/sanos/startup.wav")
    return default_wav if default_wav.exists() else None


def play_startup_sound(force_preview: bool = False, volume_override: int | None = None) -> bool:
    """Play the configured SanOS startup chime honoring enabled, volume, mute & once-per-session guard."""
    cfg = load_config()
    if not force_preview:
        if not cfg.get("sounds_enabled", True) or not cfg.get("startup_sound_enabled", True):
            return False
        if is_system_muted():
            return False
        rt_dir = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/sanos-{os.getuid()}"))
        try:
            rt_dir.mkdir(parents=True, exist_ok=True)
            marker = rt_dir / "sanos-startup-sound.played"
            if marker.exists():
                return False
            marker.write_text("played\n", encoding="utf-8")
        except Exception:
            pass
    path = resolve_startup_sound_path(cfg)
    if path is None or not validate_audio_file(path)[0]:
        return False
    vol = int(cfg.get("startup_sound_volume", 70) if volume_override is None else volume_override)
    vol = max(0, min(100, vol))
    if vol == 0:
        return False
    try:
        if shutil.which("pw-play"):
            subprocess.Popen(
                ["pw-play", f"--volume={vol / 100.0:.2f}", str(path)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        if shutil.which("paplay"):
            pa_vol = int(round((vol / 100.0) * 65536))
            subprocess.Popen(
                ["paplay", f"--volume={pa_vol}", str(path)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        if shutil.which("aplay") and path.suffix.lower() == ".wav":
            subprocess.Popen(["aplay", "-q", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception:
        return False
    return False


def play_sound(name: str) -> None:
    if name == "startup":
        play_startup_sound()
        return
    cfg = load_config()
    if not cfg.get("sounds_enabled", True) or is_system_muted():
        return
    wav = Path(f"/usr/share/sounds/sanos/{name}.wav")
    if not wav.exists():
        return
    for player in ("pw-play", "paplay", "aplay"):
        if shutil.which(player):
            try:
                subprocess.Popen(
                    [player, str(wav)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
            return


def launch_app(cmd: str) -> None:
    if not cmd:
        return
    try:
        log_file = STATE_DIR / "launch.log"
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        err_fh = open(log_file, "a", encoding="utf-8")
        p = subprocess.Popen(
            cmd,
            shell=isinstance(cmd, str),
            stdout=subprocess.DEVNULL,
            stderr=err_fh,
            start_new_session=True,
        )
        err_fh.close()
        # Surface immediate failures (e.g. command not found) instead of silent no-op
        try:
            rc = p.wait(timeout=0.05)
            if rc != 0 and shutil.which("notify-send"):
                subprocess.Popen(
                    ["notify-send", "-u", "critical", "-i", "dialog-error", "Application Launch Failed",
                     f"Could not launch: {cmd[:80]} (exit {rc}). See ~/.local/state/sanos/launch.log."],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
        except subprocess.TimeoutExpired:
            pass
    except Exception as exc:
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            with open(STATE_DIR / "launch.log", "a", encoding="utf-8") as lf:
                lf.write(f"Launch error ({cmd}): {exc}\n")
        except Exception:
            pass
        if shutil.which("notify-send"):
            subprocess.Popen(
                ["notify-send", "-u", "critical", "-i", "dialog-error", "Application Launch Failed", str(exc)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
