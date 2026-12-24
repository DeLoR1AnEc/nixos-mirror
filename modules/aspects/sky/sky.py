#!/usr/bin/env python3
"""Live sky wallpaper: the real sky over SKY_LAT/SKY_LON, redrawn and handed to Noctalia.

Layers on their own schedules:
  base        stars, Milky Way, constellations, Moon, planets, twilight, weather   every BASE_EVERY s
  satellites  drawn over the cached base                                          every SAT_EVERY s, only while one is up
Network (cached, optional): satellite elements from CelesTrak, weather from Open-Meteo.

  sky.py                          run as a service (systemd user unit `sky`)
  sky.py --once out.png [--at 2026-12-25T21:00] [--style ascii]   render one frame, no Noctalia
"""

import argparse
import csv
import json
import math
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cairo
import numpy as np
from skyfield import almanac
from skyfield.api import EarthSatellite, Star, load, load_file, wgs84

BASE_EVERY = 120  # s; stars drift ~1-2 px/min on screen
SAT_EVERY = 5  # s; the ISS overhead moves ~1 deg/s
TLE_EVERY = 6 * 3600  # CelesTrak asks for no more than every 2 h
WEATHER_EVERY = 15 * 60  # Open-Meteo's own update interval
# NORAD catalog number: label. Hubble (20580) is left out: at 28.5° inclination it never
# rises above the horizon at Lublin's latitude.
SATELLITES = {25544: "ISS", 48274: "CSS"}
PLANETS = {  # name: (ephemeris key, typical magnitude)
    "VENUS": ("venus", -4.2),
    "JUPITER": ("jupiter barycenter", -2.4),
    "MARS": ("mars", 0.5),
    "SATURN": ("saturn barycenter", 0.7),
    "MERCURY": ("mercury", 0.0),
}

env = os.environ
LAT, LON = float(env["SKY_LAT"]), float(env["SKY_LON"])
PLACE = env.get("SKY_PLACE", "")
W, H = (int(v) for v in env.get("SKY_SIZE", "1920x1080").split("x"))
FONT = env.get("SKY_FONT", "Maple Mono NF")
WEATHER = env.get("SKY_WEATHER", "1") == "1"
CACHE = Path(env.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "sky"


# ── Colors (OKLCH, one blue hue for the sky) ─────────────────────────────────
def oklch(L, C, h, a=1.0):
    ar, br = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l_ = (L + 0.3963377774 * ar + 0.2158037573 * br) ** 3
    m_ = (L - 0.1055613458 * ar - 0.0638541728 * br) ** 3
    s_ = (L - 0.0894841775 * ar - 1.2914855480 * br) ** 3
    lin = (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )
    g = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return tuple(min(1, max(0, g(max(0, v)))) for v in lin) + (a,)


HUE = 265
SKY = (0.155, 0.022, HUE)
SURFACE = oklch(0.195, 0.026, HUE)
RAISED = oklch(0.240, 0.030, HUE)
LINE = oklch(0.320, 0.032, HUE)
DIM = oklch(0.700, 0.025, HUE)
TEXT = oklch(0.915, 0.012, HUE)
GOLD = oklch(0.810, 0.115, 80)
GOLD_DIM = oklch(0.620, 0.090, 75)
ALERT = oklch(0.700, 0.150, 32)


def sky_color(sun_alt, moon_glow):
    """Background from the real Sun: night, twilight, day; a bright Moon lifts it a little."""
    stops = [(-18, 0.155, 0.022), (-12, 0.19, 0.03), (-6, 0.27, 0.04), (0, 0.40, 0.05), (10, 0.50, 0.05)]
    s = min(max(sun_alt, stops[0][0]), stops[-1][0])
    for (a0, l0, c0), (a1, l1, c1) in zip(stops, stops[1:]):
        if a0 <= s <= a1:
            f = (s - a0) / (a1 - a0)
            return oklch(l0 + f * (l1 - l0) + moon_glow, c0 + f * (c1 - c0), HUE)


def limiting_mag(sun_alt, cloud, moon_illum_up):
    """Faintest magnitude shown: 6.5 on a dark night, down to nothing in daylight or overcast."""
    lim = float(np.interp(sun_alt, [-18, -12, -6, 0, 5], [6.5, 4.5, 1.5, -2.0, -4.5]))
    return lim - 1.5 * moon_illum_up - 7.0 * cloud**1.5


# ── Data ─────────────────────────────────────────────────────────────────────
ts = load.timescale(builtin=True)
eph = load_file(env["SKY_EPHEMERIS"])
earth, sun, moon = eph["earth"], eph["sun"], eph["moon"]
site = wgs84.latlon(LAT, LON)
here = earth + site


def load_stars():
    hip, ra, dec, mag, ci, name = [], [], [], [], [], []
    with open(env["SKY_STARS"]) as f:
        for r in csv.DictReader(f):
            hip.append(int(r["hip"]) if r["hip"] else -1)
            ra.append(float(r["ra"]))
            dec.append(float(r["dec"]))
            mag.append(float(r["mag"]))
            ci.append(float(r["ci"]) if r["ci"] else 0.6)
            name.append(r["proper"])
    mag, ci = np.array(mag), np.array(ci)
    # B-V color index → a faint real tint: blue-white hot stars to orange cool ones.
    t = np.clip((ci + 0.3) / 2.0, 0, 1)
    tint = [oklch(0.93, 0.012 + 0.05 * abs(x - 0.3) / 0.7, 250 - 185 * x) for x in t]
    return Star(ra_hours=np.array(ra), dec_degrees=np.array(dec)), {h: i for i, h in enumerate(hip)}, mag, tint, name


def load_constellations(index):
    lines = {}
    for row in Path(env["SKY_CONSTELLATIONS"]).read_text().split("\n"):
        parts = row.split()
        if len(parts) < 4:
            continue
        ids = [index.get(int(h)) for h in parts[2:]]
        lines[parts[0]] = [(a, b) for a, b in zip(ids[::2], ids[1::2]) if a is not None and b is not None]
    return lines


def milky_way(n=6000, seed=7):
    """Galactic-plane points (denser toward the core, which lies in Sagittarius) → RA/Dec."""
    rng = np.random.default_rng(seed)
    l = np.where(rng.random(n) < 0.45, rng.normal(0, 35, n), rng.uniform(-180, 180, n))
    b = rng.normal(0, 5 + 3 * np.cos(np.radians(l)) ** 2, n)
    lr, br = np.radians(l), np.radians(b)
    gal = np.stack([np.cos(br) * np.cos(lr), np.cos(br) * np.sin(lr), np.sin(br)])
    to_eq = np.array(  # galactic → ICRS (J2000)
        [
            [-0.0548755604, +0.4941094279, -0.8676661490],
            [-0.8734370902, -0.4448296300, -0.1980763734],
            [-0.4838350155, +0.7469822445, +0.4559837762],
        ]
    )
    x, y, z = to_eq @ gal
    return Star(ra_hours=np.degrees(np.arctan2(y, x)) % 360 / 15, dec_degrees=np.degrees(np.arcsin(z)))


STARS, HIP_INDEX, MAG, TINT, NAMES = load_stars()
CONSTELLATIONS = load_constellations(HIP_INDEX)
MILKY_WAY = milky_way()


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sky-wallpaper"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


RETRY = {}  # name → earliest next attempt after a failure


def cached(name, every, refresh):
    """Return cached text, refreshing it when older than `every`; stale data beats none.
    A failed fetch waits 30 min before the next try (CelesTrak blocks clients that hammer it)."""
    path = CACHE / name
    stale = not path.exists() or time.time() - path.stat().st_mtime > every
    if stale and time.time() >= RETRY.get(name, 0):
        try:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(refresh())
            tmp.replace(path)
        except Exception as e:
            print(f"sky: {name}: {e}", file=sys.stderr)
            RETRY[name] = time.time() + 1800
    return path.read_text() if path.exists() else None


def satellites():
    def refresh():
        return "".join(fetch(f"https://celestrak.org/NORAD/elements/gp.php?CATNR={n}&FORMAT=TLE") for n in SATELLITES)

    text = cached("tle.txt", TLE_EVERY, refresh)
    if not text:
        return []
    rows = [r.strip() for r in text.splitlines() if r.strip()]
    sats = []
    for i in range(0, len(rows) - 2, 3):
        cat = int(rows[i + 1][2:7])
        if cat in SATELLITES:  # the cache may predate an edit to SATELLITES
            sats.append(EarthSatellite(rows[i + 1], rows[i + 2], SATELLITES[cat], ts))
    return sats


WMO = {0: "CLEAR", 1: "MOSTLY CLEAR", 2: "PARTLY CLOUDY", 3: "OVERCAST", 45: "FOG", 48: "FOG",
       51: "DRIZZLE", 53: "DRIZZLE", 55: "DRIZZLE", 56: "FREEZING DRIZZLE", 57: "FREEZING DRIZZLE",
       61: "RAIN", 63: "RAIN", 65: "HEAVY RAIN", 66: "FREEZING RAIN", 67: "FREEZING RAIN",
       71: "SNOW", 73: "SNOW", 75: "HEAVY SNOW", 77: "SNOW GRAINS", 80: "SHOWERS", 81: "SHOWERS",
       82: "HEAVY SHOWERS", 85: "SNOW SHOWERS", 86: "SNOW SHOWERS", 95: "THUNDERSTORM",
       96: "THUNDERSTORM", 99: "THUNDERSTORM"}


def weather():
    if not WEATHER:
        return None
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={LAT:.2f}&longitude={LON:.2f}"
        "&current=temperature_2m,cloud_cover,precipitation,snowfall,weather_code,wind_speed_10m"
        "&wind_speed_unit=ms"
    )
    text = cached("weather.json", WEATHER_EVERY, lambda: fetch(url))
    try:
        return json.loads(text)["current"] if text else None
    except (ValueError, KeyError):
        return None


# ── Geometry ─────────────────────────────────────────────────────────────────
CX, CY, R = W / 2, H / 2 + H * 0.02, H * 0.45  # sky disk, horizon at R


def project(alt, az):
    """Stereographic map looking up: zenith in the middle, north up, east left."""
    r = R * np.tan(np.radians(90 - np.asarray(alt)) / 2)
    a = np.radians(az)
    return CX - r * np.sin(a), CY - r * np.cos(a)


def altaz(body, t):
    alt, az, _ = here.at(t).observe(body).apparent().altaz()
    return alt.degrees, az.degrees


def vec(alt, az):
    a, z = math.radians(alt), math.radians(az)
    return np.array([math.cos(a) * math.cos(z), math.cos(a) * math.sin(z), math.sin(a)])


def toward(alt0, az0, alt1, az1, deg=2.0):
    """Point `deg` along the great circle from (alt0, az0) toward (alt1, az1)."""
    v0, v1 = vec(alt0, az0), vec(alt1, az1)
    d = v1 - v0.dot(v1) * v0
    d /= np.linalg.norm(d)
    p = math.cos(math.radians(deg)) * v0 + math.sin(math.radians(deg)) * d
    return math.degrees(math.asin(p[2])), math.degrees(math.atan2(p[1], p[0])) % 360


# ── Drawing ──────────────────────────────────────────────────────────────────
def text(cr, x, y, s, color, size=15, align="left"):
    cr.select_font_face(FONT)
    cr.set_font_size(size)
    if align != "left":
        w = cr.text_extents(s).x_advance
        x -= w if align == "right" else w / 2
    cr.set_source_rgba(*color)
    cr.move_to(x, y)
    cr.show_text(s)


def disk_clip(cr):
    cr.arc(CX, CY, R, 0, 2 * math.pi)
    cr.clip()


def draw_grid(cr):
    cr.set_line_width(1)
    cr.set_source_rgba(*LINE)
    cr.arc(CX, CY, R, 0, 2 * math.pi)
    cr.stroke()
    cr.set_dash([2, 6])
    for alt in (30, 60):
        cr.arc(CX, CY, R * math.tan(math.radians(90 - alt) / 2), 0, 2 * math.pi)
        cr.stroke()
    cr.set_dash([])
    for az in range(0, 360, 15):
        x0, y0 = project(0, az)
        x1, y1 = project(-3 if az % 90 else -6, az)
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
        cr.stroke()
    for az, label in ((0, "N"), (90, "E"), (180, "S"), (270, "W")):
        x, y = project(-11, az)
        text(cr, x, y + 5, label, DIM, 15, "center")


def draw_moon(cr, x, y, frac, angle, alpha):
    """Real phase: lit fraction `frac`, bright limb facing screen angle `angle` (toward the Sun)."""
    m = 15
    cr.save()
    cr.translate(x, y)
    cr.rotate(angle)
    cr.arc(0, 0, m, 0, 2 * math.pi)
    cr.set_source_rgba(*RAISED[:3], alpha)
    cr.fill()
    w = m * (1 - 2 * frac)  # terminator half-width: m at new Moon, -m at full
    cr.arc(0, 0, m, -math.pi / 2, math.pi / 2)
    for i in range(41):
        phi = math.pi / 2 - math.pi * i / 40
        cr.line_to(w * math.cos(phi), m * math.sin(phi))
    cr.close_path()
    cr.set_source_rgba(*TEXT[:3], alpha)
    cr.fill()
    cr.restore()


def draw_weather(cr, wx, seed):
    if not wx:
        return
    cloud = wx.get("cloud_cover", 0) / 100
    cr.save()
    disk_clip(cr)
    cr.set_source_rgba(*RAISED[:3], 0.45 * cloud)
    cr.paint()
    rng = np.random.default_rng(seed)
    if wx.get("snowfall", 0) > 0:
        for x, y in rng.uniform(0, 1, (int(120 + 400 * min(wx["snowfall"], 1)), 2)):
            cr.arc(CX - R + 2 * R * x, CY - R + 2 * R * y, 1.2, 0, 2 * math.pi)
            cr.set_source_rgba(*TEXT[:3], 0.25)
            cr.fill()
    elif wx.get("precipitation", 0) > 0:
        cr.set_source_rgba(*DIM[:3], 0.18)
        cr.set_line_width(1)
        for x, y in rng.uniform(0, 1, (int(60 + 300 * min(wx["precipitation"], 2)), 2)):
            px, py = CX - R + 2 * R * x, CY - R + 2 * R * y
            cr.move_to(px, py)
            cr.line_to(px - 4, py + 16)
        cr.stroke()
    cr.restore()


def panel(cr, x, y, rows, align):
    """Title-block style readout: dim labels, bright values."""
    for i, (label, value, color) in enumerate(rows):
        yy = y + i * 24
        if align == "left":
            text(cr, x, yy, label, DIM, 13)
            text(cr, x + 96, yy, value, color, 15)
        else:
            text(cr, x, yy, value, color, 15, "right")
            text(cr, x - 300, yy, label, DIM, 13)


def render_base(now, wx, sats, style):
    """Everything except satellite positions. Returns (surface, state for the satellite layer)."""
    t = ts.from_datetime(now)
    sun_alt, sun_az = altaz(sun, t)
    moon_alt, moon_az = altaz(moon, t)
    illum = float(almanac.fraction_illuminated(eph, "moon", t))
    waxing = float(almanac.moon_phase(eph, t).degrees) < 180
    cloud = (wx or {}).get("cloud_cover", 0) / 100
    moon_up = moon_alt > 0
    lim = limiting_mag(sun_alt, cloud, illum if moon_up else 0)

    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(surf)
    cr.set_source_rgba(*oklch(*SKY))
    cr.paint()
    cr.save()
    disk_clip(cr)
    cr.set_source_rgba(*sky_color(sun_alt, 0.03 * illum * (1 - cloud) if moon_up else 0))
    cr.paint()

    alt, az = altaz(STARS, t)
    x, y = project(alt, az)
    mw_alt, mw_az = altaz(MILKY_WAY, t)
    mx, my = project(mw_alt, mw_az)
    mw_alpha = max(0.0, min(1.0, (lim - 4.5) / 2)) * 0.22

    if style == "ascii":
        draw_ascii(cr, x, y, alt, mx, my, mw_alt, mw_alpha, lim)
    else:
        for i in range(len(mx)):
            if mw_alt[i] > 0 and mw_alpha > 0:
                cr.arc(mx[i], my[i], 0.9, 0, 2 * math.pi)
                cr.set_source_rgba(*DIM[:3], mw_alpha)
                cr.fill()
        cr.set_line_width(1)
        for con, segs in CONSTELLATIONS.items():
            cr.set_source_rgba(*(GOLD_DIM if con == "Sgr" else LINE)[:3], 0.9 if lim > 3 else 0.4)
            for a, b in segs:
                if alt[a] > -15 and alt[b] > -15:
                    cr.move_to(x[a], y[a])
                    cr.line_to(x[b], y[b])
            cr.stroke()
        for i in np.where((alt > 0) & (MAG < lim + 0.5))[0]:
            fade = min(1.0, (lim + 0.5 - MAG[i]) / 1.0)
            cr.arc(x[i], y[i], max(0.6, 2.8 - 0.38 * MAG[i]), 0, 2 * math.pi)
            cr.set_source_rgba(*TINT[i][:3], fade * (0.55 + 0.45 * min(1, alt[i] / 20)))
            cr.fill()
        for i in np.where((alt > 4) & (MAG < 1.0) & (MAG < lim))[0]:
            if NAMES[i]:
                text(cr, x[i] + 6, y[i] - 6, NAMES[i].upper(), DIM, 11)

    for name, (key, pmag) in PLANETS.items():
        palt, paz = altaz(eph[key], t)
        if palt > 0 and pmag < lim:
            px, py = project(palt, paz)
            cr.arc(px, py, 3.2 if pmag < -1 else 2.4, 0, 2 * math.pi)
            cr.set_source_rgba(*GOLD_DIM)
            cr.fill()
            text(cr, px + 7, py + 4, name, GOLD_DIM, 11)

    if moon_up:
        px, py = project(moon_alt, moon_az)
        tx, ty = project(*toward(moon_alt, moon_az, sun_alt, sun_az))
        draw_moon(cr, px, py, illum, math.atan2(ty - py, tx - px), 1 - 0.6 * cloud)
    cr.restore()

    draw_weather(cr, wx, int(now.timestamp() // BASE_EVERY))
    draw_grid(cr)

    local = now.astimezone()
    lst = (site.lst_hours_at(t)) % 24
    left = [
        ("PLACE", f"{PLACE.upper()}  {abs(LAT):.2f}°{'N' if LAT >= 0 else 'S'} {abs(LON):.2f}°{'E' if LON >= 0 else 'W'}", TEXT),
        ("DATE", local.strftime("%Y-%m-%d  %H:%M %Z"), TEXT),
        ("SIDEREAL", f"{int(lst):02d}:{int(lst % 1 * 60):02d}", TEXT),
        ("SUN", f"{sun_alt:+.0f}°", TEXT),
        ("MOON", f"{illum * 100:.0f}% {'WAXING' if waxing else 'WANING'}  {moon_alt:+.0f}°", TEXT),
    ]
    panel(cr, 64, H - 64 - 24 * (len(left) - 1), left, "left")

    right = []
    if wx:
        right += [
            ("WEATHER", f"{wx.get('temperature_2m', 0):+.0f}°C  {WMO.get(wx.get('weather_code'), '')}", TEXT),
            ("CLOUD", f"{wx.get('cloud_cover', 0):.0f}%   WIND {wx.get('wind_speed_10m', 0):.1f} m/s", TEXT),
        ]
    for s in sats:
        right.append((s.name, next_pass(s, t), DIM))
    panel(cr, W - 64, H - 64 - 24 * (len(right) - 1), right, "right")

    return surf, {"sun_alt": sun_alt}


def draw_ascii(cr, x, y, alt, mx, my, mw_alt, mw_alpha, lim):
    """The same sky on a character grid: brightest star per cell picks the glyph."""
    size = 14
    cr.select_font_face(FONT)
    cr.set_font_size(size)
    cw, ch = cr.text_extents("M").x_advance, size * 1.25
    best = {}
    for i in np.where((alt > 0) & (MAG < lim))[0]:
        cell = (int(x[i] // cw), int(y[i] // ch))
        if cell not in best or MAG[i] < MAG[best[cell]]:
            best[cell] = i
    if mw_alpha > 0:
        for i in np.where(mw_alt > 0)[0]:
            cell = (int(mx[i] // cw), int(my[i] // ch))
            best.setdefault(cell, None)
    for (cx, cy), i in best.items():
        if i is None:
            glyph, color, a = ".", DIM, mw_alpha * 2
        else:
            m = MAG[i]
            # Glyphs Maple Mono NF actually has (no ✦/★: they render as boxes).
            glyph = "✶" if m < 0.5 else "*" if m < 1.8 else "+" if m < 3 else "•" if m < 3.8 else "·" if m < 4.8 else "."
            color, a = TINT[i], min(1.0, (lim - m) / 1.5)
        cr.set_source_rgba(*color[:3], a)
        cr.move_to(cx * cw, cy * ch + ch * 0.8)
        cr.show_text(glyph)


def next_pass(sat, t):
    """`↑ 34°` while up, else the local time of the next rise above 10°."""
    alt = (sat - site).at(t).altaz()[0].degrees
    if alt > 0:
        return f"UP {alt:.0f}°"
    times, events = sat.find_events(site, t, t + 1, altitude_degrees=10)
    for ti, ev in zip(times, events):
        if ev == 0:
            return "NEXT " + ti.utc_datetime().astimezone().strftime("%H:%M")
    return "—"


def render_satellites(base, now, sats, state):
    """Copy the base and draw satellites above the horizon, with a 2-minute trail."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(surf)
    cr.set_source_surface(base)
    cr.paint()
    disk_clip(cr)
    up = False
    dark = state["sun_alt"] < -4
    for s in sats:
        t = ts.from_datetime(now)
        alt, az, _ = (s - site).at(t).altaz()
        if alt.degrees <= 0:
            continue
        up = True
        lit = dark and s.at(t).is_sunlit(eph)
        trail = ts.from_datetimes([now - timedelta(seconds=10 * k) for k in range(13)])
        talt, taz, _ = (s - site).at(trail).altaz()
        tx, ty = project(talt.degrees, taz.degrees)
        cr.set_line_width(1.2)
        for k in range(12):
            cr.set_source_rgba(*GOLD[:3], 0.5 * (1 - k / 12))
            cr.move_to(tx[k], ty[k])
            cr.line_to(tx[k + 1], ty[k + 1])
            cr.stroke()
        px, py = project(alt.degrees, az.degrees)
        cr.arc(px, py, 3.2 if lit else 2.2, 0, 2 * math.pi)
        cr.set_source_rgba(*(GOLD if lit else GOLD_DIM))
        cr.fill()
        text(cr, px + 8, py - 6, s.name, GOLD if lit else GOLD_DIM, 12)
    return surf, up


# ── Output ───────────────────────────────────────────────────────────────────
def publish(surf, slot):
    """Write atomically, alternating two files so Noctalia sees a new path each time."""
    path = CACHE / f"sky-{slot}.png"
    tmp = CACHE / f".sky-{slot}.png"
    surf.write_to_png(str(tmp))
    tmp.replace(path)
    try:
        subprocess.run(["noctalia", "msg", "wallpaper-set", str(path)], timeout=10, check=False, capture_output=True)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"sky: wallpaper-set: {e}", file=sys.stderr)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--once", metavar="PNG")
    p.add_argument("--at", help="ISO time for --once (default: now)")
    p.add_argument("--style", default=env.get("SKY_STYLE", "chart"), choices=["chart", "ascii"])
    args = p.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)

    if args.once:
        now = datetime.fromisoformat(args.at).astimezone(timezone.utc) if args.at else datetime.now(timezone.utc)
        sats = satellites()
        base, state = render_base(now, weather(), sats, args.style)
        render_satellites(base, now, sats, state)[0].write_to_png(args.once)
        return

    base, last_base, slot, was_up = None, 0.0, "a", False
    while True:
        start = time.time()
        now = datetime.now(timezone.utc)
        sats = satellites()
        fresh = base is None or start - last_base >= BASE_EVERY
        if fresh:
            base, state = render_base(now, weather(), sats, args.style)
            last_base = start
        frame, up = render_satellites(base, now, sats, state)
        if fresh or up or was_up:  # was_up: one more frame clears a satellite that just set
            publish(frame, slot)
            slot = "b" if slot == "a" else "a"
        was_up = up
        # Checking satellites is cheap; only publishing a frame costs anything.
        time.sleep(max(1.0, SAT_EVERY - (time.time() - start)))


if __name__ == "__main__":
    main()
