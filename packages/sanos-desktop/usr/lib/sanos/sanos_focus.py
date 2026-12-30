#!/usr/bin/env python3
"""SanOS Focus Mode, Do Not Disturb, Quiet Hours & Per-App Notification Helper (Stage 6).

Strictly local state in ~/.config/sanos/focus.json — zero network calls or telemetry.
"""

from __future__ import annotations

import datetime
import json
import time
from collections import OrderedDict
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "sanos"
FOCUS_FILE = CONFIG_DIR / "focus.json"

DEFAULT_FOCUS = {
    "dnd": False,
    "focus_until": 0.0,  # Unix timestamp when focus session ends
    "quiet_enabled": False,
    "quiet_start": "22:00",
    "quiet_end": "07:00",
    "muted_apps": [],
    "group_by_app": True,
    "visual_alert": False,
}


def load_focus_state(path: Path | None = None) -> dict:
    p = path or FOCUS_FILE
    state = json.loads(json.dumps(DEFAULT_FOCUS))
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                state.update(raw)
        except Exception:
            pass
    if not isinstance(state.get("muted_apps"), list):
        state["muted_apps"] = []
    return state


def save_focus_state(state: dict, path: Path | None = None) -> None:
    p = path or FOCUS_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(p)


def _hhmm_to_min(s: str) -> int:
    try:
        hh, mm = s.strip().split(":", 1)
        return max(0, min(23, int(hh))) * 60 + max(0, min(59, int(mm)))
    except Exception:
        return 0


def is_in_quiet_hours(state: dict, now_dt: datetime.datetime | None = None) -> bool:
    if not state.get("quiet_enabled", False):
        return False
    dt = now_dt or datetime.datetime.now()
    cur = dt.hour * 60 + dt.minute
    start = _hhmm_to_min(str(state.get("quiet_start", "22:00")))
    end = _hhmm_to_min(str(state.get("quiet_end", "07:00")))
    if start == end:
        return False
    if start < end:
        return start <= cur < end
    # Wraps across midnight (e.g. 22:00 -> 07:00)
    return cur >= start or cur < end


def focus_remaining_minutes(state: dict, now_ts: float | None = None) -> int:
    now = now_ts if now_ts is not None else time.time()
    rem = float(state.get("focus_until", 0.0) or 0.0) - now
    if rem <= 0:
        return 0
    return int((rem + 59) // 60)


def is_dnd_active(state: dict | None = None, now_dt: datetime.datetime | None = None, now_ts: float | None = None) -> bool:
    st = state if state is not None else load_focus_state()
    if st.get("dnd", False):
        return True
    if focus_remaining_minutes(st, now_ts=now_ts) > 0:
        return True
    if is_in_quiet_hours(st, now_dt=now_dt):
        return True
    return False


def is_app_muted(app_name: str, state: dict | None = None) -> bool:
    st = state if state is not None else load_focus_state()
    low = (app_name or "").strip().lower()
    return any(str(a).strip().lower() == low for a in st.get("muted_apps", []))


def set_app_muted(app_name: str, muted: bool, path: Path | None = None) -> dict:
    st = load_focus_state(path)
    key = (app_name or "").strip()
    if not key:
        return st
    cur = [a for a in st.get("muted_apps", []) if str(a).strip().lower() != key.lower()]
    if muted:
        cur.append(key)
    st["muted_apps"] = cur
    save_focus_state(st, path)
    return st


def start_focus_timer(minutes: int, path: Path | None = None) -> dict:
    st = load_focus_state(path)
    mins = max(1, min(480, int(minutes)))
    st["focus_until"] = time.time() + mins * 60
    save_focus_state(st, path)
    return st


def stop_focus_timer(path: Path | None = None) -> dict:
    st = load_focus_state(path)
    st["focus_until"] = 0.0
    save_focus_state(st, path)
    return st


def group_notifications_by_app(items: list[dict]) -> list[tuple[str, list[dict]]]:
    groups: OrderedDict[str, list[dict]] = OrderedDict()
    for it in items:
        app = str(it.get("app") or "SanOS")
        groups.setdefault(app, []).append(it)
    return list(groups.items())
