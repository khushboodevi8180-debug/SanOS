#!/usr/bin/env python3
"""SanOS Editable Keyboard Shortcut Manager.

Features:
- Complete Windows 11 + macOS productivity shortcut defaults
- Persistent user customization in ~/.config/sanos/shortcuts.json
- Live keybinding conflict detection
- Safe XML generation/patching for both labwc (Wayland) and openbox (X11)
- Graceful compositor reload (labwc --reconfigure / openbox --reconfigure)
"""

import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from sanos_config import CONFIG_DIR

SHORTCUTS_FILE = CONFIG_DIR / "shortcuts.json"
LABWC_RC = Path.home() / ".config" / "labwc" / "rc.xml"
OPENBOX_RC = Path.home() / ".config" / "openbox" / "rc.xml"

DEFAULT_SHORTCUTS = [
    {"id": "show_desktop", "label": "Show Desktop", "category": "Desktop", "keys": "W-d", "action": "exec", "command": "sanos-workspacectl show-desktop"},
    {"id": "files", "label": "Open File Manager", "category": "Apps", "keys": "W-e", "action": "exec", "command": "sanos-files"},
    {"id": "settings", "label": "Open Settings", "category": "Apps", "keys": "W-i", "action": "exec", "command": "sanos-settings"},
    {"id": "lock", "label": "Lock Screen", "category": "Desktop", "keys": "W-l", "action": "exec", "command": "sanos-lock"},
    {"id": "run", "label": "Run Dialog", "category": "Desktop", "keys": "W-r", "action": "exec", "command": "sanos-run"},
    {"id": "search", "label": "Unified Search", "category": "Desktop", "keys": "W-s", "action": "exec", "command": "sanos-shell-cmd search"},
    {"id": "overview", "label": "Task & Workspace Overview", "category": "Windows", "keys": "W-Tab", "action": "exec", "command": "sanos-mission-control"},
    {"id": "next_win", "label": "Switch Applications", "category": "Windows", "keys": "A-Tab", "action": "NextWindow", "command": ""},
    {"id": "prev_win", "label": "Switch Applications (Reverse)", "category": "Windows", "keys": "A-S-Tab", "action": "PreviousWindow", "command": ""},
    {"id": "close_win", "label": "Close Active Window", "category": "Windows", "keys": "A-F4", "action": "Close", "command": ""},
    {"id": "snap_left", "label": "Snap Window Left", "category": "Windows", "keys": "W-Left", "action": "SnapLeft", "command": ""},
    {"id": "snap_right", "label": "Snap Window Right", "category": "Windows", "keys": "W-Right", "action": "SnapRight", "command": ""},
    {"id": "max_win", "label": "Maximize / Restore Window", "category": "Windows", "keys": "W-Up", "action": "ToggleMaximize", "command": ""},
    {"id": "min_win", "label": "Minimize Window", "category": "Windows", "keys": "W-Down", "action": "Iconify", "command": ""},
    {"id": "ws_left", "label": "Previous Virtual Desktop", "category": "Workspaces", "keys": "W-C-Left", "action": "DesktopLeft", "command": ""},
    {"id": "ws_right", "label": "Next Virtual Desktop", "category": "Workspaces", "keys": "W-C-Right", "action": "DesktopRight", "command": ""},
    {"id": "ws_new", "label": "Create Virtual Desktop", "category": "Workspaces", "keys": "W-C-d", "action": "exec", "command": "sanos-workspacectl add"},
    {"id": "ws_close", "label": "Close Virtual Desktop", "category": "Workspaces", "keys": "W-C-F4", "action": "exec", "command": "sanos-workspacectl remove"},
    {"id": "clipboard", "label": "Clipboard History", "category": "Productivity", "keys": "W-v", "action": "exec", "command": "sanos-clipboard"},
    {"id": "widgets", "label": "Widgets & System Panel", "category": "Productivity", "keys": "W-w", "action": "exec", "command": "sanos-widgets"},
    {"id": "shot_region", "label": "Screenshot Selection", "category": "Productivity", "keys": "W-S-s", "action": "exec", "command": "sanos-screenshot --region"},
    {"id": "shot_full", "label": "Save Full Screenshot", "category": "Productivity", "keys": "W-Print", "action": "exec", "command": "sanos-screenshot --full"},
    {"id": "shot_ui", "label": "Screenshot Utility", "category": "Productivity", "keys": "Print", "action": "exec", "command": "sanos-screenshot"},
    {"id": "app_store", "label": "Open App Store", "category": "Apps", "keys": "W-a", "action": "exec", "command": "sanos-store"},
    {"id": "terminal", "label": "Developer Terminal (Optional)", "category": "Apps", "keys": "W-Return", "action": "exec", "command": "xfce4-terminal"},
]


def load_shortcuts() -> list[dict]:
    overrides: dict[str, str] = {}
    if SHORTCUTS_FILE.exists():
        try:
            data = json.loads(SHORTCUTS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                overrides = {str(k): str(v) for k, v in data.items()}
        except Exception:
            pass
    out = []
    for item in DEFAULT_SHORTCUTS:
        row = dict(item)
        if row["id"] in overrides and overrides[row["id"]].strip():
            row["keys"] = overrides[row["id"]].strip()
        out.append(row)
    return out


def save_shortcut(shortcut_id: str, new_keys: str) -> tuple[bool, str]:
    keys = new_keys.strip()
    if not keys:
        return False, "Shortcut key combination cannot be empty."
    items = load_shortcuts()
    target = next((x for x in items if x["id"] == shortcut_id), None)
    if not target:
        return False, f"Unknown shortcut ID: {shortcut_id}"
    conflict = next((x for x in items if x["id"] != shortcut_id and x["keys"].lower() == keys.lower()), None)
    if conflict:
        return False, f"Conflict: '{keys}' is already assigned to '{conflict['label']}'."

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    overrides: dict[str, str] = {}
    if SHORTCUTS_FILE.exists():
        try:
            data = json.loads(SHORTCUTS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                overrides = data
        except Exception:
            pass
    overrides[shortcut_id] = keys
    tmp = SHORTCUTS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(overrides, indent=2), encoding="utf-8")
    tmp.replace(SHORTCUTS_FILE)
    return True, f"Updated '{target['label']}' to {format_key_display(keys)}."


def reset_shortcuts() -> None:
    if SHORTCUTS_FILE.exists():
        SHORTCUTS_FILE.unlink(missing_ok=True)


def find_conflicts(shortcuts: list[dict] | None = None) -> list[tuple[str, str, str]]:
    items = shortcuts if shortcuts is not None else load_shortcuts()
    seen: dict[str, str] = {}
    conflicts: list[tuple[str, str, str]] = []
    for it in items:
        k = it["keys"].lower()
        if k in seen:
            conflicts.append((it["keys"], seen[k], it["label"]))
        else:
            seen[k] = it["label"]
    return conflicts


def format_key_display(keys: str) -> str:
    """Convert labwc/openbox key spec (W-C-Left) into readable Windows-style label (Win+Ctrl+Left)."""
    parts = keys.split("-")
    map_tok = {"W": "Win", "C": "Ctrl", "A": "Alt", "S": "Shift", "Return": "Enter", "Print": "PrtSc"}
    return "+".join(map_tok.get(p, p.upper() if len(p) == 1 else p) for p in parts)


def _xml_escape(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def render_labwc_keyboard_xml(shortcuts: list[dict] | None = None) -> str:
    items = shortcuts if shortcuts is not None else load_shortcuts()
    lines = ["  <keyboard>", "    <default/>"]
    for it in items:
        k = _xml_escape(it["keys"])
        act = it["action"]
        if act == "exec":
            cmd = _xml_escape(it["command"])
            lines.append(f'    <keybind key="{k}"><action name="Execute" command="{cmd}"/></keybind>')
        elif act == "SnapLeft":
            lines.append(f'    <keybind key="{k}"><action name="SnapToEdge" direction="left"/></keybind>')
        elif act == "SnapRight":
            lines.append(f'    <keybind key="{k}"><action name="SnapToEdge" direction="right"/></keybind>')
        elif act == "DesktopLeft":
            lines.append(f'    <keybind key="{k}"><action name="GoToDesktop" to="left"/></keybind>')
        elif act == "DesktopRight":
            lines.append(f'    <keybind key="{k}"><action name="GoToDesktop" to="right"/></keybind>')
        else:
            lines.append(f'    <keybind key="{k}"><action name="{act}"/></keybind>')
    for n in (1, 2, 3, 4):
        lines.append(f'    <keybind key="W-{n}"><action name="GoToDesktop" to="{n}"/></keybind>')
    lines.append("  </keyboard>")
    return "\n".join(lines)


def render_openbox_keyboard_xml(shortcuts: list[dict] | None = None) -> str:
    items = shortcuts if shortcuts is not None else load_shortcuts()
    lines = ["  <keyboard>"]
    for it in items:
        k = _xml_escape(it["keys"])
        act = it["action"]
        if act == "exec":
            cmd = _xml_escape(it["command"])
            lines.append(f'    <keybind key="{k}"><action name="Execute"><command>{cmd}</command></action></keybind>')
        elif act == "SnapLeft":
            lines.append(f'    <keybind key="{k}"><action name="MoveResizeTo"><x>0</x><y>28</y><width>50%</width><height>95%</height></action></keybind>')
        elif act == "SnapRight":
            lines.append(f'    <keybind key="{k}"><action name="MoveResizeTo"><x>-0</x><y>28</y><width>50%</width><height>95%</height></action></keybind>')
        elif act == "DesktopLeft":
            lines.append(f'    <keybind key="{k}"><action name="GoToDesktop"><to>left</to></action></keybind>')
        elif act == "DesktopRight":
            lines.append(f'    <keybind key="{k}"><action name="GoToDesktop"><to>right</to></action></keybind>')
        else:
            lines.append(f'    <keybind key="{k}"><action name="{act}"/></keybind>')
    for n in (1, 2, 3, 4):
        lines.append(f'    <keybind key="W-{n}"><action name="GoToDesktop"><to>{n}</to></action></keybind>')
    lines.append("  </keyboard>")
    return "\n".join(lines)


def apply_shortcuts_to_compositors(labwc_path: Path = LABWC_RC, openbox_path: Path = OPENBOX_RC) -> tuple[bool, str]:
    """Patch <keyboard> section in labwc & openbox rc.xml and reload running compositor."""
    import re
    shortcuts = load_shortcuts()
    updated = []
    for path, renderer in (
        (labwc_path, render_labwc_keyboard_xml),
        (openbox_path, render_openbox_keyboard_xml),
    ):
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8")
        new_kb = renderer(shortcuts)
        patched, count = re.subn(r"\s*<keyboard>.*?</keyboard>", "\n" + new_kb, raw, count=1, flags=re.DOTALL)
        if count:
            # Validate XML before writing
            ET.fromstring(patched)
            path.write_text(patched, encoding="utf-8")
            updated.append(path.name)

    if shutil.which("labwc") and os.environ.get("WAYLAND_DISPLAY"):
        subprocess.run(["labwc", "--reconfigure"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("openbox") and os.environ.get("DISPLAY"):
        subprocess.run(["openbox", "--reconfigure"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, f"Applied shortcuts ({', '.join(updated) or 'saved for next login'})."
