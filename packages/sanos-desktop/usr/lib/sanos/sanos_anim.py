#!/usr/bin/env python3
"""SanOS Animation Engine — macOS-inspired fluid, restrained motion system.

Features:
- Automatic hardware capability detection (RAM, CPU cores, /dev/dri GPU render node)
- Respects explicit Reduce Motion setting and Power Saver mode
- Critically damped / ease-out cubic & quintic curves (no cartoon bounce)
- Reusable GTK3 helpers for window open/close, popups, notifications, and dock magnification
"""

import os
from pathlib import Path

from sanos_config import load_config


def detect_hardware_tier() -> dict:
    """Inspect real host hardware (RAM, CPU cores/model, GPU driver, DRI node) to choose a profile."""
    ram_gb = 4.0
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                ram_gb = round(kb / (1024 * 1024), 2)
                break
    except Exception:
        pass

    cpu_model = ""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except Exception:
        pass

    gpu_driver = "unknown"
    try:
        for drv in sorted(Path("/sys/class/drm").glob("card*/device/driver")):
            if drv.is_symlink():
                gpu_driver = drv.resolve().name
                break
    except Exception:
        pass

    cpus = os.cpu_count() or 2
    dri_nodes = sorted(str(p) for p in Path("/dev/dri").glob("renderD*")) if Path("/dev/dri").exists() else []
    has_gpu_accel = len(dri_nodes) > 0 and gpu_driver not in ("bochs-drm", "qxl", "vmwgfx")
    low_cpu_tokens = ("amd a4", "amd a6", "amd e1", "amd e2", "amd c-", "athlon", "celeron", "atom", "pentium", "qemu", "virtual")
    is_legacy_apu = any(tok in cpu_model.lower() for tok in low_cpu_tokens)

    if ram_gb <= 2.5 or (cpus <= 2 and not has_gpu_accel) or is_legacy_apu:
        tier = "light"
        reason = f"Low-end/AMD A6-class profile ({ram_gb:.1f} GB RAM, {cpus} CPU, {cpu_model or 'unknown'}, driver={gpu_driver}, GPU accel={'yes' if has_gpu_accel else 'no'})"
    elif ram_gb >= 6.0 and has_gpu_accel:
        tier = "full"
        reason = f"Full GPU-accelerated profile ({ram_gb:.1f} GB RAM, {cpus} CPU, driver={gpu_driver}, {len(dri_nodes)} DRI node)"
    else:
        tier = "standard"
        reason = f"Balanced profile ({ram_gb:.1f} GB RAM, {cpus} CPU, driver={gpu_driver}, GPU accel={'yes' if has_gpu_accel else 'no'})"

    return {
        "tier": tier,
        "ram_gb": ram_gb,
        "cpus": cpus,
        "cpu_model": cpu_model,
        "gpu_driver": gpu_driver,
        "is_legacy_apu": is_legacy_apu,
        "has_gpu_accel": has_gpu_accel,
        "dri_nodes": dri_nodes,
        "reason": reason,
    }


def effective_profile(cfg: dict | None = None) -> dict:
    """Resolve effective motion parameters from user config + hardware tier."""
    if cfg is None:
        cfg = load_config()
    hw = detect_hardware_tier()

    reduced_motion = bool(cfg.get("reduced_motion", False)) or bool(cfg.get("reduced_effects", False))
    power_mode = cfg.get("performance_mode", "balanced")
    requested = cfg.get("animation_quality", "auto")  # auto | full | light | off
    level = str(cfg.get("animation_level", "")).lower()  # "" | off | reduced | normal | smooth
    if level == "off":
        requested = "off"
    elif level == "reduced":
        requested = "light"
    elif level == "normal":
        requested = "standard" if requested == "auto" else requested
    elif level == "smooth":
        requested = "full"

    if reduced_motion or power_mode == "power-saver" or requested == "off" or not cfg.get("animations", True):
        return {
            "mode": "off",
            "enabled": False,
            "duration_ms": 0,
            "frame_ms": 16,
            "animation_speed": 1.0,
            "dock_mag": False,
            "blur": False,
            "blur_intensity": 0,
            "picom_profile": "off",
            "hw": hw,
        }

    speed = max(0.5, min(1.5, float(cfg.get("animation_speed", 1.0) or 1.0)))
    blur_int = max(0, min(10, int(cfg.get("blur_intensity", 4) or 0)))

    tier = hw["tier"] if requested == "auto" else requested
    if tier == "light":
        return {
            "mode": "light",
            "enabled": True,
            "duration_ms": int(110 / speed),
            "frame_ms": 16,
            "animation_speed": speed,
            "dock_mag": False,
            "blur": False,
            "blur_intensity": 0,
            "picom_profile": "lite",
            "hw": hw,
        }
    if tier == "full":
        return {
            "mode": "full",
            "enabled": True,
            "duration_ms": int(200 / speed),
            "frame_ms": 16,
            "animation_speed": speed,
            "dock_mag": bool(cfg.get("dock_magnification", True)),
            "blur": hw["has_gpu_accel"] and bool(cfg.get("transparency", True)) and blur_int > 0,
            "blur_intensity": blur_int,
            "picom_profile": "full",
            "hw": hw,
        }
    return {
        "mode": "standard",
        "enabled": True,
        "duration_ms": int(160 / speed),
        "frame_ms": 16,
        "animation_speed": speed,
        "dock_mag": bool(cfg.get("dock_magnification", True)),
        "blur": False,
        "blur_intensity": 0,
        "picom_profile": "lite",
        "hw": hw,
    }


def ease_out_quint(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 5


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def fade_in_window(win, cfg: dict | None = None, duration_ms: int | None = None) -> None:
    """Smooth ease-out reveal for windows, flyouts, notifications, and Mission Control."""
    from gi.repository import GLib

    prof = effective_profile(cfg)
    if not prof["enabled"]:
        win.show_all()
        return

    dur = duration_ms if duration_ms is not None else prof["duration_ms"]
    steps = max(2, dur // prof["frame_ms"])
    try:
        win.set_opacity(0.0)
    except Exception:
        win.show_all()
        return
    win.show_all()
    state = {"n": 0}

    def _tick():
        state["n"] += 1
        eased = ease_out_cubic(state["n"] / steps)
        try:
            win.set_opacity(min(1.0, eased))
        except Exception:
            return False
        return state["n"] < steps

    GLib.timeout_add(prof["frame_ms"], _tick)


def fade_out_window(win, cfg: dict | None = None, on_done=None) -> None:
    """Smooth fade dismiss for popups, notifications, and overlays."""
    from gi.repository import GLib

    prof = effective_profile(cfg)
    if not prof["enabled"]:
        try:
            win.destroy()
        except Exception:
            pass
        if on_done:
            on_done()
        return

    steps = max(2, min(8, prof["duration_ms"] // (prof["frame_ms"] * 2)))
    state = {"n": 0}

    def _tick():
        state["n"] += 1
        rem = 1.0 - ease_out_cubic(state["n"] / steps)
        try:
            win.set_opacity(max(0.0, rem))
        except Exception:
            return False
        if state["n"] >= steps:
            try:
                win.destroy()
            except Exception:
                pass
            if on_done:
                on_done()
            return False
        return True

    GLib.timeout_add(prof["frame_ms"], _tick)


def dock_icon_targets(active_idx: int, total: int, cfg: dict | None = None, base_size: int = 24) -> list[tuple[int, int]]:
    """Compute restrained commercial dock (pixel_size, lift_px) pairs for each icon."""
    prof = effective_profile(cfg)
    base = max(20, int(base_size))
    if not prof["dock_mag"] or active_idx < 0:
        return [(base, 0) for _ in range(total)]
    is_full = prof["mode"] == "full"
    b0 = int(round(base * (1.25 if is_full else 1.18)))
    b1 = int(round(base * (1.13 if is_full else 1.09)))
    b2 = int(round(base * 1.04))
    out = []
    for i in range(total):
        dist = abs(i - active_idx)
        if dist == 0:
            out.append((b0, 6 if is_full else 4))
        elif dist == 1:
            out.append((b1, 3 if is_full else 2))
        elif dist == 2 and is_full:
            out.append((b2, 1))
        else:
            out.append((base, 0))
    return out


def animate_dock_magnification(entries: list, active_idx: int, cfg: dict | None = None, base_size: int = 24) -> None:
    targets = dock_icon_targets(active_idx, len(entries), cfg, base_size=base_size)
    for (btn, img, _name), (size, lift) in zip(entries, targets):
        img.set_pixel_size(size)
        btn.set_margin_bottom(lift)


def animate_launch_feedback(btn, cfg: dict | None, on_launch) -> None:
    """Restrained 2-step launch pulse (max 3px lift, zero cartoon bounce)."""
    from gi.repository import GLib

    prof = effective_profile(cfg)
    if not prof["enabled"] or prof["mode"] == "light":
        on_launch()
        return

    ctx = btn.get_style_context()
    ctx.add_class("sanos-launch-active")
    steps = [3, 1, 0]
    state = {"i": 0}

    def _tick():
        i = state["i"]
        if i < len(steps):
            btn.set_margin_bottom(steps[i])
            state["i"] += 1
            return True
        ctx.remove_class("sanos-launch-active")
        on_launch()
        return False

    GLib.timeout_add(36, _tick)


def animate_minimize_window(win, dock_pos: str = "bottom", cfg: dict | None = None, on_done=None) -> None:
    """Restrained macOS-inspired minimize transition gliding toward the Dock edge."""
    from gi.repository import GLib

    prof = effective_profile(cfg)
    if not prof["enabled"] or prof["mode"] == "light":
        try:
            win.iconify()
        except Exception:
            pass
        if on_done:
            on_done()
        return

    try:
        ox, oy = win.get_position()
        w, h = win.get_size()
        disp = win.get_display()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        geo = mon.get_geometry() if mon else None
        if geo:
            if dock_pos == "left":
                tx, ty = geo.x + 12, geo.y + geo.height // 2
            elif dock_pos == "right":
                tx, ty = geo.x + geo.width - 12, geo.y + geo.height // 2
            else:
                tx, ty = geo.x + geo.width // 2 - w // 4, geo.y + geo.height - 24
        else:
            tx, ty = ox, oy + 80
    except Exception:
        try:
            win.iconify()
        except Exception:
            pass
        if on_done:
            on_done()
        return

    steps = max(4, min(10, prof["duration_ms"] // prof["frame_ms"]))
    state = {"n": 0}

    def _tick():
        state["n"] += 1
        t = ease_out_cubic(state["n"] / steps)
        try:
            win.set_opacity(max(0.05, 1.0 - t * 0.88))
            win.move(int(ox + (tx - ox) * t * 0.35), int(oy + (ty - oy) * t * 0.35))
        except Exception:
            return False
        if state["n"] >= steps:
            try:
                win.iconify()
                win.set_opacity(1.0)
                win.move(ox, oy)
            except Exception:
                pass
            if on_done:
                on_done()
            return False
        return True

    GLib.timeout_add(prof["frame_ms"], _tick)


def animate_restore_window(win, cfg: dict | None = None, on_done=None) -> None:
    """Smooth ease-out restore transition from the Dock (instant under Reduce Motion / light)."""
    from gi.repository import GLib

    try:
        win.deiconify()
        win.present()
    except Exception:
        pass
    prof = effective_profile(cfg)
    if not prof["enabled"] or prof["mode"] == "light":
        if on_done:
            on_done()
        return
    steps = max(3, min(8, prof["duration_ms"] // prof["frame_ms"]))
    try:
        win.set_opacity(0.15)
    except Exception:
        if on_done:
            on_done()
        return
    state = {"n": 0}

    def _tick():
        state["n"] += 1
        t = ease_out_cubic(state["n"] / steps)
        try:
            win.set_opacity(min(1.0, 0.15 + 0.85 * t))
        except Exception:
            return False
        if state["n"] >= steps:
            if on_done:
                on_done()
            return False
        return True

    GLib.timeout_add(prof["frame_ms"], _tick)

