#!/usr/bin/env python3
"""Generate original SanOS branding assets: logos, wallpapers, icons, boot splashes, and sounds."""

import math
import os
import struct
import wave
from pathlib import Path

try:
    import cairo
except ImportError:
    cairo = None

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "packages" / "sanos-branding" / "usr" / "share"


def ensure_dirs():
    for rel in [
        "icons/hicolor/scalable/apps",
        "icons/hicolor/256x256/apps",
        "icons/hicolor/48x48/apps",
        "backgrounds/sanos",
        "sanos/branding",
        "sounds/sanos",
        "plymouth/themes/sanos",
        "grub/themes/sanos",
    ]:
        (BRAND / rel).mkdir(parents=True, exist_ok=True)


def write_svg_logo(path: Path):
    svg = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="g1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#0284c7"/>
    </linearGradient>
    <linearGradient id="g2" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#60a5fa"/>
      <stop offset="100%" stop-color="#2563eb"/>
    </linearGradient>
    <linearGradient id="g3" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="100%" stop-color="#0891b2"/>
    </linearGradient>
    <linearGradient id="g4" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#818cf8"/>
      <stop offset="100%" stop-color="#4f46e5"/>
    </linearGradient>
    <filter id="sh" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="6" stdDeviation="10" flood-color="#0f172a" flood-opacity="0.28"/>
    </filter>
  </defs>
  <g filter="url(#sh)">
    <!-- Original SanOS Prism Ribbon Mark -->
    <rect x="28" y="28" width="200" height="200" rx="48" fill="#0f172a" fill-opacity="0.06"/>
    <path d="M128 36 L210 88 C218 93 218 105 210 110 L146 150 C135 157 121 157 110 150 L46 110 C38 105 38 93 46 88 Z" fill="url(#g1)" opacity="0.92"/>
    <path d="M128 68 L196 112 C204 117 204 129 196 134 L144 166 C134 172 122 172 112 166 L60 134 C52 129 52 117 60 112 Z" fill="url(#g3)" opacity="0.72"/>
    <path d="M128 102 L210 146 C218 151 218 163 210 168 L128 220 C121 224 113 220 110 214 L46 168 C38 163 38 151 46 146 Z" fill="url(#g2)" opacity="0.92"/>
    <circle cx="128" cy="128" r="22" fill="#ffffff" fill-opacity="0.95"/>
    <circle cx="128" cy="128" r="10" fill="url(#g4)"/>
  </g>
</svg>
"""
    path.write_text(svg, encoding="utf-8")


def write_app_icons():
    icons = {
        "sanos-logo": None,
        "sanos-files": (
            "#fbbf24", "#d97706",
            '<path d="M52 78a16 16 0 0 1 16-16h40l18 20h62a16 16 0 0 1 16 16v80a16 16 0 0 1-16 16H68a16 16 0 0 1-16-16V78z" fill="#fff" fill-opacity="0.93"/>'
            '<rect x="52" y="102" width="152" height="92" rx="14" fill="#fef3c7" fill-opacity="0.95"/>'
            '<rect x="76" y="128" width="104" height="10" rx="5" fill="#d97706" opacity="0.45"/>'
            '<rect x="76" y="150" width="72" height="10" rx="5" fill="#d97706" opacity="0.32"/>'
        ),
        "sanos-settings": (
            "#64748b", "#334155",
            '<circle cx="128" cy="128" r="56" fill="none" stroke="#fff" stroke-width="20"/>'
            '<circle cx="128" cy="128" r="22" fill="#38bdf8"/>'
            + "".join(
                f'<rect x="116" y="42" width="24" height="30" rx="7" fill="#fff" transform="rotate({a} 128 128)"/>'
                for a in range(0, 360, 45)
            )
        ),
        "sanos-store": (
            "#38bdf8", "#2563eb",
            '<rect x="56" y="88" width="144" height="114" rx="20" fill="#fff" fill-opacity="0.94"/>'
            '<path d="M92 92V76a36 36 0 0 1 72 0v16" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round"/>'
            '<path d="M128 118l16 28h-32z" fill="#2563eb" opacity="0.85"/>'
            '<circle cx="128" cy="162" r="14" fill="#38bdf8"/>'
        ),
        "sanos-installer": (
            "#10b981", "#047857",
            '<rect x="56" y="150" width="144" height="44" rx="14" fill="#fff" fill-opacity="0.92"/>'
            '<circle cx="174" cy="172" r="7" fill="#10b981"/>'
            '<path d="M128 54v76M98 102l30 30 30-30" fill="none" stroke="#fff" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>'
        ),
        "sanos-screenshot": (
            "#a855f7", "#6366f1",
            '<rect x="56" y="72" width="144" height="112" rx="18" fill="none" stroke="#fff" stroke-width="14" stroke-dasharray="36 22"/>'
            '<circle cx="128" cy="128" r="28" fill="#fff" fill-opacity="0.92"/>'
            '<circle cx="128" cy="128" r="14" fill="#6366f1"/>'
        ),
        "sanos-power": (
            "#f43f5e", "#be123c",
            '<path d="M128 56v66" stroke="#fff" stroke-width="18" stroke-linecap="round"/>'
            '<path d="M88 86a56 56 0 1 0 80 0" fill="none" stroke="#fff" stroke-width="18" stroke-linecap="round"/>'
        ),
    }
    svg_dir = BRAND / "icons/hicolor/scalable/apps"
    write_svg_logo(svg_dir / "sanos-logo.svg")
    write_svg_logo(BRAND / "sanos/branding/sanos-logo.svg")
    for name, spec in icons.items():
        if spec is None:
            continue
        c1, c2, body = spec
        svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect x="20" y="20" width="216" height="216" rx="52" fill="url(#bg)"/>
  {body}
</svg>
"""
        (svg_dir / f"{name}.svg").write_text(svg, encoding="utf-8")


def draw_wallpaper(path: Path, mode: str, width=1920, height=1080):
    if cairo is None:
        return
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)

    # Background gradient
    bg = cairo.LinearGradient(0, 0, width, height)
    if mode == "light":
        bg.add_color_stop_rgb(0.0, 0.90, 0.94, 0.99)
        bg.add_color_stop_rgb(0.48, 0.84, 0.90, 0.98)
        bg.add_color_stop_rgb(1.0, 0.92, 0.95, 1.00)
    elif mode == "dark":
        bg.add_color_stop_rgb(0.0, 0.04, 0.07, 0.14)
        bg.add_color_stop_rgb(0.5, 0.06, 0.10, 0.21)
        bg.add_color_stop_rgb(1.0, 0.03, 0.05, 0.11)
    elif mode == "aurora":
        bg.add_color_stop_rgb(0.0, 0.03, 0.10, 0.16)
        bg.add_color_stop_rgb(0.5, 0.04, 0.16, 0.25)
        bg.add_color_stop_rgb(1.0, 0.06, 0.07, 0.18)
    else:  # minimal
        bg.add_color_stop_rgb(0.0, 0.08, 0.13, 0.24)
        bg.add_color_stop_rgb(1.0, 0.05, 0.09, 0.18)

    ctx.set_source(bg)
    ctx.rectangle(0, 0, width, height)
    ctx.fill()

    if mode != "minimal":
        cx, cy = width * 0.50, height * 0.50
        # Soft ambient glow
        glow = cairo.RadialGradient(cx, cy, 40, cx, cy, width * 0.42)
        if mode == "light":
            glow.add_color_stop_rgba(0.0, 0.20, 0.56, 0.98, 0.26)
            glow.add_color_stop_rgba(0.5, 0.36, 0.68, 0.98, 0.12)
            glow.add_color_stop_rgba(1.0, 0.36, 0.68, 0.98, 0.0)
        elif mode == "dark":
            glow.add_color_stop_rgba(0.0, 0.12, 0.45, 0.98, 0.34)
            glow.add_color_stop_rgba(0.5, 0.22, 0.32, 0.85, 0.14)
            glow.add_color_stop_rgba(1.0, 0.06, 0.10, 0.20, 0.0)
        else:
            glow.add_color_stop_rgba(0.0, 0.06, 0.78, 0.72, 0.30)
            glow.add_color_stop_rgba(0.5, 0.22, 0.45, 0.95, 0.16)
            glow.add_color_stop_rgba(1.0, 0.05, 0.08, 0.16, 0.0)
        ctx.set_source(glow)
        ctx.arc(cx, cy, width * 0.42, 0, 2 * math.pi)
        ctx.fill()

        # Layered Fluent silk-glass ribbon petals (completely original geometry)
        petals = [
            (0.0, 390, 230, (0.04, 0.42, 0.96), (0.22, 0.74, 0.97), 0.78),
            (0.72, 340, 200, (0.14, 0.39, 0.92), (0.38, 0.65, 0.98), 0.68),
            (1.48, 310, 175, (0.31, 0.27, 0.90), (0.50, 0.55, 0.97), 0.60),
            (2.25, 290, 165, (0.02, 0.57, 0.70), (0.20, 0.82, 0.90), 0.58),
            (3.05, 360, 195, (0.06, 0.33, 0.82), (0.32, 0.72, 0.98), 0.66),
        ]
        if mode == "light":
            petals = [
                (p[0], p[1], p[2], p[3], p[4], p[5] * 0.72) for p in petals
            ]
        elif mode == "aurora":
            petals = [
                (0.2, 410, 220, (0.03, 0.66, 0.62), (0.18, 0.85, 0.78), 0.72),
                (1.1, 360, 190, (0.08, 0.48, 0.90), (0.30, 0.78, 0.98), 0.64),
                (2.0, 320, 180, (0.36, 0.26, 0.88), (0.60, 0.50, 0.98), 0.58),
                (2.9, 340, 170, (0.04, 0.58, 0.80), (0.24, 0.88, 0.94), 0.56),
            ]

        for angle, rx, ry, col1, col2, alpha in petals:
            ctx.save()
            ctx.translate(cx, cy + 20)
            ctx.rotate(angle)
            ctx.move_to(-rx, 0)
            ctx.curve_to(-rx * 0.55, -ry * 1.45, rx * 0.55, -ry * 1.25, rx, 0)
            ctx.curve_to(rx * 0.55, ry * 1.05, -rx * 0.55, ry * 1.35, -rx, 0)
            ctx.close_path()
            pg = cairo.LinearGradient(-rx, -ry, rx, ry)
            pg.add_color_stop_rgba(0.0, col1[0], col1[1], col1[2], alpha)
            pg.add_color_stop_rgba(0.55, col2[0], col2[1], col2[2], alpha * 0.9)
            pg.add_color_stop_rgba(1.0, col1[0], col1[1], col1[2], alpha * 0.35)
            ctx.set_source(pg)
            ctx.fill_preserve()
            # Delicate glass rim highlight
            ctx.set_source_rgba(1, 1, 1, 0.28 if mode != "light" else 0.48)
            ctx.set_line_width(2.0)
            ctx.stroke()
            ctx.restore()

        # Subtle crisp inner luminous rings
        for r, a in [(96, 0.22), (145, 0.14)]:
            ctx.save()
            ctx.set_source_rgba(1, 1, 1, a if mode != "light" else a * 1.3)
            ctx.set_line_width(1.6)
            ctx.arc(cx, cy + 20, r, 0, 2 * math.pi)
            ctx.stroke()
            ctx.restore()

    surface.write_to_png(str(path))


def write_wav(path: Path, samples, sample_rate=44100):
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(val * 30000)))
        wf.writeframes(bytes(frames))


def synth_note(freq, dur, sr=44100, vol=0.25, decay=4.5):
    n = int(dur * sr)
    out = []
    for i in range(n):
        t = i / sr
        env = min(1.0, t / 0.012) * math.exp(-decay * t)
        val = (
            0.70 * math.sin(2 * math.pi * freq * t)
            + 0.22 * math.sin(2 * math.pi * freq * 2.0 * t)
            + 0.08 * math.sin(2 * math.pi * freq * 3.0 * t)
        )
        out.append(val * env * vol)
    return out


def mix_at(buf, note, offset_sec, sr=44100):
    off = int(offset_sec * sr)
    for i, s in enumerate(note):
        idx = off + i
        if idx < len(buf):
            buf[idx] += s


def generate_sounds():
    sr = 44100
    sdir = BRAND / "sounds/sanos"

    # Startup chime: gentle major-9th chord arpeggio (C5 - E5 - G5 - D6)
    startup = [0.0] * int(1.6 * sr)
    for f, t, d, v in [
        (523.25, 0.00, 1.3, 0.18),
        (659.25, 0.11, 1.2, 0.16),
        (783.99, 0.22, 1.1, 0.16),
        (1174.66, 0.34, 1.2, 0.14),
    ]:
        mix_at(startup, synth_note(f, d, sr, v, 3.2), t, sr)
    write_wav(sdir / "startup.wav", startup, sr)

    # Notification ping
    notif = [0.0] * int(0.45 * sr)
    mix_at(notif, synth_note(880.0, 0.28, sr, 0.20, 7.0), 0.0, sr)
    mix_at(notif, synth_note(1318.5, 0.35, sr, 0.16, 6.5), 0.09, sr)
    write_wav(sdir / "notification.wav", notif, sr)

    # Error pulse
    err = [0.0] * int(0.38 * sr)
    mix_at(err, synth_note(220.0, 0.18, sr, 0.22, 9.0), 0.0, sr)
    mix_at(err, synth_note(185.0, 0.22, sr, 0.22, 8.0), 0.14, sr)
    write_wav(sdir / "error.wav", err, sr)

    # Screenshot click
    snap = []
    for i in range(int(0.11 * sr)):
        t = i / sr
        env = math.exp(-55.0 * t)
        snap.append((math.sin(2 * math.pi * 1800 * t) * 0.5 + math.sin(2 * math.pi * 420 * t) * 0.5) * env * 0.28)
    write_wav(sdir / "screenshot.wav", snap, sr)

    # Soft click
    clk = synth_note(720.0, 0.06, sr, 0.12, 35.0)
    write_wav(sdir / "click.wav", clk, sr)


def main():
    ensure_dirs()
    write_app_icons()
    draw_wallpaper(BRAND / "backgrounds/sanos/sanos-light.png", "light")
    draw_wallpaper(BRAND / "backgrounds/sanos/sanos-dark.png", "dark")
    draw_wallpaper(BRAND / "backgrounds/sanos/sanos-aurora.png", "aurora")
    draw_wallpaper(BRAND / "backgrounds/sanos/sanos-minimal.png", "minimal")
    draw_wallpaper(BRAND / "grub/themes/sanos/background.png", "dark", 1280, 720)
    generate_sounds()
    print("Generated SanOS branding assets successfully.")


if __name__ == "__main__":
    main()
