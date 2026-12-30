#!/usr/bin/env python3
"""SanOS Intelligent Update Center Backend (Stage 6).

Non-root backend providing real APT/Flatpak update discovery, categorization
(system / security / application), repository GPG & HTTPS security auditing,
pre-update recovery point creation (honest package-state vs real snapshot),
update history parsing from /var/log/dpkg.log, configurable schedules,
error remediation, and diagnostic log export.

All privileged transactions run strictly via pkexec — never run the GUI as root.
"""

from __future__ import annotations

import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "sanos"
STATE_DIR = Path.home() / ".local" / "state" / "sanos"
UPDATE_PREFS_FILE = CONFIG_DIR / "updates.json"
UPDATE_HISTORY_FILE = STATE_DIR / "update-history.json"
UPDATE_STATE_FILE = STATE_DIR / "update-state.json"
RECOVERY_DIR = STATE_DIR / "recovery-points"
NOTIF_HISTORY_FILE = CONFIG_DIR / "notifications.json"

SYSTEM_PREFIXES = (
    "linux-", "systemd", "libc6", "libc-", "libstdc++", "glibc", "grub",
    "initramfs", "dbus", "udev", "openssl", "ca-certificates", "apt", "dpkg",
    "network-manager", "pipewire", "wireplumber", "mesa-", "libdrm", "libgl",
    "libwayland", "labwc", "openbox", "lightdm", "plymouth", "sudo", "polkit",
    "sanos-desktop", "sanos-branding", "sanos-installer", "sanos-settings",
    "sanos-meta", "sanos-centres", "zram", "firmware-", "kmod", "coreutils",
)

DEFAULT_PREFS = {
    "schedule": "weekly",  # daily | weekly | manual
    "notify": True,
    "auto_download": False,
    "auto_security": False,  # Never auto-reboots!
    "notify_categories": {
        "available": True,
        "download_done": True,
        "installed": True,
        "reboot_required": True,
        "failed": True,
        "security": True,
    },
}


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def load_update_prefs() -> dict:
    prefs = json.loads(json.dumps(DEFAULT_PREFS))
    if UPDATE_PREFS_FILE.exists():
        try:
            data = json.loads(UPDATE_PREFS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cats = prefs["notify_categories"]
                if isinstance(data.get("notify_categories"), dict):
                    cats.update(data["notify_categories"])
                prefs.update(data)
                prefs["notify_categories"] = cats
        except Exception:
            pass
    return prefs


def save_update_prefs(prefs: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UPDATE_PREFS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    tmp.replace(UPDATE_PREFS_FILE)


def load_update_state() -> dict:
    if UPDATE_STATE_FILE.exists():
        try:
            d = json.loads(UPDATE_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {"last_check": None, "latest_release": None, "status": "Idle"}


def save_update_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UPDATE_STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(UPDATE_STATE_FILE)


def human_bytes(n: int) -> str:
    val = float(max(0, n))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{int(val)} B" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{int(n)} B"


def get_system_version() -> dict:
    os_name = "SanOS"
    os_ver = "1.7"
    codename = "trixie"
    os_rel = Path("/etc/os-release")
    if os_rel.exists():
        txt = os_rel.read_text(encoding="utf-8", errors="ignore")
        for line in txt.splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip().strip('"')
            elif line.startswith("VERSION_ID="):
                os_ver = line.split("=", 1)[1].strip().strip('"')
            elif line.startswith("VERSION_CODENAME="):
                codename = line.split("=", 1)[1].strip().strip('"')
    sanos_build = "dev"
    if shutil.which("dpkg-query"):
        try:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${Version}", "sanos-desktop"],
                capture_output=True, text=True, timeout=4,
            )
            if r.returncode == 0 and r.stdout.strip():
                sanos_build = r.stdout.strip()
        except Exception:
            pass
    usage = shutil.disk_usage("/")
    reboot_required = Path("/var/run/reboot-required").exists()
    reboot_pkgs = []
    rp = Path("/var/run/reboot-required.pkgs")
    if rp.exists():
        try:
            reboot_pkgs = [x.strip() for x in rp.read_text(errors="ignore").splitlines() if x.strip()]
        except Exception:
            pass
    return {
        "os_name": os_name,
        "os_version": os_ver,
        "codename": codename,
        "sanos_build": sanos_build,
        "kernel": platform.release(),
        "arch": platform.machine(),
        "disk_free_bytes": usage.free,
        "disk_total_bytes": usage.total,
        "reboot_required": reboot_required,
        "reboot_packages": reboot_pkgs,
    }


def classify_package(name: str, suite: str = "", origin: str = "") -> str:
    """Classify an update into 'security', 'system', or 'application'."""
    low_name = name.lower()
    low_meta = f"{suite} {origin}".lower()
    if "security" in low_meta or "-security" in low_name:
        return "security"
    if any(low_name.startswith(pref) for pref in SYSTEM_PREFIXES):
        return "system"
    return "application"


def parse_apt_upgradable(output: str) -> list[dict]:
    """Parse output of `apt list --upgradable` into structured update items."""
    items = []
    # Example: openssl/stable-security 3.0.15-1~deb12u1 amd64 [upgradable from: 3.0.14-1~deb12u2]
    pat = re.compile(
        r"^(?P<name>[^/\s]+)/(?P<suite>\S+)\s+(?P<new>\S+)\s+(?P<arch>\S+)\s+\[upgradable from:\s*(?P<old>[^\]]+)\]"
    )
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("Listing"):
            continue
        m = pat.match(line)
        if not m:
            continue
        name = m.group("name")
        suite = m.group("suite")
        items.append({
            "name": name,
            "suite": suite,
            "old_version": m.group("old").strip(),
            "new_version": m.group("new").strip(),
            "arch": m.group("arch").strip(),
            "category": classify_package(name, suite),
            "source": "apt",
            "download_bytes": 0,
        })
    return items


def parse_apt_print_uris_size(output: str) -> tuple[int, dict[str, int]]:
    """Parse `apt-get --print-uris upgrade` to sum real download size without root."""
    total = 0
    per_pkg: dict[str, int] = {}
    for line in output.splitlines():
        if not line.startswith("'"):
            continue
        parts = line.split()
        if len(parts) >= 3:
            fname = parts[1]
            try:
                sz = int(parts[2])
            except ValueError:
                sz = 0
            total += max(0, sz)
            pkg = fname.split("_", 1)[0]
            per_pkg[pkg] = max(0, sz)
    return total, per_pkg


def parse_flatpak_updates(output: str) -> list[dict]:
    items = []
    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue
        cols = [c.strip() for c in line.split("\t")]
        app_id = cols[0]
        if not app_id or app_id.lower() in ("application id", "name"):
            continue
        new_ver = cols[1] if len(cols) > 1 and cols[1] else "update"
        branch = cols[2] if len(cols) > 2 else "stable"
        items.append({
            "name": app_id,
            "suite": f"flatpak/{branch}",
            "old_version": "installed",
            "new_version": new_ver,
            "arch": platform.machine(),
            "category": "application",
            "source": "flatpak",
            "download_bytes": 0,
        })
    return items


def check_pending_updates(query_flatpak: bool = True) -> dict:
    """Non-root check of cached APT lists and Flatpak remotes."""
    apt_items: list[dict] = []
    flatpak_items: list[dict] = []
    errors: list[str] = []
    total_bytes = 0

    if shutil.which("apt"):
        try:
            r = subprocess.run(
                ["apt", "list", "--upgradable"],
                capture_output=True, text=True, timeout=20,
                env={**os.environ, "LC_ALL": "C"},
            )
            apt_items = parse_apt_upgradable(r.stdout)
        except Exception as exc:
            errors.append(f"APT query failed: {exc}")

    if apt_items and shutil.which("apt-get"):
        try:
            r = subprocess.run(
                ["apt-get", "-s", "-o", "Debug::NoLocking=1", "--print-uris", "upgrade"],
                capture_output=True, text=True, timeout=20,
                env={**os.environ, "LC_ALL": "C"},
            )
            total_bytes, per_pkg = parse_apt_print_uris_size(r.stdout)
            for item in apt_items:
                item["download_bytes"] = per_pkg.get(item["name"], 0)
        except Exception:
            pass

    if query_flatpak and shutil.which("flatpak"):
        try:
            r = subprocess.run(
                ["flatpak", "remote-ls", "--updates", "--columns=application,version,branch"],
                capture_output=True, text=True, timeout=15,
            )
            if r.returncode == 0:
                flatpak_items = parse_flatpak_updates(r.stdout)
        except Exception as exc:
            errors.append(f"Flatpak check skipped: {exc}")

    # Honest report for AppImage / Android / Windows update mechanisms
    third_party_notes = [
        "APT & Debian security repositories: fully managed & signature-verified.",
        "Flatpak / Flathub: managed via Flatpak when installed.",
        "AppImage: checked only if an app embeds AppImageUpdate (.zsync); otherwise manual.",
        "Android (Waydroid): updated inside F-Droid or Play Store when enabled.",
        "Windows (Wine/Proton): updated by each Windows app's own updater or installer.",
    ]

    all_items = apt_items + flatpak_items
    counts = {
        "system": sum(1 for x in all_items if x["category"] == "system"),
        "security": sum(1 for x in all_items if x["category"] == "security"),
        "application": sum(1 for x in all_items if x["category"] == "application"),
        "total": len(all_items),
    }
    ts = now_iso()
    st = load_update_state()
    st["last_check"] = ts
    st["status"] = "Up to date" if counts["total"] == 0 else f"{counts['total']} update(s) available"
    save_update_state(st)

    return {
        "checked_at": ts,
        "items": all_items,
        "counts": counts,
        "download_bytes": total_bytes,
        "download_human": human_bytes(total_bytes),
        "third_party_notes": third_party_notes,
        "errors": errors,
    }


def audit_apt_security() -> dict:
    """Verify APT repository HTTPS/GPG posture without altering system files."""
    keyrings = []
    for d in (Path("/etc/apt/trusted.gpg.d"), Path("/usr/share/keyrings")):
        if d.exists():
            keyrings.extend(p.name for p in d.iterdir() if p.suffix in (".gpg", ".asc"))

    sources = []
    http_sources = []
    unsigned_sources = []
    files = []
    sl = Path("/etc/apt/sources.list")
    if sl.exists():
        files.append(sl)
    sld = Path("/etc/apt/sources.list.d")
    if sld.exists():
        files.extend(sorted(p for p in sld.iterdir() if p.suffix in (".list", ".sources")))

    for f in files:
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for line in txt.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith(("deb ", "deb-src ", "URIs:")):
                sources.append(f"{f.name}: {s}")
                if "trusted=yes" in s.lower():
                    unsigned_sources.append(f"{f.name}: {s}")
                if "http://" in s.lower():
                    http_sources.append(f"{f.name}: {s}")

    warnings = []
    if unsigned_sources:
        warnings.append(f"{len(unsigned_sources)} repository line(s) disable GPG verification (trusted=yes).")
    if http_sources:
        warnings.append(f"{len(http_sources)} repository line(s) use plain HTTP (APT still verifies GPG signatures).")
    if not keyrings:
        warnings.append("No APT GPG keyring files detected in /etc/apt/trusted.gpg.d or /usr/share/keyrings.")

    return {
        "keyrings_count": len(keyrings),
        "sources_count": len(sources),
        "unsigned_count": len(unsigned_sources),
        "http_count": len(http_sources),
        "signature_verification_ok": len(keyrings) > 0 and len(unsigned_sources) == 0,
        "warnings": warnings,
    }


def check_dpkg_health() -> tuple[bool, str]:
    if shutil.which("dpkg") is None:
        return True, "dpkg not available on this host"
    try:
        r = subprocess.run(["dpkg", "--audit"], capture_output=True, text=True, timeout=10)
        out = (r.stdout + r.stderr).strip()
        if r.returncode == 0 and not out:
            return True, "Package database is healthy (no broken or half-configured packages)."
        return False, out or "dpkg reported issues."
    except Exception as exc:
        return False, str(exc)


def create_recovery_point(label: str = "pre-update", root_dir: Path | None = None) -> dict:
    """Record a pre-update recovery point honestly.

    Never claims a full system snapshot if only the package list was saved!
    """
    rec_dir = root_dir or RECOVERY_DIR
    rec_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    usage = shutil.disk_usage("/")
    free_gb = round(usage.free / (1024 ** 3), 2)
    dpkg_ok, dpkg_msg = check_dpkg_health()

    pkg_list: list[str] = []
    if shutil.which("dpkg-query"):
        try:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${Package}=${Version}\n"],
                capture_output=True, text=True, timeout=10,
            )
            if r.returncode == 0:
                pkg_list = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
        except Exception:
            pass

    grub_cfg = ""
    gp = Path("/etc/default/grub")
    if gp.exists():
        try:
            grub_cfg = gp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            pass

    # Detect actual snapshot tool capability (do NOT fake snapshot creation!)
    timeshift_avail = shutil.which("timeshift") is not None
    snapshot_type = "package-state-only"
    limitation = (
        "Only the installed package list, kernel version, and GRUB configuration were saved. "
        "This is NOT a full filesystem snapshot."
    )
    if timeshift_avail:
        limitation += " Timeshift is installed; run `pkexec timeshift --create` for a full system snapshot."

    rec = {
        "id": f"{ts}-{label}",
        "created_at": now_iso(),
        "label": label,
        "snapshot_type": snapshot_type,
        "is_full_snapshot": False,
        "disk_free_gb": free_gb,
        "disk_space_ok": free_gb >= 1.0,
        "dpkg_healthy": dpkg_ok,
        "dpkg_status": dpkg_msg,
        "kernel": platform.release(),
        "package_count": len(pkg_list),
        "packages": pkg_list[:5000],
        "grub_default_excerpt": grub_cfg[:4000],
        "limitation": limitation,
    }
    out_file = rec_dir / f"{rec['id']}.json"
    out_file.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    rec["path"] = str(out_file)
    return rec


def list_recovery_points(root_dir: Path | None = None) -> list[dict]:
    rec_dir = root_dir or RECOVERY_DIR
    if not rec_dir.exists():
        return []
    out = []
    for p in sorted(rec_dir.glob("*.json"), reverse=True)[:25]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            d["path"] = str(p)
            out.append(d)
        except Exception:
            continue
    return out


def record_update_event(entry: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    hist = []
    if UPDATE_HISTORY_FILE.exists():
        try:
            raw = json.loads(UPDATE_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                hist = raw
        except Exception:
            hist = []
    entry.setdefault("date", now_iso())
    hist.insert(0, entry)
    hist = hist[:500]
    UPDATE_HISTORY_FILE.write_text(json.dumps(hist, indent=2), encoding="utf-8")


def parse_dpkg_log(log_path: Path | None = None, limit: int = 80) -> list[dict]:
    """Parse real package upgrade/install lines from /var/log/dpkg.log."""
    p = log_path or Path("/var/log/dpkg.log")
    if not p.exists():
        return []
    entries = []
    try:
        lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    # 2026-12-30 09:10:11 upgrade openssl:amd64 3.0.14 3.0.15
    for line in reversed(lines):
        parts = line.split()
        if len(parts) < 5 or parts[2] not in ("upgrade", "install"):
            continue
        date_s = f"{parts[0]} {parts[1]}"
        action = parts[2]
        pkg = parts[3].split(":", 1)[0]
        old_v = parts[4] if action == "upgrade" else "(new)"
        new_v = parts[5] if len(parts) >= 6 else parts[4]
        entries.append({
            "date": date_s,
            "package": pkg,
            "old_version": old_v,
            "new_version": new_v,
            "category": classify_package(pkg),
            "result": "ok",
            "details": action,
        })
        if len(entries) >= limit:
            break
    return entries


def load_update_history() -> list[dict]:
    items = []
    if UPDATE_HISTORY_FILE.exists():
        try:
            raw = json.loads(UPDATE_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                items.extend(raw)
        except Exception:
            pass
    items.extend(parse_dpkg_log(limit=80))
    return items[:200]


def explain_update_error(stderr: str) -> tuple[str, str]:
    """Translate raw APT/dpkg/Flatpak errors into user-friendly guidance."""
    low = (stderr or "").lower()
    if "could not get lock" in low or "lock-frontend" in low:
        return (
            "Another package operation is currently running.",
            "Wait for the active update or installation to finish, then press Retry.",
        )
    if "temporary failure resolving" in low or "failed to fetch" in low or "could not resolve" in low:
        return (
            "Network or repository download error.",
            "Check your internet connection and press Retry. Partial downloads resume automatically.",
        )
    if "gpg error" in low or "bad signature" in low or "no_pubkey" in low:
        return (
            "Repository signature verification failed.",
            "Update aborted for security. Check system clock/network or review repository keys before retrying.",
        )
    if "no space left" in low or "don't have enough free space" in low:
        return (
            "Insufficient disk space for this update.",
            "Free space using the Storage Analyzer or clear cached packages with `apt clean`, then retry.",
        )
    if "unmet dependencies" in low or "dpkg was interrupted" in low or "broken packages" in low:
        return (
            "Package transaction or dependency conflict detected.",
            "Use 'Repair Package Database' (dpkg --configure -a && apt-get install -f). User files are never deleted.",
        )
    return (
        "Update operation returned an error.",
        "Review the update log details or export a diagnostic report to troubleshoot safely.",
    )


def send_update_notification(title: str, body: str, kind: str = "available", urgency: str = "normal") -> bool:
    prefs = load_update_prefs()
    if not prefs.get("notify", True):
        return False
    if not prefs.get("notify_categories", {}).get(kind, True):
        return False
    # Check global Focus/DND state if present
    dnd_active = False
    focus_file = CONFIG_DIR / "focus.json"
    if focus_file.exists():
        try:
            fd = json.loads(focus_file.read_text(encoding="utf-8"))
            dnd_active = bool(fd.get("dnd", False))
        except Exception:
            pass
    # Record locally in notification history regardless of DND
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        hist = []
        if NOTIF_HISTORY_FILE.exists():
            raw = json.loads(NOTIF_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                hist = raw
        hist.insert(0, {
            "app": "SanOS Update Center",
            "title": title,
            "body": body,
            "time": datetime.datetime.now().strftime("%H:%M"),
            "date": now_iso(),
            "kind": kind,
        })
        NOTIF_HISTORY_FILE.write_text(json.dumps(hist[:100], indent=2), encoding="utf-8")
    except Exception:
        pass
    if dnd_active and urgency != "critical":
        return False
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(
                ["notify-send", "-a", "SanOS Update Center", "-u", urgency, title, body],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:
            pass
    return False


def export_diagnostic_log(dest_path: Path, extra_log: str = "") -> Path:
    report = {
        "generated_at": now_iso(),
        "system": get_system_version(),
        "security_audit": audit_apt_security(),
        "dpkg_health": dict(zip(("healthy", "message"), check_dpkg_health())),
        "prefs": load_update_prefs(),
        "state": load_update_state(),
        "recovery_points": [
            {k: v for k, v in r.items() if k != "packages"} for r in list_recovery_points()[:10]
        ],
        "recent_history": load_update_history()[:50],
        "session_log": extra_log[-20000:],
    }
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return dest_path


def main():
    import sys
    if "--check-json" in sys.argv:
        print(json.dumps({
            "system": get_system_version(),
            "security": audit_apt_security(),
            "updates": check_pending_updates(query_flatpak=False),
        }, indent=2))
        return 0
    print(json.dumps(get_system_version(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
