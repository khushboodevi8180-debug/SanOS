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
    """Inspect real host hardware to choose an appropriate animation profile."""
    ram_gb = 4.0
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                ram_gb = round(kb / (1024 * 1024), 2)
                break
    except Exception:
        pass

    cpus = os.cpu_count() or 2
    dri_nodes = sorted(str(p) for p in Path("/dev/dri").glob("renderD*")) if Path("/dev/dri").exists() else []
    has_gpu_accel = len(dri_nodes) > 0

    if ram_gb <= 2.5 or (cpus <= 2 and not has_gpu_accel):
        tier = "light"
        reason = f"Low-end profile ({ram_gb:.1f} GB RAM, {cpus} CPU, GPU accel: {'yes' if has_gpu_accel else 'no'})"
    elif ram_gb >= 6.0 and has_gpu_accel:
        tier = "full"
        reason = f"Full GPU-accelerated profile ({ram_gb:.1f} GB RAM, {cpus} CPU, {len(dri_nodes)} DRI node)"
    else:
        tier = "standard"
        reason = f"Balanced profile ({ram_gb:.1f} GB RAM, {cpus} CPU, GPU accel: {'yes' if has_gpu_accel else 'no'})"

    return {
        "tier": tier,
        "ram_gb": ram_gb,
        "cpus": cpus,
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
