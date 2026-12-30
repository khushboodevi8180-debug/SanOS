#!/usr/bin/env python3
"""SanOS Health Assistant Backend (Stage 6).

Diagnoses real system health metrics without root and clearly separates verified
detected problems from advisory recommendations. Never runs repairs silently.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from sanos_update_backend import check_dpkg_health, audit_apt_security, human_bytes


def _run(cmd: list[str], timeout: int = 8) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, ""
    except Exception as exc:
        return 1, str(exc)


def collect_health_report() -> dict:
    problems: list[dict] = []
    recommendations: list[dict] = []
    metrics: dict = {}

    # 1. Startup time
    boot_info = "Unavailable (not booted via systemd or container)"
    if shutil.which("systemd-analyze"):
        rc, out = _run(["systemd-analyze"], timeout=6)
        if rc == 0 and out:
            boot_info = out.splitlines()[0]
            m = re.search(r"=\s*(?:(\d+)min\s*)?([\d.]+)s", boot_info)
            if m:
                secs = (int(m.group(1) or 0) * 60) + float(m.group(2))
                metrics["boot_seconds"] = round(secs, 1)
                if secs > 45:
                    problems.append({
                        "area": "Startup",
                        "severity": "medium",
                        "title": f"Slow boot time detected ({secs:.1f}s)",
                        "explanation": "Boot took longer than 45 seconds. One or more services may be delaying startup.",
                        "action_label": "Inspect Blame Log",
                        "action_cmd": "systemd-analyze blame | head -n 20",
                        "destructive": False,
                    })
    metrics["boot_summary"] = boot_info

    # 2. Memory usage
    mem_total_kb = 0
    mem_avail_kb = 0
    mp = Path("/proc/meminfo")
    if mp.exists():
        for ln in mp.read_text(errors="ignore").splitlines():
            if ln.startswith("MemTotal:"):
                mem_total_kb = int(ln.split()[1])
            elif ln.startswith("MemAvailable:"):
                mem_avail_kb = int(ln.split()[1])
    if mem_total_kb > 0:
        used_pct = round((1.0 - mem_avail_kb / mem_total_kb) * 100.0, 1)
        metrics["mem_total_mb"] = mem_total_kb // 1024
        metrics["mem_avail_mb"] = mem_avail_kb // 1024
        metrics["mem_used_pct"] = used_pct
        if used_pct >= 90.0:
            problems.append({
                "area": "Memory",
                "severity": "high",
                "title": f"High memory usage ({used_pct}% used)",
                "explanation": "Less than 10% RAM is free. Heavy apps or an active Android/Wine session may slow the system.",
                "action_label": "Open System Monitor",
                "action_cmd": "xfce4-taskmanager",
                "destructive": False,
            })
        elif mem_total_kb < 3 * 1024 * 1024:
            recommendations.append({
                "area": "Memory",
                "title": f"Low-RAM hardware profile ({mem_total_kb // 1024} MB RAM)",
                "explanation": "Keep Waydroid stopped when unused and enable Balanced/Light animations for smoother performance.",
            })

    # 3. CPU load
    try:
        load1, load5, load15 = os.getloadavg()
        ncpu = os.cpu_count() or 1
        metrics["cpu_cores"] = ncpu
        metrics["load_1m"] = round(load1, 2)
        metrics["load_5m"] = round(load5, 2)
        if load1 > ncpu * 2.0:
            problems.append({
                "area": "CPU",
                "severity": "medium",
                "title": f"Elevated CPU load ({load1:.2f} across {ncpu} cores)",
                "explanation": "Sustained CPU saturation can cause UI lag or high fan noise.",
                "action_label": "Open System Monitor",
                "action_cmd": "xfce4-taskmanager",
                "destructive": False,
            })
    except Exception:
        pass

    # 4. Storage capacity & SMART availability
    usage = shutil.disk_usage("/")
    free_pct = round(usage.free / usage.total * 100.0, 1) if usage.total else 0.0
    metrics["disk_free_human"] = human_bytes(usage.free)
    metrics["disk_total_human"] = human_bytes(usage.total)
    metrics["disk_free_pct"] = free_pct
    if free_pct < 10.0 or usage.free < 2 * 1024 ** 3:
        problems.append({
            "area": "Storage",
            "severity": "high",
            "title": f"Low free disk space ({human_bytes(usage.free)} / {free_pct}%)",
            "explanation": "Less than 10% (or 2 GB) remains free on /. Updates and caches may fail.",
            "action_label": "Open File Manager",
            "action_cmd": "sanos-files",
            "destructive": False,
        })
    metrics["smartctl_installed"] = shutil.which("smartctl") is not None
    if not metrics["smartctl_installed"]:
        recommendations.append({
            "area": "Storage",
            "title": "SMART disk health tool not installed",
            "explanation": "Install optional `smartmontools` via App Store or APT to inspect drive wear/bad sectors.",
        })

    # 5. Missing drivers / firmware check
    missing_fw: list[str] = []
    if shutil.which("lspci"):
        rc, pci_out = _run(["lspci", "-k"], timeout=6)
        if rc == 0:
            cur = ""
            has_drv = False
            for ln in pci_out.splitlines():
                if not ln.startswith(("\t", " ")):
                    if cur and not has_drv and any(k in cur for k in ("Network", "VGA", "3D", "Audio", "Wi-Fi")):
                        missing_fw.append(cur[:80])
                    cur = ln.strip()
                    has_drv = False
                elif "Kernel driver in use:" in ln:
                    has_drv = True
            if cur and not has_drv and any(k in cur for k in ("Network", "VGA", "3D", "Audio", "Wi-Fi")):
                missing_fw.append(cur[:80])
    metrics["unbound_devices"] = missing_fw
    if missing_fw:
        problems.append({
            "area": "Drivers",
            "severity": "medium",
            "title": f"{len(missing_fw)} hardware device(s) have no active kernel driver",
            "explanation": "; ".join(missing_fw[:3]),
            "action_label": "Open Driver Centre",
            "action_cmd": "sanos-drivers",
            "destructive": False,
        })

    # 6. Failed systemd services
    failed_units: list[str] = []
    if shutil.which("systemctl"):
        rc, out = _run(["systemctl", "--failed", "--no-legend", "--plain"], timeout=6)
        if rc == 0 and out:
            failed_units = [ln.split()[0] for ln in out.splitlines() if ln.strip() and not ln.startswith("0 ")]
    metrics["failed_services"] = failed_units
    if failed_units:
        problems.append({
            "area": "Services",
            "severity": "medium",
            "title": f"{len(failed_units)} failed systemd service(s)",
            "explanation": ", ".join(failed_units[:6]),
            "action_label": "Open Recovery Centre",
            "action_cmd": "sanos-recovery",
            "destructive": False,
        })

    # 7. Network connectivity
    net_state = "unknown"
    if shutil.which("nmcli"):
        rc, out = _run(["nmcli", "-t", "-f", "STATE", "general"], timeout=5)
        if rc == 0 and out:
            net_state = out.splitlines()[0].strip()
    metrics["network_state"] = net_state
    if net_state in ("disconnected", "asleep"):
        problems.append({
            "area": "Network",
            "severity": "medium",
            "title": f"NetworkManager reports '{net_state}'",
            "explanation": "Check Wi-Fi/Ethernet toggle or airplane mode (rfkill).",
            "action_label": "Open Network Settings",
            "action_cmd": "sanos-settings",
            "destructive": False,
        })

    # 8. Package manager health & APT security
    dpkg_ok, dpkg_msg = check_dpkg_health()
    metrics["dpkg_healthy"] = dpkg_ok
    if not dpkg_ok:
        problems.append({
            "area": "Packages",
            "severity": "high",
            "title": "Package database requires repair",
            "explanation": dpkg_msg[:220],
            "action_label": "Repair Packages (Admin)",
            "action_cmd": "pkexec sh -c 'dpkg --configure -a && apt-get install -f -y'",
            "destructive": False,
        })

    sec_audit = audit_apt_security()
    metrics["apt_security_ok"] = sec_audit["signature_verification_ok"]
    if sec_audit["warnings"]:
        recommendations.append({
            "area": "Security",
            "title": "APT repository hardening note",
            "explanation": " ".join(sec_audit["warnings"]),
        })

    # 9. Pending security updates (quick cached count)
    sec_pending = 0
    if shutil.which("apt"):
        rc, out = _run(["apt", "list", "--upgradable"], timeout=10)
        if rc == 0:
            sec_pending = sum(1 for ln in out.splitlines() if "security" in ln.lower())
    metrics["pending_security_updates"] = sec_pending
    if sec_pending > 0:
        problems.append({
            "area": "Security Updates",
            "severity": "high",
            "title": f"{sec_pending} pending security update(s)",
            "explanation": "Security patches are available in cached package lists. Open Update Centre to review and install.",
            "action_label": "Open Update Centre",
            "action_cmd": "sanos-updates",
            "destructive": False,
        })

    # 10. Battery & power
    bats = sorted(Path("/sys/class/power_supply").glob("BAT*")) if Path("/sys/class/power_supply").exists() else []
    if bats:
        bat = bats[0]
        cap_s = (bat / "capacity").read_text(errors="ignore").strip() if (bat / "capacity").exists() else ""
        stat_s = (bat / "status").read_text(errors="ignore").strip() if (bat / "status").exists() else ""
        metrics["battery"] = f"{cap_s}% ({stat_s})" if cap_s else "Detected"
        try:
            cap = int(cap_s)
            if cap <= 15 and stat_s.lower() == "discharging":
                problems.append({
                    "area": "Battery",
                    "severity": "high",
                    "title": f"Low battery ({cap}% discharging)",
                    "explanation": "Connect power or switch to Power Saver mode to avoid unexpected shutdown during updates.",
                    "action_label": "Enable Power Saver",
                    "action_cmd": "sanos-power set power-saver",
                    "destructive": False,
                })
        except ValueError:
            pass
    else:
        metrics["battery"] = "AC / Desktop (no battery)"

    status = "Healthy"
    if any(p["severity"] == "high" for p in problems):
        status = "Action Recommended"
    elif problems:
        status = "Minor Issues Detected"

    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "status": status,
        "problems": problems,
        "recommendations": recommendations,
        "metrics": metrics,
    }


def export_health_report(dest: Path) -> Path:
    report = collect_health_report()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return dest


def main():
    print(json.dumps(collect_health_report(), indent=2))


if __name__ == "__main__":
    main()
