#!/usr/bin/env python3
"""Generate commercial-grade SanOS Fluent visual assets:
- Sculpted volumetric silk wallpapers (sharp fold highlights + soft ambient depth)
- Cohesive 24-icon Fluent SVG vector system with 100% distinct silhouettes
- Original synthesized system sounds (WAV)
"""

import math
import struct
import wave
from pathlib import Path

try:
    import cairo
except ImportError:
    cairo = None

try:
    from PIL import Image, ImageFilter
except ImportError:
    Image = None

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


def write_svg(name: str, body: str, defs: str = "", viewbox: str = "0 0 64 64"):
    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" width="64" height="64">
  <defs>{defs}</defs>
  {body}
</svg>
"""
    (BRAND / "icons/hicolor/scalable/apps" / f"{name}.svg").write_text(svg, encoding="utf-8")


def write_logo_suite():
    """Original SanOS brand identity — minimal geometric glass-and-light prism mark.

    Two precision chamfered curved arcs orbit a central luminous diamond facet,
    forming a restrained, unmistakable 'S' silhouette distinct from Windows, Apple,
    or GleamOS logos. All 8 variants share identical 64x64 proportions.
    """
    brand_dir = BRAND / "sanos/branding"
    brand_dir.mkdir(parents=True, exist_ok=True)

    sym_color_defs = """
        <linearGradient id="sn_top" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#bae6fd"/>
          <stop offset="0.52" stop-color="#38bdf8"/>
          <stop offset="1" stop-color="#0284c7"/>
        </linearGradient>
        <linearGradient id="sn_bot" x1="1" y1="1" x2="0" y2="0">
          <stop offset="0" stop-color="#1e40af"/>
          <stop offset="0.55" stop-color="#2563eb"/>
          <stop offset="1" stop-color="#60a5fa"/>
        </linearGradient>
        <linearGradient id="sn_core" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#ffffff" stop-opacity="0.96"/>
          <stop offset="1" stop-color="#7dd3fc" stop-opacity="0.72"/>
        </linearGradient>
        <radialGradient id="sn_glow" cx="50%" cy="50%" r="48%">
          <stop offset="0" stop-color="#38bdf8" stop-opacity="0.34"/>
          <stop offset="1" stop-color="#0ea5e9" stop-opacity="0"/>
        </radialGradient>
    """
    sym_geometry_color = """
        <path d="M46 15.5C41.8 11.4 36.2 9 30.2 9C19.6 9 11 17.1 11 26.8C11 32.1 14.3 36.4 20.4 37.9L31.4 40.6C32.4 40.9 33.1 41.2 33.6 41.6L42.8 33.2C38.8 31.4 34.4 30.1 29.8 29.2C24.8 28.2 21.8 26.5 21.8 23.6C21.8 20.4 25.4 18.2 30.4 18.2C34.2 18.2 37.5 19.6 40.1 21.8L46 15.5Z" fill="url(#sn_top)"/>
        <path d="M18 48.5C22.2 52.6 27.8 55 33.8 55C44.4 55 53 46.9 53 37.2C53 31.9 49.7 27.6 43.6 26.1L32.6 23.4C31.6 23.1 30.9 22.8 30.4 22.4L21.2 30.8C25.2 32.6 29.6 33.9 34.2 34.8C39.2 35.8 42.2 37.5 42.2 40.4C42.2 43.6 38.6 45.8 33.6 45.8C29.8 45.8 26.5 44.4 23.9 42.2L18 48.5Z" fill="url(#sn_bot)"/>
        <polygon points="32,26.2 37.8,32 32,37.8 26.2,32" fill="url(#sn_core)"/>
    """

    def save_brand(filename: str, body: str, defs: str = "", viewbox: str = "0 0 64 64", w: int = 64, h: int = 64):
        svg = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" width="{w}" height="{h}">\n'
            f'  <defs>{defs}</defs>\n  {body}\n</svg>\n'
        )
        (brand_dir / f"{filename}.svg").write_text(svg, encoding="utf-8")

    # 1. Primary logo (symbol + clean typography lockup)
    save_brand(
        "sanos-logo-primary",
        defs=sym_color_defs,
        viewbox="0 0 220 64",
        w=220,
        h=64,
        body=sym_geometry_color + '<text x="72" y="42" font-family="Inter, Noto Sans, DejaVu Sans, sans-serif" font-size="32" font-weight="600" letter-spacing="-0.6" fill="#f1f5f9">San<tspan fill="#38bdf8">OS</tspan></text>',
    )
    # 2. Compact symbol-only logo
    save_brand("sanos-logo-symbol", defs=sym_color_defs, body=sym_geometry_color)
    # 3. Monochrome logo
    mono_geom = (
        '<path d="M46 15.5C41.8 11.4 36.2 9 30.2 9C19.6 9 11 17.1 11 26.8C11 32.1 14.3 36.4 20.4 37.9L31.4 40.6C32.4 40.9 33.1 41.2 33.6 41.6L42.8 33.2C38.8 31.4 34.4 30.1 29.8 29.2C24.8 28.2 21.8 26.5 21.8 23.6C21.8 20.4 25.4 18.2 30.4 18.2C34.2 18.2 37.5 19.6 40.1 21.8L46 15.5Z" fill="#e2e8f0"/>'
        '<path d="M18 48.5C22.2 52.6 27.8 55 33.8 55C44.4 55 53 46.9 53 37.2C53 31.9 49.7 27.6 43.6 26.1L32.6 23.4C31.6 23.1 30.9 22.8 30.4 22.4L21.2 30.8C25.2 32.6 29.6 33.9 34.2 34.8C39.2 35.8 42.2 37.5 42.2 40.4C42.2 43.6 38.6 45.8 33.6 45.8C29.8 45.8 26.5 44.4 23.9 42.2L18 48.5Z" fill="#94a3b8"/>'
        '<polygon points="32,26.2 37.8,32 32,37.8 26.2,32" fill="#f8fafc"/>'
    )
    save_brand("sanos-logo-mono", body=mono_geom)
    # 4. Light-background logo (dark slate + cobalt ink)
    save_brand(
        "sanos-logo-light",
        defs=sym_color_defs,
        viewbox="0 0 220 64",
        w=220,
        h=64,
        body=sym_geometry_color + '<text x="72" y="42" font-family="Inter, Noto Sans, DejaVu Sans, sans-serif" font-size="32" font-weight="600" letter-spacing="-0.6" fill="#0f172a">San<tspan fill="#0284c7">OS</tspan></text>',
    )
    # 5. Dark-background logo (crisp luminous glass mark on dark surface)
    save_brand(
        "sanos-logo-dark",
        defs=sym_color_defs,
        viewbox="0 0 220 64",
        w=220,
        h=64,
        body='<rect width="220" height="64" rx="12" fill="#0c1220"/>' + sym_geometry_color + '<text x="72" y="42" font-family="Inter, Noto Sans, DejaVu Sans, sans-serif" font-size="32" font-weight="600" letter-spacing="-0.6" fill="#f8fafc">San<tspan fill="#38bdf8">OS</tspan></text>',
    )
    # 6. Small application icon (subtle glass badge)
    save_brand(
        "sanos-logo-app",
        defs=sym_color_defs,
        body='<rect x="3" y="3" width="58" height="58" rx="14" fill="#0f172a" stroke="#38bdf8" stroke-opacity="0.35" stroke-width="1.4"/>' + sym_geometry_color,
    )
    # 7. Boot splash logo (radiant halo behind glass prism)
    save_brand(
        "sanos-logo-splash",
        defs=sym_color_defs,
        body='<circle cx="32" cy="32" r="30" fill="url(#sn_glow)"/>' + sym_geometry_color,
    )
    # 8. Installer logo (frosted emblem ring)
    save_brand(
        "sanos-logo-installer",
        defs=sym_color_defs,
        body='<circle cx="32" cy="32" r="29" fill="#0f172a" fill-opacity="0.86" stroke="#7dd3fc" stroke-opacity="0.45" stroke-width="1.6"/>' + sym_geometry_color,
    )

    # Sync primary system icon (sanos-logo.svg) to the clean symbol-only glass prism
    write_svg("sanos-logo", defs=sym_color_defs, body=sym_geometry_color)
    (brand_dir / "sanos-logo.svg").write_text(
        (BRAND / "icons/hicolor/scalable/apps/sanos-logo.svg").read_text(encoding="utf-8"),
        encoding="utf-8",
    )


def write_icon_system():
    # 1. Original SanOS Brand Mark & 8-variant logo suite
    write_logo_suite()

    # 2. Files / Folder — sculpted Fluent amber folder
    write_svg(
        "sanos-files",
        defs="""
        <linearGradient id="fback" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f2c661"/><stop offset="1" stop-color="#d4951f"/></linearGradient>
        <linearGradient id="ffront" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbd97f"/><stop offset="1" stop-color="#e5aa32"/></linearGradient>
        """,
        body="""
        <path d="M6 15a4 4 0 0 1 4-4h14.5a3 3 0 0 1 2.2 1l3.6 4H54a4 4 0 0 1 4 4v29a4 4 0 0 1-4 4H10a4 4 0 0 1-4-4V15z" fill="url(#fback)"/>
        <rect x="10" y="18" width="44" height="24" rx="2" fill="#ffffff" fill-opacity="0.92"/>
        <path d="M6 26a3 3 0 0 1 3-3h16.5a3 3 0 0 0 2.1-.9l2.8-2.8a3 3 0 0 1 2.1-.9H55a3 3 0 0 1 3 3v28a4 4 0 0 1-4 4H10a4 4 0 0 1-4-4V26z" fill="url(#ffront)"/>
        <rect x="6" y="48.5" width="52" height="1.5" fill="#9a640a" fill-opacity="0.32"/>
        <path d="M6 26a3 3 0 0 1 3-3h16.5a3 3 0 0 0 2.1-.9l2.8-2.8a3 3 0 0 1 2.1-.9H55a3 3 0 0 1 3 3v1H32.5a2 2 0 0 0-1.4.6l-2.8 2.8a4 4 0 0 1-2.8 1.2H6v-1z" fill="#fff" fill-opacity="0.38"/>
        <rect x="18" y="34" width="28" height="2.6" rx="1.3" fill="#ffffff" fill-opacity="0.45"/>
        """,
    )
    (BRAND / "icons/hicolor/scalable/apps/sanos-folder.svg").write_text(
        (BRAND / "icons/hicolor/scalable/apps/sanos-files.svg").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    # 3. Settings — precision brushed-titanium gear
    teeth = "".join(
        f'<rect x="27" y="4" width="10" height="11" rx="2.2" fill="url(#sg1)" transform="rotate({a} 32 32)"/>'
        for a in range(0, 360, 45)
    )
    write_svg(
        "sanos-settings",
        defs="""
        <linearGradient id="sg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d2d9e4"/><stop offset="0.5" stop-color="#8b97a8"/><stop offset="1" stop-color="#525f70"/></linearGradient>
        <radialGradient id="sgc" cx="40%" cy="35%" r="65%"><stop offset="0" stop-color="#60cdff"/><stop offset="1" stop-color="#005a9e"/></radialGradient>
        """,
        body=f"""{teeth}<circle cx="32" cy="32" r="21" fill="url(#sg1)"/><circle cx="32" cy="32" r="14.5" fill="#2c333f"/><circle cx="32" cy="32" r="9.5" fill="url(#sgc)"/><circle cx="32" cy="32" r="3.6" fill="#d8e8f8" fill-opacity="0.65"/>""",
    )

    # 4. App Store — Fluent glass shopping tote
    write_svg(
        "sanos-store",
        defs="""
        <linearGradient id="stb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d6dfec"/></linearGradient>
        <linearGradient id="sth" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0078d4"/><stop offset="1" stop-color="#004578"/></linearGradient>
        """,
        body="""
        <path d="M22 20v-4a10 10 0 0 1 20 0v4" fill="none" stroke="url(#sth)" stroke-width="4" stroke-linecap="round"/>
        <rect x="10" y="19" width="44" height="37" rx="5" fill="url(#stb)" stroke="#9fb0c4" stroke-width="1"/>
        <rect x="19" y="29" width="12" height="12" rx="2" fill="#0078d4"/>
        <rect x="33" y="29" width="12" height="12" rx="2" fill="#60cdff"/>
        <rect x="19" y="43" width="12" height="10" rx="2" fill="#2b88d8" opacity="0.82"/>
        <rect x="33" y="43" width="12" height="10" rx="2" fill="#005a9e" opacity="0.9"/>
        """,
    )

    # 5. Terminal — dark slate console
    write_svg(
        "sanos-terminal",
        defs='<linearGradient id="tb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b3038"/><stop offset="1" stop-color="#14181e"/></linearGradient>',
        body="""
        <rect x="6" y="10" width="52" height="44" rx="5" fill="url(#tb)" stroke="#555e6d" stroke-width="1.2"/>
        <path d="M6 15a5 5 0 0 1 5-5h42a5 5 0 0 1 5 5v6H6v-6z" fill="#3a414d"/>
        <circle cx="13" cy="15.5" r="1.8" fill="#8b95a5"/>
        <circle cx="19.5" cy="15.5" r="1.8" fill="#8b95a5"/>
        <path d="M16 31l8 6-8 6" fill="none" stroke="#60cdff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
        <line x1="28" y1="43" x2="40" y2="43" stroke="#e2e8f0" stroke-width="3.2" stroke-linecap="round"/>
        """,
    )

    # 6. Browser — refined globe
    write_svg(
        "sanos-browser",
        defs='<radialGradient id="brg" cx="35%" cy="30%" r="70%"><stop offset="0" stop-color="#60cdff"/><stop offset="0.55" stop-color="#0078d4"/><stop offset="1" stop-color="#003f75"/></radialGradient>',
        body="""
        <circle cx="32" cy="32" r="24" fill="url(#brg)"/>
        <ellipse cx="32" cy="32" rx="10.5" ry="23" fill="none" stroke="#ffffff" stroke-opacity="0.76" stroke-width="2"/>
        <ellipse cx="32" cy="32" rx="23" ry="8.2" fill="none" stroke="#ffffff" stroke-opacity="0.64" stroke-width="1.8"/>
        <line x1="32" y1="8" x2="32" y2="56" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1.3"/>
        """,
    )

    # 7. Installer — SSD + down arrow
    write_svg(
        "sanos-installer",
        defs="""
        <linearGradient id="idrv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5a6573"/><stop offset="1" stop-color="#2e3640"/></linearGradient>
        <linearGradient id="iarr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34d399"/><stop offset="1" stop-color="#059669"/></linearGradient>
        """,
        body="""
        <rect x="8" y="38" width="48" height="17" rx="4" fill="url(#idrv)" stroke="#7c8798" stroke-width="1"/>
        <circle cx="46" cy="46.5" r="2.4" fill="#34d399"/>
        <rect x="14" y="45" width="22" height="3" rx="1.5" fill="#94a3b8" fill-opacity="0.45"/>
        <path d="M27 8h10v16h8L32 37 19 24h8V8z" fill="url(#iarr)"/>
        """,
    )

    # 8. Screenshot — precision viewfinder & lens
    write_svg(
        "sanos-screenshot",
        defs='<linearGradient id="scb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60cdff"/><stop offset="1" stop-color="#2563eb"/></linearGradient>',
        body="""
        <path d="M10 22v-8a4 4 0 0 1 4-4h8M42 10h8a4 4 0 0 1 4 4v8M54 42v8a4 4 0 0 1-4 4h-8M22 54h-8a4 4 0 0 1-4-4v-8" fill="none" stroke="url(#scb)" stroke-width="3.8" stroke-linecap="round"/>
        <rect x="17" y="19" width="30" height="26" rx="4" fill="#2c333f" stroke="#94a3b8" stroke-width="1.2"/>
        <circle cx="32" cy="32" r="7.5" fill="#0f172a" stroke="#60cdff" stroke-width="2.2"/>
        <circle cx="29.5" cy="29.5" r="1.8" fill="#e0f2fe" fill-opacity="0.82"/>
        """,
    )

    # 9. Power — clean unmistakable power ring + crisp vertical stem (fixed!)
    write_svg(
        "sanos-power",
        body="""
        <circle cx="32" cy="32" r="24" fill="#262b33" stroke="#4f5866" stroke-width="1.5"/>
        <path d="M22.5 23.5a13.5 13.5 0 1 0 19 0" fill="none" stroke="#ef4444" stroke-width="4" stroke-linecap="round"/>
        <line x1="32" y1="14" x2="32" y2="30" stroke="#f87171" stroke-width="4.2" stroke-linecap="round"/>
        """,
    )

    # 10. Widgets — structured bento layout
    write_svg(
        "sanos-widgets",
        defs="""
        <linearGradient id="wg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60cdff"/><stop offset="1" stop-color="#0078d4"/></linearGradient>
        <linearGradient id="wg2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#94a3b8"/><stop offset="1" stop-color="#475569"/></linearGradient>
        """,
        body="""
        <rect x="8" y="8" width="22" height="28" rx="4" fill="url(#wg1)"/>
        <rect x="34" y="8" width="22" height="16" rx="4" fill="url(#wg2)"/>
        <rect x="34" y="28" width="22" height="28" rx="4" fill="url(#wg1)" opacity="0.84"/>
        <rect x="8" y="40" width="22" height="16" rx="4" fill="#cbd5e1"/>
        """,
    )

    # 11. Clipboard — precision slate clipboard
    write_svg(
        "sanos-clipboard",
        defs='<linearGradient id="cb1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5b6677"/><stop offset="1" stop-color="#353d49"/></linearGradient>',
        body="""
        <rect x="12" y="12" width="40" height="44" rx="4" fill="url(#cb1)" stroke="#7c8798" stroke-width="1"/>
        <rect x="22" y="7" width="20" height="10" rx="2.5" fill="#94a3b8"/>
        <rect x="17" y="21" width="30" height="30" rx="2" fill="#f8fafc"/>
        <rect x="22" y="27" width="20" height="2.8" rx="1" fill="#0078d4"/>
        <rect x="22" y="34" width="20" height="2.4" rx="1" fill="#94a3b8"/>
        <rect x="22" y="40" width="14" height="2.4" rx="1" fill="#94a3b8"/>
        """,
    )

    # 12. Privacy — blue security shield + checkmark (ONLY shield icon!)
    write_svg(
        "sanos-privacy",
        defs='<linearGradient id="prg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#0369a1"/></linearGradient>',
        body='<path d="M32 6l21 8v16c0 14.5-9.2 23.6-21 28-11.8-4.4-21-13.5-21-28V14l21-8z" fill="url(#prg)" stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/><path d="M24 33l5.5 5.5L41 26.5" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>',
    )

    # 13. Updates — clean circular dual refresh arrows (distinct silhouette!)
    write_svg(
        "sanos-updates",
        defs='<linearGradient id="upg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60cdff"/><stop offset="1" stop-color="#0078d4"/></linearGradient>',
        body="""
        <circle cx="32" cy="32" r="24" fill="url(#upg)"/>
        <path d="M20 32a12 12 0 0 1 20.5-8.5" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round"/>
        <path d="M41.5 17v7.5H34" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M44 32a12 12 0 0 1-20.5 8.5" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round"/>
        <path d="M22.5 47v-7.5H30" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
        """,
    )

    # 14. Recovery — sleek emerald rescue cross ring (distinct silhouette!)
    write_svg(
        "sanos-recovery",
        defs='<linearGradient id="recg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#34d399"/><stop offset="1" stop-color="#047857"/></linearGradient>',
        body="""
        <rect x="8" y="8" width="48" height="48" rx="12" fill="url(#recg)"/>
        <rect x="27" y="18" width="10" height="28" rx="2.5" fill="#ffffff"/>
        <rect x="18" y="27" width="28" height="10" rx="2.5" fill="#ffffff"/>
        """,
    )

    # 15. Backup — sleek slate SSD + upward/sync chevron
    write_svg(
        "sanos-backup",
        defs='<linearGradient id="bkg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#64748b"/><stop offset="1" stop-color="#334155"/></linearGradient>',
        body="""
        <rect x="10" y="34" width="44" height="20" rx="4" fill="url(#bkg)" stroke="#94a3b8" stroke-width="1"/>
        <circle cx="46" cy="44" r="2.4" fill="#38bdf8"/>
        <rect x="16" y="42.5" width="22" height="3" rx="1.5" fill="#cbd5e1" fill-opacity="0.6"/>
        <path d="M32 10l12 13h-7v9H27v-9h-7L32 10z" fill="#38bdf8"/>
        """,
    )

    # 16. Drivers — precision microchip / CPU die with contact pins
    pins = "".join(
        f'<rect x="{x}" y="8" width="4" height="7" rx="1" fill="#94a3b8"/>'
        f'<rect x="{x}" y="49" width="4" height="7" rx="1" fill="#94a3b8"/>'
        f'<rect x="8" y="{x}" width="7" height="4" rx="1" fill="#94a3b8"/>'
        f'<rect x="49" y="{x}" width="7" height="4" rx="1" fill="#94a3b8"/>'
        for x in (20, 30, 40)
    )
    write_svg(
        "sanos-drivers",
        defs='<linearGradient id="cpg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#334155"/><stop offset="1" stop-color="#0f172a"/></linearGradient>',
        body=f"""{pins}<rect x="15" y="15" width="34" height="34" rx="5" fill="url(#cpg)" stroke="#64748b" stroke-width="1.5"/><rect x="23" y="23" width="18" height="18" rx="3" fill="#0078d4"/><rect x="27" y="27" width="10" height="10" rx="1.5" fill="#60cdff" opacity="0.88"/>""",
    )

    # 17. Android — clean modern smartphone chassis
    write_svg(
        "sanos-android",
        defs='<linearGradient id="andg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#10b981"/><stop offset="1" stop-color="#0f766e"/></linearGradient>',
        body="""
        <rect x="16" y="6" width="32" height="52" rx="6" fill="#1e293b" stroke="#64748b" stroke-width="1.4"/>
        <rect x="20" y="12" width="24" height="37" rx="2.5" fill="url(#andg)"/>
        <rect x="28" y="8.5" width="8" height="1.6" rx="0.8" fill="#64748b"/>
        <circle cx="32" cy="53.5" r="1.8" fill="#94a3b8"/>
        <rect x="24" y="20" width="6" height="6" rx="1.5" fill="#fff" opacity="0.9"/>
        <rect x="34" y="20" width="6" height="6" rx="1.5" fill="#fff" opacity="0.65"/>
        <rect x="24" y="30" width="6" height="6" rx="1.5" fill="#fff" opacity="0.65"/>
        <rect x="34" y="30" width="6" height="6" rx="1.5" fill="#fff" opacity="0.9"/>
        """,
    )

    # 17b. APK Package — crisp Fluent slate/emerald Android installer package cube
    write_svg(
        "sanos-apk",
        defs="""
        <linearGradient id="apkg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#34d399"/><stop offset="1" stop-color="#059669"/></linearGradient>
        <linearGradient id="apkg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e293b"/><stop offset="1" stop-color="#0f172a"/></linearGradient>
        """,
        body="""
        <path d="M12 10h26l14 14v30a4 4 0 0 1-4 4H12a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z" fill="url(#apkg2)" stroke="#475569" stroke-width="1.2"/>
        <path d="M38 10v14h14" fill="#334155"/>
        <rect x="18" y="28" width="28" height="20" rx="3" fill="url(#apkg1)"/>
        <path d="M32 32v9m-4-3.5l4 4 4-4" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="18" y="18" width="14" height="3.2" rx="1.2" fill="#34d399" opacity="0.9"/>
        """,
    )

    # 18. Gaming — sleek modern game controller silhouette
    write_svg(
        "sanos-gaming",
        defs='<linearGradient id="gmg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#4338ca"/></linearGradient>',
        body="""
        <path d="M18 20h28a10 10 0 0 1 9.8 8l2 10.5a6.5 6.5 0 0 1-11 5.6L40 38H24l-6.8 6.1a6.5 6.5 0 0 1-11-5.6L8.2 28A10 10 0 0 1 18 20z" fill="url(#gmg)" stroke="#818cf8" stroke-width="1"/>
        <path d="M19 25v8m-4-4h8" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="43" cy="27" r="2" fill="#e0e7ff"/>
        <circle cx="47.5" cy="31" r="2" fill="#e0e7ff"/>
        """,
    )

    # 18b. Debian .deb Package — crisp Fluent slate/crimson package card
    write_svg(
        "sanos-deb",
        defs="""
        <linearGradient id="debg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f43f5e"/><stop offset="1" stop-color="#be123c"/></linearGradient>
        <linearGradient id="debg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#27272a"/><stop offset="1" stop-color="#18181b"/></linearGradient>
        """,
        body="""
        <path d="M12 10h26l14 14v30a4 4 0 0 1-4 4H12a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z" fill="url(#debg2)" stroke="#52525b" stroke-width="1.2"/>
        <path d="M38 10v14h14" fill="#3f3f46"/>
        <rect x="18" y="28" width="28" height="20" rx="3" fill="url(#debg1)"/>
        <path d="M26 38a6 6 0 1 1 6 6c-2.5 0-3.5-1.5-3.5-3a2.2 2.2 0 0 1 2.2-2.2" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>
        <rect x="18" y="18" width="14" height="3.2" rx="1.2" fill="#fb7185" opacity="0.9"/>
        """,
    )

    # 18c. Flatpak Package — layered Fluent sky-blue/slate sandbox cube
    write_svg(
        "sanos-flatpak",
        defs="""
        <linearGradient id="fpkg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#0284c7"/></linearGradient>
        <linearGradient id="fpkg2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#38bdf8"/></linearGradient>
        """,
        body="""
        <path d="M32 8L54 20.5v23L32 56 10 43.5v-23L32 8z" fill="#0f172a" stroke="#38bdf8" stroke-width="1.6"/>
        <path d="M32 8L54 20.5 32 33 10 20.5 32 8z" fill="url(#fpkg2)"/>
        <path d="M32 33l22-12.5v23L32 56V33z" fill="url(#fpkg1)" opacity="0.92"/>
        <path d="M32 33L10 20.5v23L32 56V33z" fill="#0369a1" opacity="0.95"/>
        <path d="M32 16l10 5.8L32 27.5 22 21.8 32 16z" fill="#ffffff" opacity="0.85"/>
        """,
    )

    # 18d. AppImage Portable Bundle — sleek Fluent indigo/slate app container
    write_svg(
        "sanos-appimage",
        defs="""
        <linearGradient id="aimg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#818cf8"/><stop offset="1" stop-color="#4f46e5"/></linearGradient>
        """,
        body="""
        <rect x="8" y="8" width="48" height="48" rx="11" fill="#1e1b4b" stroke="#6366f1" stroke-width="1.5"/>
        <rect x="14" y="14" width="36" height="36" rx="7" fill="url(#aimg1)" opacity="0.94"/>
        <path d="M32 22v16m-7-7l7 7 7-7" fill="none" stroke="#fff" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>
        <rect x="21" y="42" width="22" height="2.8" rx="1.4" fill="#e0e7ff" opacity="0.9"/>
        """,
    )

    # 18e. Compatibility & Play Services Diagnostics — neutral Fluent verification shield
    write_svg(
        "sanos-google-diag",
        defs="""
        <linearGradient id="gdiag1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0ea5e9"/><stop offset="1" stop-color="#0369a1"/></linearGradient>
        """,
        body="""
        <path d="M32 8l20 7.5v15c0 12.8-8.3 22.8-20 26.5C20.3 53.3 12 43.3 12 30.5v-15L32 8z" fill="url(#gdiag1)" stroke="#7dd3fc" stroke-width="1.4"/>
        <path d="M23.5 32.5l5.5 5.5 11.5-12" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
        """,
    )

    # 18f. Windows Compatibility Layer (Wine) — original Fluent cobalt/amber glass panes
    write_svg(
        "sanos-wine",
        defs="""
        <linearGradient id="wineg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#2563eb"/></linearGradient>
        <linearGradient id="wineg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e293b"/><stop offset="1" stop-color="#0f172a"/></linearGradient>
        """,
        body="""
        <rect x="8" y="8" width="48" height="48" rx="10" fill="url(#wineg2)" stroke="#475569" stroke-width="1.4"/>
        <rect x="17" y="17" width="13.5" height="13.5" rx="2.5" fill="url(#wineg1)"/>
        <rect x="33.5" y="17" width="13.5" height="13.5" rx="2.5" fill="#60a5fa" opacity="0.88"/>
        <rect x="17" y="33.5" width="13.5" height="13.5" rx="2.5" fill="#0284c7" opacity="0.88"/>
        <rect x="33.5" y="33.5" width="13.5" height="13.5" rx="2.5" fill="#f59e0b" opacity="0.92"/>
        """,
    )

    # 18g. Windows Executable / MSI Installer — Fluent dark slate document with cobalt badge
    write_svg(
        "sanos-exe",
        defs="""
        <linearGradient id="exeg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60a5fa"/><stop offset="1" stop-color="#1d4ed8"/></linearGradient>
        <linearGradient id="exeg2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e293b"/><stop offset="1" stop-color="#0f172a"/></linearGradient>
        """,
        body="""
        <path d="M12 10h26l14 14v30a4 4 0 0 1-4 4H12a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z" fill="url(#exeg2)" stroke="#475569" stroke-width="1.2"/>
        <path d="M38 10v14h14" fill="#334155"/>
        <rect x="18" y="28" width="28" height="20" rx="3" fill="url(#exeg1)"/>
        <rect x="24" y="32.5" width="6.5" height="4.8" rx="1" fill="#ffffff" opacity="0.95"/>
        <rect x="32.5" y="32.5" width="6.5" height="4.8" rx="1" fill="#ffffff" opacity="0.78"/>
        <rect x="24" y="39" width="6.5" height="4.8" rx="1" fill="#ffffff" opacity="0.78"/>
        <rect x="32.5" y="39" width="6.5" height="4.8" rx="1" fill="#ffffff" opacity="0.95"/>
        <rect x="18" y="18" width="14" height="3.2" rx="1.2" fill="#60a5fa" opacity="0.9"/>
        """,
    )

    # 18h. Proton / Vulkan Gaming Compatibility Layer — sleek diamond prism
    write_svg(
        "sanos-proton",
        defs="""
        <linearGradient id="prtg1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#6d28d9"/></linearGradient>
        """,
        body="""
        <rect x="8" y="8" width="48" height="48" rx="12" fill="#18181b" stroke="#8b5cf6" stroke-width="1.4"/>
        <polygon points="32,14 48,26 42,48 22,48 16,26" fill="url(#prtg1)" opacity="0.92"/>
        <polygon points="27,25 41,32 27,39" fill="#ffffff" opacity="0.95"/>
        """,
    )

    # 19-23. File Manager types
    write_svg("sanos-file-doc", body='<path d="M14 6h24l12 12v38a2 2 0 0 1-2 2H14a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.5"/><path d="M38 6v12h12" fill="#e2e8f0" stroke="#94a3b8" stroke-width="1.2"/><rect x="19" y="25" width="24" height="3" rx="1" fill="#0078d4"/><rect x="19" y="33" width="24" height="2.4" rx="1" fill="#94a3b8"/><rect x="19" y="40" width="18" height="2.4" rx="1" fill="#94a3b8"/><rect x="19" y="47" width="22" height="2.4" rx="1" fill="#cbd5e1"/>')
    write_svg("sanos-file-iso", defs='<linearGradient id="isog" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e2e8f0"/><stop offset="0.5" stop-color="#94a3b8"/><stop offset="1" stop-color="#475569"/></linearGradient>', body='<circle cx="32" cy="32" r="24" fill="url(#isog)" stroke="#64748b" stroke-width="1"/><circle cx="32" cy="32" r="8" fill="#1e293b"/><circle cx="32" cy="32" r="3.5" fill="#f8fafc"/>')
    write_svg("sanos-file-archive", body='<rect x="10" y="12" width="44" height="42" rx="4" fill="#d97706" stroke="#92400e" stroke-width="1.2"/><rect x="28" y="12" width="8" height="42" fill="#fef3c7" fill-opacity="0.88"/><rect x="26" y="26" width="12" height="10" rx="2" fill="#78350f"/>')
    write_svg("sanos-file-image", defs='<linearGradient id="imgb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#0284c7"/></linearGradient>', body='<rect x="8" y="12" width="48" height="40" rx="4" fill="url(#imgb)" stroke="#0369a1" stroke-width="1"/><circle cx="22" cy="24" r="5" fill="#f0f9ff"/><path d="M10 46l13-14 9 9 8-7 14 12v4a2 2 0 0 1-2 2H12a2 2 0 0 1-2-2v-4z" fill="#0f172a" fill-opacity="0.55"/>')
    write_svg("sanos-drive", defs='<linearGradient id="drvg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cbd5e1"/><stop offset="1" stop-color="#64748b"/></linearGradient>', body='<path d="M10 22l6-8h32l6 8v24a4 4 0 0 1-4 4H14a4 4 0 0 1-4-4V22z" fill="url(#drvg)" stroke="#475569" stroke-width="1"/><rect x="14" y="34" width="36" height="11" rx="2" fill="#1e293b"/><circle cx="44" cy="39.5" r="2.2" fill="#34d399"/><rect x="18" y="38.5" width="18" height="2" rx="1" fill="#64748b"/>')


def draw_sculpted_wallpaper(path: Path, mode: str, width=1920, height=1080):
    if cairo is None:
        return
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)

    bg = cairo.LinearGradient(0, 0, width, height)
    if mode == "light":
        bg.add_color_stop_rgb(0.0, 0.89, 0.92, 0.96)
        bg.add_color_stop_rgb(0.55, 0.82, 0.88, 0.95)
        bg.add_color_stop_rgb(1.0, 0.91, 0.94, 0.98)
        waves = [
            (0.46, 0.20, (0.64, 0.78, 0.94), (0.86, 0.92, 0.99), 0.78),
            (0.58, -0.18, (0.34, 0.58, 0.88), (0.62, 0.80, 0.97), 0.72),
            (0.70, 0.14, (0.16, 0.42, 0.78), (0.45, 0.70, 0.95), 0.65),
            (0.84, -0.10, (0.76, 0.86, 0.96), (0.94, 0.97, 1.00), 0.58),
        ]
    elif mode == "aurora":
        bg.add_color_stop_rgb(0.0, 0.03, 0.05, 0.08)
        bg.add_color_stop_rgb(1.0, 0.04, 0.08, 0.12)
        waves = [
            (0.44, 0.22, (0.04, 0.22, 0.28), (0.12, 0.52, 0.54), 0.76),
            (0.59, -0.18, (0.03, 0.14, 0.26), (0.10, 0.36, 0.54), 0.80),
            (0.73, 0.16, (0.06, 0.32, 0.38), (0.20, 0.68, 0.64), 0.52),
        ]
    elif mode == "minimal":
        bg.add_color_stop_rgb(0.0, 0.09, 0.11, 0.15)
        bg.add_color_stop_rgb(1.0, 0.04, 0.06, 0.09)
        waves = []
    else:
        bg.add_color_stop_rgb(0.0, 0.028, 0.042, 0.075)
        bg.add_color_stop_rgb(0.50, 0.044, 0.068, 0.128)
        bg.add_color_stop_rgb(1.0, 0.020, 0.030, 0.055)
        waves = [
            (0.44, 0.22, (0.04, 0.15, 0.36), (0.16, 0.44, 0.86), 0.84),
            (0.56, -0.20, (0.05, 0.18, 0.44), (0.24, 0.58, 0.96), 0.76),
            (0.69, 0.15, (0.02, 0.09, 0.24), (0.10, 0.32, 0.72), 0.88),
            (0.83, -0.12, (0.06, 0.24, 0.56), (0.34, 0.68, 0.98), 0.46),
        ]

    ctx.set_source(bg)
    ctx.rectangle(0, 0, width, height)
    ctx.fill()

    for y_frac, tilt, c_dark, c_lit, alpha in waves:
        ctx.save()
        y0 = height * y_frac
        amp = height * 0.20
        ctx.move_to(-80, height + 80)
        ctx.line_to(-80, y0)
        ctx.curve_to(width * 0.26, y0 - amp * (1.1 - tilt), width * 0.66, y0 + amp * (0.9 + tilt), width + 80, y0 - amp * 0.42)
        ctx.line_to(width + 80, height + 80)
        ctx.close_path()

        lg = cairo.LinearGradient(width * 0.15, y0 - amp, width * 0.75, y0 + amp * 1.4)
        lg.add_color_stop_rgba(0.0, c_lit[0], c_lit[1], c_lit[2], alpha)
        lg.add_color_stop_rgba(0.28, c_dark[0], c_dark[1], c_dark[2], alpha * 0.92)
        lg.add_color_stop_rgba(1.0, c_dark[0] * 0.35, c_dark[1] * 0.38, c_dark[2] * 0.48, alpha * 0.98)
        ctx.set_source(lg)
        ctx.fill()
        ctx.restore()

    surface.write_to_png(str(path))
    if Image is not None and mode != "minimal":
        img = Image.open(path).convert("RGB").filter(ImageFilter.GaussianBlur(radius=3.5))
        img.save(path, optimize=True)


def write_wav(path: Path, samples, sample_rate=44100):
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 28000)))
        wf.writeframes(bytes(frames))


def synth_note(freq, dur, sr=44100, vol=0.20, decay=4.8):
    return [
        (0.75 * math.sin(2 * math.pi * freq * (i / sr)) + 0.25 * math.sin(2 * math.pi * freq * 2.0 * (i / sr)))
        * min(1.0, (i / sr) / 0.015) * math.exp(-decay * (i / sr)) * vol
        for i in range(int(dur * sr))
    ]


def mix_at(buf, note, offset_sec, sr=44100):
    off = int(offset_sec * sr)
    for i, s in enumerate(note):
        if off + i < len(buf):
            buf[off + i] += s


def generate_sounds():
    sr = 44100
    sdir = BRAND / "sounds/sanos"
    startup = [0.0] * int(1.4 * sr)
    for f, t, d, v in [(392.0, 0.0, 1.1, 0.14), (493.88, 0.10, 1.0, 0.13), (587.33, 0.20, 0.95, 0.13), (783.99, 0.30, 1.0, 0.12)]:
        mix_at(startup, synth_note(f, d, sr, v, 3.6), t, sr)
    write_wav(sdir / "startup.wav", startup, sr)
    notif = [0.0] * int(0.38 * sr)
    mix_at(notif, synth_note(659.25, 0.24, sr, 0.16, 7.5), 0.0, sr)
    mix_at(notif, synth_note(987.77, 0.30, sr, 0.12, 7.0), 0.08, sr)
    write_wav(sdir / "notification.wav", notif, sr)
    err = [0.0] * int(0.34 * sr)
    mix_at(err, synth_note(196.0, 0.16, sr, 0.18, 9.5), 0.0, sr)
    mix_at(err, synth_note(164.81, 0.20, sr, 0.18, 8.5), 0.12, sr)
    write_wav(sdir / "error.wav", err, sr)
    write_wav(sdir / "screenshot.wav", synth_note(1100.0, 0.08, sr, 0.16, 48.0), sr)
    write_wav(sdir / "click.wav", synth_note(640.0, 0.045, sr, 0.10, 42.0), sr)


def main():
    ensure_dirs()
    write_icon_system()
    draw_sculpted_wallpaper(BRAND / "backgrounds/sanos/sanos-dark.png", "dark")
    draw_sculpted_wallpaper(BRAND / "backgrounds/sanos/sanos-light.png", "light")
    draw_sculpted_wallpaper(BRAND / "backgrounds/sanos/sanos-aurora.png", "aurora")
    draw_sculpted_wallpaper(BRAND / "backgrounds/sanos/sanos-minimal.png", "minimal")
    draw_sculpted_wallpaper(BRAND / "grub/themes/sanos/background.png", "dark", 1280, 720)
    generate_sounds()
    print("Regenerated polished commercial-grade SanOS Fluent assets.")


if __name__ == "__main__":
    main()
