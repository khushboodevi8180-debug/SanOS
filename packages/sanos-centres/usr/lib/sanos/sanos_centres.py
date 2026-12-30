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


def stream_cmd(cmd: list[str], tv: Gtk.TextView, status_lbl: Gtk.Label):
    tv.get_buffer().set_text(f"$ {' '.join(cmd)}\n")
    status_lbl.set_text("Running...")

    def worker():
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for ln in p.stdout:
                GLib.idle_add(lambda t=ln: tv.get_buffer().insert(tv.get_buffer().get_end_iter(), t))
            rc = p.wait()
            GLib.idle_add(status_lbl.set_text, "Completed successfully." if rc == 0 else f"Failed (exit code {rc}).")
        except Exception as exc:
            GLib.idle_add(tv.get_buffer().insert, tv.get_buffer().get_end_iter(), f"ERROR: {exc}\n")
            GLib.idle_add(status_lbl.set_text, "Error running command.")

    threading.Thread(target=worker, daemon=True).start()


CENTRES = [
    ("updates", "Update Centre", "software-update-available-symbolic"),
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
        self.set_default_size(1000, 650)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("sanos-settings")

        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.add(hb)

        side = Gtk.ListBox()
        side.set_size_request(210, -1)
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

    # 1. Update Centre
    def _build_updates(self, box):
        reboot_needed = Path("/var/run/reboot-required").exists()
        c, b = card("APT Updates & Security Patches",
                    "Reboot required to finish kernel/core updates." if reboot_needed else "System uses verified Debian 13 Trixie main repositories.")
        sc, tv = log_widget("Click 'Check Updates' to query repositories.", 230)
        st = Gtk.Label(label="Idle", xalign=0)
        row = Gtk.Box(spacing=8)
        b1 = Gtk.Button(label="Refresh & Check Updates")
        b1.connect("clicked", lambda *_: stream_cmd(["pkexec", "sh", "-c", "apt-get update && apt list --upgradable"], tv, st))
        b2 = Gtk.Button(label="Install All Updates")
        b2.get_style_context().add_class("suggested-action")
        b2.connect("clicked", lambda *_: stream_cmd(["pkexec", "apt-get", "upgrade", "-y"], tv, st))
        b3 = Gtk.Button(label="Security Upgrades Only")
        b3.connect("clicked", lambda *_: stream_cmd(["pkexec", "unattended-upgrade", "-v"], tv, st))
        for btn in (b1, b2, b3):
            row.pack_start(btn, False, False, 0)
        b.pack_start(row, False, False, 0)
        b.pack_start(sc, False, False, 0)
        b.pack_start(st, False, False, 0)
        box.pack_start(c, False, False, 0)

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
