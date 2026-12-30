#!/usr/bin/env python3
"""SanOS Centres — Real Update, Recovery, Backup, Driver, Privacy, Android (Waydroid), and Gaming centres."""

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

sys.path.insert(0, "/usr/lib/sanos")
from sanos_config import CONFIG_DIR, STATE_DIR, apply_gtk_theme, is_wayland, launch_app
import sanos_update_backend as ub
import sanos_health as hb_mod

BACKUP_CFG = CONFIG_DIR / "backup.json"


def run_cmd(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, f"Not installed: {cmd[0]}"
    except Exception as exc:
        return 1, str(exc)


def card(title: str, subtitle: str = "") -> tuple[Gtk.Box, Gtk.Box]:
    c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    c.get_style_context().add_class("sanos-card")
    tl = Gtk.Label(xalign=0)
    tl.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
    c.pack_start(tl, False, False, 0)
    if subtitle:
        sl = Gtk.Label(label=subtitle, xalign=0)
        sl.set_line_wrap(True)
        sl.set_opacity(0.70)
        c.pack_start(sl, False, False, 0)
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    c.pack_start(body, False, False, 0)
    return c, body


def log_widget(text: str = "", height: int = 190) -> tuple[Gtk.ScrolledWindow, Gtk.TextView]:
    sc = Gtk.ScrolledWindow()
    sc.set_size_request(-1, height)
    tv = Gtk.TextView()
    tv.set_editable(False)
    tv.set_monospace(True)
    tv.get_buffer().set_text(text)
    sc.add(tv)
    return sc, tv


def stream_cmd(cmd: list[str], tv: Gtk.TextView, status_lbl: Gtk.Label, on_done=None, proc_holder: dict | None = None):
    tv.get_buffer().set_text(f"$ {' '.join(cmd)}\n")
    status_lbl.set_text("Running...")
    collected: list[str] = []

    def worker():
        rc = 1
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if proc_holder is not None:
                proc_holder["proc"] = p
            for ln in p.stdout:
                collected.append(ln)
                GLib.idle_add(lambda t=ln: tv.get_buffer().insert(tv.get_buffer().get_end_iter(), t))
            rc = p.wait()
            GLib.idle_add(status_lbl.set_text, "Completed successfully." if rc == 0 else f"Failed (exit code {rc}).")
        except Exception as exc:
            collected.append(str(exc))
            GLib.idle_add(tv.get_buffer().insert, tv.get_buffer().get_end_iter(), f"ERROR: {exc}\n")
            GLib.idle_add(status_lbl.set_text, "Error running command.")
        finally:
            if proc_holder is not None:
                proc_holder["proc"] = None
            if on_done is not None:
                GLib.idle_add(on_done, rc, "".join(collected[-80:]))

    threading.Thread(target=worker, daemon=True).start()


CENTRES = [
    ("updates", "Update Centre", "software-update-available-symbolic"),
    ("health", "Health Assistant", "utilities-system-monitor-symbolic"),
    ("recovery", "Recovery Centre", "system-reboot-symbolic"),
    ("backup", "Backup Centre", "drive-harddisk-symbolic"),
    ("drivers", "Driver Centre", "preferences-system-symbolic"),
    ("privacy", "Privacy Dashboard", "security-high-symbolic"),
    ("android", "Android & Waydroid", "phone-symbolic"),
    ("gaming", "Linux Gaming", "applications-games-symbolic"),
]


class CentresWindow(Gtk.Window):
    def __init__(self, initial: str = "updates"):
        super().__init__(title="SanOS System Centres")
        self.set_default_size(1040, 690)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("sanos-settings")
        self._active_proc: dict = {"proc": None}

        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.add(hb)

        side = Gtk.ListBox()
        side.set_size_request(215, -1)
        self.rows = {}
        for key, label, icon in CENTRES:
            r = Gtk.ListBoxRow()
            r.centre_key = key
            row_b = Gtk.Box(spacing=10)
            row_b.set_margin_start(10)
            row_b.set_margin_end(10)
            row_b.set_margin_top(8)
            row_b.set_margin_bottom(8)
            row_b.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU), False, False, 0)
            row_b.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            r.add(row_b)
            side.add(r)
            self.rows[key] = r
        hb.pack_start(side, False, False, 0)
        hb.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        sc = Gtk.ScrolledWindow()
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.content.set_border_width(22)
        sc.add(self.content)
        hb.pack_start(sc, True, True, 0)

        side.connect("row-selected", lambda lb, r: self.show_centre(r.centre_key) if r else None)
        side.select_row(self.rows.get(initial, self.rows["updates"]))

    def show_centre(self, key: str):
        for c in self.content.get_children():
            self.content.remove(c)
        title = dict((k, l) for k, l, _ in CENTRES).get(key, key)
        tl = Gtk.Label(xalign=0)
        tl.set_markup(f"<span size='x-large' weight='bold'>SanOS {GLib.markup_escape_text(title)}</span>")
        self.content.pack_start(tl, False, False, 0)
        getattr(self, f"_build_{key}")(self.content)
        self.content.show_all()

    # 1. Update Centre (Stage 6 Intelligent Update Center)
    def _build_updates(self, box):
        sys_info = ub.get_system_version()
        state = ub.load_update_state()
        prefs = ub.load_update_prefs()
        sec_audit = ub.audit_apt_security()

        # Dashboard summary card
        dc, db = card(
            f"{sys_info['os_name']} (Build {sys_info['sanos_build']} · Kernel {sys_info['kernel']})",
            "Restart required to apply kernel/core updates." if sys_info["reboot_required"]
            else "Non-root graphical interface; privileged transactions run securely via pkexec and signed repositories.",
        )
        metrics_lbl = Gtk.Label(xalign=0)
        metrics_lbl.set_line_wrap(True)
        metrics_lbl.set_markup(
            f"<b>Status:</b> {GLib.markup_escape_text(state.get('status', 'Idle'))}   |   "
            f"<b>Last Check:</b> {GLib.markup_escape_text(str(state.get('last_check') or 'Never'))}\n"
            f"<b>Free Disk:</b> {ub.human_bytes(sys_info['disk_free_bytes'])} / {ub.human_bytes(sys_info['disk_total_bytes'])}   |   "
            f"<b>GPG Keyrings:</b> {sec_audit['keyrings_count']} ({'OK' if sec_audit['signature_verification_ok'] else 'Check warnings'})"
        )
        db.pack_start(metrics_lbl, False, False, 0)

        counts_lbl = Gtk.Label(label="System: —  |  Security: —  |  Applications: —  |  Download Size: —", xalign=0)
        counts_lbl.set_opacity(0.82)
        db.pack_start(counts_lbl, False, False, 0)

        btn_row = Gtk.Box(spacing=6)
        b_chk = Gtk.Button(label="Check for Updates")
        b_dl = Gtk.Button(label="Download Updates")
        b_pause = Gtk.Button(label="Pause Download")
        b_pause.set_sensitive(False)
        b_inst = Gtk.Button(label="Update All")
        b_inst.get_style_context().add_class("suggested-action")
        b_sec = Gtk.Button(label="Security Only")
        for btn in (b_chk, b_dl, b_pause, b_inst, b_sec):
            btn_row.pack_start(btn, False, False, 0)
        db.pack_start(btn_row, False, False, 0)

        reboot_row = Gtk.Box(spacing=8)
        b_fix = Gtk.Button(label="Repair Package DB")
        b_exp = Gtk.Button(label="Export Diagnostic Log")
        reboot_row.pack_start(b_fix, False, False, 0)
        reboot_row.pack_start(b_exp, False, False, 0)
        if sys_info["reboot_required"]:
            b_rn = Gtk.Button(label="Restart Now")
            b_rn.get_style_context().add_class("destructive-action")
            b_rn.connect("clicked", lambda *_: launch_app("systemctl reboot"))
            b_rl = Gtk.Button(label="Restart Later")
            b_rl.connect("clicked", lambda *_: st.set_text("Restart deferred. You can restart anytime from the Start Menu."))
            reboot_row.pack_end(b_rl, False, False, 0)
            reboot_row.pack_end(b_rn, False, False, 0)
        db.pack_start(reboot_row, False, False, 0)
        box.pack_start(dc, False, False, 0)

        st = Gtk.Label(label="Ready. Click 'Check for Updates' to inspect repositories.", xalign=0)
        st.set_line_wrap(True)

        nb = Gtk.Notebook()
        # Tab 1: Available Updates & Transaction Log
        t_avail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        t_avail.set_border_width(10)
        sc_items, tv_items = log_widget("Click 'Check for Updates' to list System, Security, and Application updates.", 135)
        sc_log, tv_log = log_widget("Update transaction output appears here.", 120)
        t_avail.pack_start(sc_items, True, True, 0)
        t_avail.pack_start(sc_log, True, True, 0)
        nb.append_page(t_avail, Gtk.Label(label="Available Updates"))

        # Tab 2: History
        t_hist = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        t_hist.set_border_width(10)
        hist_rows = ub.load_update_history()
        hist_txt = "\n".join(
            f"{h.get('date', '')}  [{h.get('category', 'app'):11}]  {h.get('package', '')}: "
            f"{h.get('old_version', '')} -> {h.get('new_version', '')}  ({h.get('result', 'ok')})"
            for h in hist_rows
        ) or "No update history entries found yet."
        sc_hist, _ = log_widget(hist_txt, 250)
        t_hist.pack_start(sc_hist, True, True, 0)
        nb.append_page(t_hist, Gtk.Label(label="Update History"))

        # Tab 3: Recovery & Security
        t_rec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        t_rec.set_border_width(10)
        recs = ub.list_recovery_points()
        rec_lines = [
            f"APT Signature Check: {'PASS' if sec_audit['signature_verification_ok'] else 'WARNING'} "
            f"({sec_audit['keyrings_count']} keyrings, {sec_audit['sources_count']} source lines, "
            f"{sec_audit['unsigned_count']} unsigned)"
        ]
        if sec_audit["warnings"]:
            rec_lines.extend(f"  WARNING: {w}" for w in sec_audit["warnings"])
        rec_lines.append("\nSaved Pre-Update Recovery Points:")
        for rp in recs[:10]:
            rec_lines.append(
                f"  - {rp.get('created_at', '')} [{rp.get('snapshot_type', 'package-state-only')}] "
                f"{rp.get('package_count', 0)} pkgs, free={rp.get('disk_free_gb', '?')} GB"
            )
            rec_lines.append(f"    Limitation: {rp.get('limitation', '')}")
        if not recs:
            rec_lines.append("  (None yet — one is recorded automatically before 'Update All'.)")
        sc_rec, tv_rec = log_widget("\n".join(rec_lines), 220)
        b_snap = Gtk.Button(label="Create Pre-Update Recovery Point Now")
        def _make_rp(_btn):
            rp = ub.create_recovery_point("manual")
            tv_rec.get_buffer().insert(
                tv_rec.get_buffer().get_end_iter(),
                f"\n[SAVED] {rp['path']} ({rp['snapshot_type']}, {rp['package_count']} pkgs)\n{rp['limitation']}\n",
            )
        b_snap.connect("clicked", _make_rp)
        t_rec.pack_start(sc_rec, True, True, 0)
        t_rec.pack_start(b_snap, False, False, 0)
        nb.append_page(t_rec, Gtk.Label(label="Recovery & Security"))

        # Tab 4: Preferences
        t_pref = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        t_pref.set_border_width(12)
        sched_row = Gtk.Box(spacing=10)
        sched_row.pack_start(Gtk.Label(label="Automatic update check:", xalign=0), False, False, 0)
        sched_cb = Gtk.ComboBoxText()
        for sid, slbl in [("daily", "Daily"), ("weekly", "Weekly"), ("manual", "Manual only")]:
            sched_cb.append(sid, slbl)
        sched_cb.set_active_id(prefs.get("schedule", "weekly"))
        sched_row.pack_start(sched_cb, False, False, 0)
        t_pref.pack_start(sched_row, False, False, 0)

        sw_notify = Gtk.CheckButton(label="Notify when updates or security patches are available")
        sw_notify.set_active(bool(prefs.get("notify", True)))
        sw_autodl = Gtk.CheckButton(label="Automatically download selected updates (resumable)")
        sw_autodl.set_active(bool(prefs.get("auto_download", False)))
        sw_autosec = Gtk.CheckButton(label="Allow automatic installation of safe security updates (never auto-reboots)")
        sw_autosec.set_active(bool(prefs.get("auto_security", False)))
        for w in (sw_notify, sw_autodl, sw_autosec):
            t_pref.pack_start(w, False, False, 0)

        save_p = Gtk.Button(label="Save Update Preferences")
        def _save_prefs(_b):
            prefs["schedule"] = sched_cb.get_active_id() or "weekly"
            prefs["notify"] = sw_notify.get_active()
            prefs["auto_download"] = sw_autodl.get_active()
            prefs["auto_security"] = sw_autosec.get_active()
            ub.save_update_prefs(prefs)
            st.set_text("Update preferences saved (automatic reboot is always disabled).")
        save_p.connect("clicked", _save_prefs)
        t_pref.pack_start(save_p, False, False, 0)
        nb.append_page(t_pref, Gtk.Label(label="Preferences"))

        box.pack_start(nb, True, True, 0)
        box.pack_start(st, False, False, 0)

        def refresh_summary():
            def worker():
                res = ub.check_pending_updates(query_flatpak=True)
                cnt = res["counts"]
                lines = []
                for cat, title in [("security", "SECURITY UPDATES"), ("system", "SYSTEM UPDATES"), ("application", "APPLICATION UPDATES")]:
                    subset = [x for x in res["items"] if x["category"] == cat]
                    lines.append(f"--- {title} ({len(subset)}) ---")
                    if subset:
                        for x in subset:
                            sz = f" [{ub.human_bytes(x['download_bytes'])}]" if x.get("download_bytes") else ""
                            lines.append(f"  [{x['source']}] {x['name']}: {x['old_version']} -> {x['new_version']}{sz}")
                    else:
                        lines.append("  None pending.")
                lines.append("\n--- Third-Party Update Source Notes ---")
                lines.extend(f"  - {n}" for n in res["third_party_notes"])
                txt = "\n".join(lines)
                def upd():
                    counts_lbl.set_text(
                        f"System: {cnt['system']}  |  Security: {cnt['security']}  |  "
                        f"Applications: {cnt['application']}  |  Download Size: {res['download_human']}"
                    )
                    tv_items.get_buffer().set_text(txt)
                    if cnt["security"] > 0:
                        ub.send_update_notification(
                            "Security Updates Available",
                            f"{cnt['security']} security update(s) ready to review.", kind="security", urgency="normal",
                        )
                    elif cnt["total"] > 0:
                        ub.send_update_notification(
                            "Updates Available",
                            f"{cnt['total']} update(s) ({res['download_human']}).", kind="available",
                        )
                GLib.idle_add(upd)
            threading.Thread(target=worker, daemon=True).start()

        def on_tx_done(label: str, kind_ok: str):
            def _cb(rc: int, tail: str):
                b_pause.set_sensitive(False)
                if rc == 0:
                    ub.record_update_event({"package": label, "old_version": "-", "new_version": "updated", "category": "system", "result": "ok"})
                    ub.send_update_notification(f"{label} Completed", "Check if a restart is requested.", kind=kind_ok)
                    refresh_summary()
                else:
                    reason, fix = ub.explain_update_error(tail)
                    st.set_text(f"Error: {reason} — {fix}")
                    ub.record_update_event({"package": label, "old_version": "-", "new_version": "-", "category": "system", "result": f"failed ({rc})", "details": reason})
                    ub.send_update_notification("Update Failed", reason, kind="failed", urgency="critical")
            return _cb

        b_chk.connect("clicked", lambda *_: stream_cmd(
            ["pkexec", "apt-get", "update"], tv_log, st,
            on_done=lambda rc, _t: refresh_summary(),
        ))
        def _do_dl(_b):
            b_pause.set_sensitive(True)
            stream_cmd(["pkexec", "apt-get", "upgrade", "-d", "-y"], tv_log, st,
                       on_done=on_tx_done("Download Updates", "download_done"), proc_holder=self._active_proc)
        b_dl.connect("clicked", _do_dl)
        def _do_pause(_b):
            p = self._active_proc.get("proc")
            if p is not None and p.poll() is None:
                p.terminate()
                st.set_text("Download paused safely. Partial files remain cached and resume on next download.")
        b_pause.connect("clicked", _do_pause)
        def _do_install(_b):
            rp = ub.create_recovery_point("pre-update")
            tv_log.get_buffer().set_text(f"[RECOVERY] Saved {rp['snapshot_type']} record at {rp['path']}\n{rp['limitation']}\n\n")
            stream_cmd(["pkexec", "sh", "-c", "apt-get upgrade -y && (command -v flatpak >/dev/null && flatpak update -y || true)"],
                       tv_log, st, on_done=on_tx_done("Update All", "installed"), proc_holder=self._active_proc)
        b_inst.connect("clicked", _do_install)
        b_sec.connect("clicked", lambda *_: (
            ub.create_recovery_point("pre-security"),
            stream_cmd(["pkexec", "unattended-upgrade", "-v"], tv_log, st, on_done=on_tx_done("Security Upgrades", "installed")),
        ))
        b_fix.connect("clicked", lambda *_: stream_cmd(
            ["pkexec", "sh", "-c", "dpkg --configure -a && apt-get install -f -y"], tv_log, st,
            on_done=on_tx_done("Package Repair", "installed"),
        ))
        def _do_export(_b):
            dest = Path.home() / "SanOS-Update-Diagnostics.json"
            buf = tv_log.get_buffer()
            txt = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
            ub.export_diagnostic_log(dest, extra_log=txt)
            st.set_text(f"Exported sanitized diagnostic report to {dest}")
        b_exp.connect("clicked", _do_export)
        refresh_summary()

    # 1b. SanOS Health Assistant (Stage 6)
    def _build_health(self, box):
        report = hb_mod.collect_health_report()
        m = report["metrics"]
        sc_card, sb_card = card(
            f"System Health Status: {report['status']}",
            f"Boot: {m.get('boot_summary', 'n/a')}   |   RAM: {m.get('mem_used_pct', '?')}% used ({m.get('mem_avail_mb', '?')} MB free)\n"
            f"CPU Load (1m): {m.get('load_1m', '?')} / {m.get('cpu_cores', '?')} cores   |   "
            f"Free Disk: {m.get('disk_free_human', '?')} ({m.get('disk_free_pct', '?')}%)   |   Battery: {m.get('battery', 'n/a')}",
        )
        btn_row = Gtk.Box(spacing=8)
        b_ref = Gtk.Button(label="Re-scan Health")
        b_ref.connect("clicked", lambda *_: self.show_centre("health"))
        b_exp = Gtk.Button(label="Export Health Report")
        st_lbl = Gtk.Label(label="", xalign=0)
        def _exp_h(_b):
            dest = Path.home() / "SanOS-Health-Report.json"
            hb_mod.export_health_report(dest)
            st_lbl.set_text(f"Saved health report to {dest}")
        b_exp.connect("clicked", _exp_h)
        btn_row.pack_start(b_ref, False, False, 0)
        btn_row.pack_start(b_exp, False, False, 0)
        sb_card.pack_start(btn_row, False, False, 0)
        sb_card.pack_start(st_lbl, False, False, 0)
        box.pack_start(sc_card, False, False, 0)

        pc, pb_box = card("Detected Problems", "Verified issues observed directly on this system. No repairs run silently.")
        if not report["problems"]:
            pb_box.pack_start(Gtk.Label(label="No active problems detected across startup, RAM, CPU, storage, drivers, services, network, or packages.", xalign=0), False, False, 0)
        else:
            for prob in report["problems"]:
                row = Gtk.Box(spacing=10)
                txt = Gtk.Label(xalign=0)
                txt.set_line_wrap(True)
                txt.set_markup(
                    f"<b>[{prob['severity'].upper()} · {GLib.markup_escape_text(prob['area'])}] "
                    f"{GLib.markup_escape_text(prob['title'])}</b>\n{GLib.markup_escape_text(prob['explanation'])}"
                )
                row.pack_start(txt, True, True, 0)
                if prob.get("action_cmd"):
                    ab = Gtk.Button(label=prob.get("action_label", "Inspect"))
                    ab.connect("clicked", lambda *_, cmd=prob["action_cmd"]: launch_app(cmd))
                    row.pack_end(ab, False, False, 0)
                pb_box.pack_start(row, False, False, 0)
        box.pack_start(pc, False, False, 0)

        rc_card, rb_box = card("Advisory Recommendations", "Optional improvements (separate from confirmed faults).")
        if not report["recommendations"]:
            rb_box.pack_start(Gtk.Label(label="No extra recommendations at this time.", xalign=0), False, False, 0)
        else:
            for rec in report["recommendations"]:
                rl = Gtk.Label(xalign=0)
                rl.set_line_wrap(True)
                rl.set_markup(f"<b>{GLib.markup_escape_text(rec['area'])}:</b> {GLib.markup_escape_text(rec['title'])} — {GLib.markup_escape_text(rec['explanation'])}")
                rb_box.pack_start(rl, False, False, 0)
        box.pack_start(rc_card, False, False, 0)

    # 2. Recovery Centre
    def _build_recovery(self, box):
        _, failed = run_cmd(["systemctl", "--failed", "--no-pager"])
        _, disk = run_cmd(["df", "-h", "/"])
        c, b = card("System Health Diagnostics", "Inspect failed systemd services and root disk capacity.")
        sc, _ = log_widget(f"--- Failed Services ---\n{failed or 'None'}\n\n--- Root Disk ---\n{disk}", 150)
        b.pack_start(sc, False, False, 0)
        box.pack_start(c, False, False, 0)

        c2, b2 = card("Repair Actions (Requires Admin Password)", "Fix broken packages or regenerate bootloader & initramfs safely.")
        rsc, rtv = log_widget("", 150)
        rst = Gtk.Label(label="Ready", xalign=0)
        row = Gtk.Box(spacing=8)
        r1 = Gtk.Button(label="Repair Packages (dpkg/APT)")
        r1.connect("clicked", lambda *_: stream_cmd(["pkexec", "sh", "-c", "dpkg --configure -a && apt-get install -f -y"], rtv, rst))
        r2 = Gtk.Button(label="Rebuild Initramfs")
        r2.connect("clicked", lambda *_: stream_cmd(["pkexec", "update-initramfs", "-u"], rtv, rst))
        r3 = Gtk.Button(label="Update GRUB Bootloader")
        r3.connect("clicked", lambda *_: stream_cmd(["pkexec", "update-grub"], rtv, rst))
        for btn in (r1, r2, r3):
            row.pack_start(btn, False, False, 0)
        b2.pack_start(row, False, False, 0)
        b2.pack_start(rsc, False, False, 0)
        b2.pack_start(rst, False, False, 0)
        box.pack_start(c2, False, False, 0)

    # 3. Backup Centre (real rsync!)
    def _build_backup(self, box):
        saved = {"src": str(Path.home()), "dst": str(Path.home() / "SanOS-Backups")}
        if BACKUP_CFG.exists():
            try:
                saved.update(json.loads(BACKUP_CFG.read_text()))
            except Exception:
                pass
        c, b = card("Offline Incremental Backup (rsync)", "100% local & offline. Back up documents/home to an external USB drive or folder.")
        src_e = Gtk.Entry(text=saved["src"])
        dst_e = Gtk.Entry(text=saved["dst"])
        g = Gtk.Grid(row_spacing=8, column_spacing=10)
        g.attach(Gtk.Label(label="Source folder:", xalign=0), 0, 0, 1, 1)
        g.attach(src_e, 1, 0, 1, 1)
        g.attach(Gtk.Label(label="Backup destination:", xalign=0), 0, 1, 1, 1)
        g.attach(dst_e, 1, 1, 1, 1)
        b.pack_start(g, False, False, 0)

        sc, tv = log_widget("Select source & destination (e.g. /media/$USER/USB) then run Dry Run or Backup Now.", 190)
        st = Gtk.Label(label="Idle", xalign=0)

        def save_paths():
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            BACKUP_CFG.write_text(json.dumps({"src": src_e.get_text().strip(), "dst": dst_e.get_text().strip()}))

        def do_rsync(dry=False):
            save_paths()
            src = src_e.get_text().strip().rstrip("/") + "/"
            dst = dst_e.get_text().strip()
            os.makedirs(dst, exist_ok=True)
            cmd = ["rsync", "-avh", "--exclude=.cache", "--exclude=Trash"]
            if dry:
                cmd.append("--dry-run")
            cmd += [src, dst]
            stream_cmd(cmd, tv, st)

        row = Gtk.Box(spacing=8)
        bd = Gtk.Button(label="Preview (Dry Run)")
        bd.connect("clicked", lambda *_: do_rsync(True))
        bn = Gtk.Button(label="Back Up Now")
        bn.get_style_context().add_class("suggested-action")
        bn.connect("clicked", lambda *_: do_rsync(False))
        row.pack_start(bd, False, False, 0)
        row.pack_start(bn, False, False, 0)
        b.pack_start(row, False, False, 0)
        b.pack_start(sc, False, False, 0)
        b.pack_start(st, False, False, 0)
        box.pack_start(c, False, False, 0)

    # 4. Driver Centre
    def _build_drivers(self, box):
        _, pci = run_cmd(["lspci", "-k"])
        _, usb = run_cmd(["lsusb"])
        _, rf = run_cmd(["rfkill", "list"])
        c, b = card("Hardware Drivers & Kernel Modules",
                    "SanOS ships strictly free firmware (firmware-linux-free). Optional non-free Wi-Fi/GPU firmware is never installed without consent.")
        sc, _ = log_widget(f"--- PCI Devices & Active Drivers ---\n{pci}\n\n--- USB Devices ---\n{usb}\n\n--- Wireless/RFKill ---\n{rf}", 330)
        b.pack_start(sc, False, False, 0)
        box.pack_start(c, False, False, 0)

    # 5. Privacy Dashboard
    def _build_privacy(self, box):
        _, ufw = run_cmd(["ufw", "status"])
        _, ports = run_cmd(["ss", "-tuln"])
        ff_pref = Path("/etc/firefox-esr/pref/sanos.js")
        telemetry_off = ff_pref.exists() and "toolkit.telemetry.enabled\", false" in ff_pref.read_text(errors="ignore")
        c, b = card("Privacy & Security Posture")
        b.pack_start(Gtk.Label(label=f"Firefox Telemetry Disabled: {'YES' if telemetry_off else 'Check manually'}", xalign=0), False, False, 0)
        b.pack_start(Gtk.Label(label="Telemetry / Cloud Accounts in SanOS Core: NONE (100% offline-capable)", xalign=0), False, False, 0)
        sc, _ = log_widget(f"--- Firewall (UFW) ---\n{ufw or 'Run as admin to inspect'}\n\n--- Listening Network Ports ---\n{ports}", 200)
        b.pack_start(sc, False, False, 0)
        row = Gtk.Box(spacing=8)
        b1 = Gtk.Button(label="Enable UFW Firewall")
        b1.get_style_context().add_class("suggested-action")
        b1.connect("clicked", lambda *_: (run_cmd(["pkexec", "ufw", "enable"]), self.show_centre("privacy")))
        b2 = Gtk.Button(label="Clear Clipboard History")
        b2.connect("clicked", lambda *_: run_cmd(["sanos-clipboard", "--clear"]))
        b3 = Gtk.Button(label="Lock Screen Now")
        b3.connect("clicked", lambda *_: launch_app("sanos-lock"))
        for btn in (b1, b2, b3):
            row.pack_start(btn, False, False, 0)
        b.pack_start(row, False, False, 0)
        box.pack_start(c, False, False, 0)

    # 6. Android & Waydroid Centre (OPTIONAL — 0 MB idle!)
    def _build_android(self, box):
        wd_installed = shutil.which("waydroid") is not None
        binder_ok = Path("/dev/binder").exists() or Path("/dev/binderfs").exists() or "binder" in (run_cmd(["lsmod"])[1])
        wayland_ok = is_wayland()
        try:
            mem_gb = int(Path("/proc/meminfo").read_text().splitlines()[0].split()[1]) / (1024 * 1024)
        except Exception:
            mem_gb = 0

        c, b = card("Optional Android Compatibility (Waydroid)",
                    "Waydroid is kept OPTIONAL and OFF by default to preserve RAM on 2 GB systems.")
        for lbl, ok, note in [
            ("Waydroid Installed", wd_installed, "Installed" if wd_installed else "Not installed yet (optional)"),
            ("Wayland Session Active", wayland_ok, "Ready" if wayland_ok else "Waydroid requires Wayland (switch session at login)"),
            ("Kernel Binder Support", binder_ok, "Detected" if binder_ok else "Load binder_linux or verify kernel config"),
            ("Available RAM Check", mem_gb >= 3.0, f"{mem_gb:.1f} GB detected (3 GB+ recommended for Android apps)"),
        ]:
            row_i = Gtk.Box(spacing=8)
            row_i.pack_start(Gtk.Image.new_from_icon_name("emblem-ok-symbolic" if ok else "dialog-information-symbolic", Gtk.IconSize.MENU), False, False, 0)
            row_i.pack_start(Gtk.Label(label=f"{lbl}: {note}", xalign=0), False, False, 0)
            b.pack_start(row_i, False, False, 0)

        sc, tv = log_widget("", 170)
        st = Gtk.Label(label="Android runtime is stopped (0 MB RAM overhead)." if not wd_installed else "Ready", xalign=0)
        row = Gtk.Box(spacing=8)
        b_apk = Gtk.Button(label="Install APK...")
        b_apk.get_style_context().add_class("suggested-action")
        b_apk.connect("clicked", lambda *_: launch_app("sanos-apk-installer"))
        b_mgr = Gtk.Button(label="Manage Apps")
        b_mgr.connect("clicked", lambda *_: launch_app("sanos-apk-installer --manage"))
        b_start = Gtk.Button(label="Start Android UI")
        b_start.set_sensitive(wd_installed and wayland_ok)
        b_start.connect("clicked", lambda *_: launch_app("waydroid show-full-ui"))
        b_stop = Gtk.Button(label="Stop (Free RAM)")
        b_stop.set_sensitive(wd_installed)
        b_stop.connect("clicked", lambda *_: stream_cmd(["waydroid", "session", "stop"], tv, st))
        for btn in (b_apk, b_mgr, b_start, b_stop):
            row.pack_start(btn, False, False, 0)
        b.pack_start(row, False, False, 0)

        row2 = Gtk.Box(spacing=8)
        b_mw = Gtk.Button(label="Desktop Windows Mode")
        b_mw.set_sensitive(wd_installed)
        b_mw.connect("clicked", lambda *_: stream_cmd(["waydroid", "prop", "set", "persist.waydroid.multi_windows", "true"], tv, st))
        b_fs = Gtk.Button(label="Fullscreen Mode")
        b_fs.set_sensitive(wd_installed)
        b_fs.connect("clicked", lambda *_: stream_cmd(["waydroid", "prop", "set", "persist.waydroid.multi_windows", "false"], tv, st))
        b_setup = Gtk.Button(label="Setup Waydroid Guide")
        b_setup.connect("clicked", lambda *_: stream_cmd(
            ["sh", "-c", "echo 'Official FOSS Waydroid repo setup: https://docs.waydro.id/usage/install-on-desktops'; "
             "echo 'On Debian 13: curl -fsSL https://repo.waydro.id | sudo bash && sudo apt install -y waydroid && sudo waydroid init'"], tv, st))
        b_store = Gtk.Button(label="Android & Play Store")
        b_store.connect("clicked", lambda *_: launch_app("sanos-store --tab android"))
        for btn in (b_mw, b_fs, b_store, b_setup):
            row2.pack_start(btn, False, False, 0)
        b.pack_start(row2, False, False, 0)

        try:
            from sanos_store_backend import detect_google_play_status
            gp = detect_google_play_status()
            gp_lbl = Gtk.Label(
                label=f"Google Play / GMS Status: {gp['state']} — {gp['summary']}",
                xalign=0,
            )
            gp_lbl.set_line_wrap(True)
            gp_lbl.set_opacity(0.78)
            b.pack_start(gp_lbl, False, False, 0)
        except Exception:
            pass

        b.pack_start(sc, False, False, 0)
        b.pack_start(st, False, False, 0)
        box.pack_start(c, False, False, 0)

    # 7. Linux & Windows (Proton / Wine / DXVK / VKD3D) Gaming Centre
    def _build_gaming(self, box):
        c, b = card("Linux & Windows Gaming Stack (Wine / Proton / Vulkan)",
                    "Uses free open-source technologies (Mesa Vulkan, DXVK, VKD3D-Proton, GameMode, MangoHud, Gamescope, Wine, Lutris).")
        try:
            from sanos_win_compat import detect_win_runtime
            wrt = detect_win_runtime()
            diag = (
                f"Wine: {wrt['wine_version']}  |  Proton Builds: {len(wrt['proton_builds'])}  |  "
                f"Vulkan: {wrt['vulkan_summary']}\n"
                f"DXVK: {'Installed' if wrt['dxvk_present'] else 'Missing'}  |  "
                f"VKD3D-Proton: {'Installed' if wrt['vkd3d_present'] else 'Missing'}  |  "
                f"Audio: {wrt['audio']}  |  Gamepads: {len(wrt['gamepads'])}"
            )
            dl = Gtk.Label(label=diag, xalign=0)
            dl.set_line_wrap(True)
            dl.set_opacity(0.82)
            b.pack_start(dl, False, False, 0)
            if wrt["steam_installed"]:
                sb = Gtk.Button(label="Open Steam")
                sb.connect("clicked", lambda *_: launch_app("steam"))
                b.pack_start(sb, False, False, 0)
        except Exception:
            pass

        tools = [
            ("gamemoded", "gamemode", "Feral GameMode (CPU/IO boost while gaming)"),
            ("mangohud", "mangohud", "MangoHud (FPS/CPU/GPU overlay)"),
            ("gamescope", "gamescope", "Gamescope (Wayland micro-compositor)"),
            ("wine", "wine", "Wine (Windows app/game compatibility)"),
            ("winetricks", "winetricks", "Winetricks (Windows runtime libraries helper)"),
            ("vulkaninfo", "vulkan-tools", "Vulkan Tools (GPU diagnostics)"),
            ("lutris", "lutris", "Lutris (Open-source game library manager)"),
        ]
        sc, tv = log_widget("", 140)
        st = Gtk.Label(label="Select optional components to install via APT.", xalign=0)
        for binary, pkg, desc in tools:
            installed = shutil.which(binary) is not None
            r = Gtk.Box(spacing=10)
            r.pack_start(Gtk.Image.new_from_icon_name("emblem-ok-symbolic" if installed else "radio-symbolic", Gtk.IconSize.MENU), False, False, 0)
            r.pack_start(Gtk.Label(label=f"{pkg} — {desc}", xalign=0), True, True, 0)
            if not installed:
                ib = Gtk.Button(label="Install")
                ib.connect("clicked", lambda *_, p=pkg: stream_cmd(["pkexec", "apt-get", "install", "-y", p], tv, st))
                r.pack_end(ib, False, False, 0)
            b.pack_start(r, False, False, 0)

        row_g = Gtk.Box(spacing=8)
        perf_b = Gtk.Button(label="Enable Performance Mode")
        perf_b.get_style_context().add_class("suggested-action")
        perf_b.connect("clicked", lambda *_: (run_cmd(["sanos-power", "set", "performance"]), st.set_text("Performance mode activated.")))
        add_g = Gtk.Button(label="Add Non-Steam Windows Game...")
        add_g.connect("clicked", lambda *_: launch_app("sanos-win-installer --game"))
        mgr_g = Gtk.Button(label="Manage Windows Games")
        mgr_g.connect("clicked", lambda *_: launch_app("sanos-win-installer --manage"))
        row_g.pack_start(perf_b, False, False, 0)
        row_g.pack_start(add_g, False, False, 0)
        row_g.pack_start(mgr_g, False, False, 0)
        b.pack_start(row_g, False, False, 0)

        warn = Gtk.Label(
            label="Compatibility note: Not all Windows games work on Linux. Titles requiring kernel-level anti-cheat (e.g. Vanguard, RICOCHET, disabled BattlEye/EAC) or incompatible DRM are unsupported.",
            xalign=0,
        )
        warn.set_line_wrap(True)
        warn.set_opacity(0.72)
        b.pack_start(warn, False, False, 0)
        b.pack_start(sc, False, False, 0)
        b.pack_start(st, False, False, 0)
        box.pack_start(c, False, False, 0)


def main():
    apply_gtk_theme()
    mode = sys.argv[1] if len(sys.argv) > 1 else "updates"
    win = CentresWindow(mode)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
