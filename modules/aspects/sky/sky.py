#!/usr/bin/env python3
"""Live sky: the real sky straight overhead at SKY_LAT/SKY_LON, streamed to Noctalia.

Looking up at the zenith (stereographic, so constellation shapes hold), scaled so the screen's
corners touch the horizon. SKY_UP is the azimuth at the top of the screen.

  base    stars, names, Milky Way, constellations, Moon, planets, sky light   every BASE_EVERY s
  frame   twinkle, satellites, drifting clouds over the cached base           SKY_FPS (more during passes)

Frames go to the `delorianec/sky` Noctalia plugin over its pixel-stream socket
(SOCK_SEQPACKET + memfd, see Noctalia's "Pixel streams" docs); readouts go to state.json
for its desktop widget. Network (cached, optional): CelesTrak, Open-Meteo.

  sky.py                                   companion (systemd user unit `sky`)
  sky.py --once out.png [--at ISO-TIME]    render one frame to a PNG
"""

import argparse
import csv
import fcntl
import json
import math
import mmap
import os
import re
import selectors
import socket
import struct
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cairo
import numpy as np
from sgp4.api import Satrec, SatrecArray
from skyfield import almanac
from skyfield.api import Star, load, load_file, wgs84

env = os.environ
LAT, LON = float(env["SKY_LAT"]), float(env["SKY_LON"])
PLACE = env.get("SKY_PLACE", "")
W, H = (int(v) for v in env.get("SKY_SIZE", "1920x1080").split("x"))
UP = float(env.get("SKY_UP", "270"))  # azimuth at the top of the screen; 270: west up, south right
FPS = float(env.get("SKY_FPS", "2"))  # twinkle and clouds
FPS_PASS = float(env.get("SKY_FPS_PASS", "6"))  # while a satellite is in view
LINES = env.get("SKY_LINES", "1") == "1"
NAMES = env.get("SKY_NAMES", "1") == "1"
WEATHER = env.get("SKY_WEATHER", "1") == "1"
CLOUD_SPEED = float(env.get("SKY_CLOUD_SPEED", "20"))  # x real wind, so the drift is visible
FONT = env.get("SKY_FONT", "Source Sans 3")
CACHE = Path(env.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "sky"
RUN = Path(env.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "sky"

BASE_EVERY = 60
TLE_EVERY = 6 * 3600  # CelesTrak asks for no more than every 2 h
WEATHER_EVERY = 15 * 60
# Always drawn (dim while in Earth's shadow) and labelled. Hubble never rises at Lublin's latitude.
NAMED = {25544: "ISS", 48274: "TIANGONG"}
# Plus CelesTrak's ~150 brightest satellites, drawn only when they'd really be visible.
PLANETS = {"VENUS": ("venus", -4.2), "JUPITER": ("jupiter barycenter", -2.4), "MARS": ("mars", 0.5),
           "SATURN": ("saturn barycenter", 0.7), "MERCURY": ("mercury", 0.0)}

CX, CY = W / 2, H / 2
R = math.hypot(W, H) / 2  # horizon radius: the corners touch it
S = H / 1080  # size scale for dots, strokes and type
DITHER_NOISE = np.random.default_rng(1).integers(-1, 2, (H, W, 1), dtype=np.int16)


# ── Colors (OKLCH, one blue hue for the sky) ─────────────────────────────────
def oklch(L, C, h, a=1.0):
    ar, br = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l_ = (L + 0.3963377774 * ar + 0.2158037573 * br) ** 3
    m_ = (L - 0.1055613458 * ar - 0.0638541728 * br) ** 3
    s_ = (L - 0.0894841775 * ar - 1.2914855480 * br) ** 3
    lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
           -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
           -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    g = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return tuple(min(1, max(0, g(max(0, v)))) for v in lin) + (a,)


HUE = 265
LINE = oklch(0.42, 0.035, HUE)
LABEL = oklch(0.78, 0.025, HUE)
MILKY = oklch(0.62, 0.025, HUE)
GOLD = oklch(0.81, 0.115, 80)
GOLD_DIM = oklch(0.62, 0.090, 75)
SAT = oklch(0.90, 0.020, HUE)
MOON = oklch(0.94, 0.018, 95)
SUN = oklch(0.97, 0.06, 95)
TWILIGHT = oklch(0.62, 0.11, 55)  # warm glow on the Sun's side


def sky_colors(sun_alt, moon_bright):
    """(zenith, horizon) background from the real Sun; a bright Moon lifts both a little."""
    alt = min(max(sun_alt, -18), 15)
    zen = np.interp(alt, [-18, -12, -6, 0, 15], [0.120, 0.150, 0.230, 0.420, 0.560])
    hor = np.interp(alt, [-18, -12, -6, 0, 15], [0.200, 0.240, 0.320, 0.560, 0.720])
    chroma = np.interp(alt, [-18, -6, 0, 15], [0.022, 0.045, 0.080, 0.100])
    lift = 0.035 * moon_bright
    return oklch(zen + lift, chroma, HUE), oklch(hor + lift, chroma * 0.8, HUE - 10)


def limiting_mag(sun_alt, moon_bright):
    # Suburban dark sky; a bright Moon washes out faint stars and the Milky Way.
    return float(np.interp(sun_alt, [-18, -12, -6, 0, 5], [6.0, 4.5, 1.5, -2.0, -4.5])) - 2.4 * moon_bright


# ── Data ─────────────────────────────────────────────────────────────────────
ts = load.timescale(builtin=True)
eph = load_file(env["SKY_EPHEMERIS"])
earth, sun, moon = eph["earth"], eph["sun"], eph["moon"]
site = wgs84.latlon(LAT, LON)
here = earth + site
SITE_ECEF = site.itrs_xyz.km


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
    t = np.clip((np.array(ci) + 0.3) / 2.0, 0, 1)
    # B-V color index → a faint real tint: blue-white hot stars to orange cool ones
    tint = [oklch(0.95, 0.012 + 0.06 * abs(x - 0.3) / 0.7, 250 - 185 * x) for x in t]
    star = Star(ra_hours=np.array(ra), dec_degrees=np.array(dec))
    return star, {h: i for i, h in enumerate(hip)}, np.array(mag), tint, name


def load_constellations(index):
    segs, members = [], {}
    for row in Path(env["SKY_CONSTELLATIONS"]).read_text().split("\n"):
        parts = row.split()
        if len(parts) < 4:
            continue
        ids = [index.get(int(h)) for h in parts[2:]]
        pairs = [(a, b) for a, b in zip(ids[::2], ids[1::2]) if a is not None and b is not None]
        segs += [(a, b, parts[0] == "Sgr") for a, b in pairs]
        members[parts[0]] = sorted({i for p in pairs for i in p})
    names_file = env.get("SKY_CONSTELLATION_NAMES")
    names = dict(re.findall(r'^(\w+)\s+"([^"]+)"', Path(names_file).read_text(), re.M)) if names_file else {}
    return segs, members, names


def milky_way(n=40000, seed=7):
    """Galactic-plane points (denser toward the core, in Sagittarius) → RA/Dec."""
    rng = np.random.default_rng(seed)
    l = np.where(rng.random(n) < 0.45, rng.normal(0, 35, n), rng.uniform(-180, 180, n))
    b = rng.normal(0, 4 + 3 * np.cos(np.radians(l)) ** 2, n)
    lr, br = np.radians(l), np.radians(b)
    gal = np.stack([np.cos(br) * np.cos(lr), np.cos(br) * np.sin(lr), np.sin(br)])
    to_eq = np.array([[-0.0548755604, +0.4941094279, -0.8676661490],
                      [-0.8734370902, -0.4448296300, -0.1980763734],
                      [-0.4838350155, +0.7469822445, +0.4559837762]])
    x, y, z = to_eq @ gal
    return Star(ra_hours=np.degrees(np.arctan2(y, x)) % 360 / 15, dec_degrees=np.degrees(np.arcsin(z)))


STARS, HIP_INDEX, MAG, TINT, STAR_NAMES = load_stars()
SEGMENTS, MEMBERS, CON_NAMES = load_constellations(HIP_INDEX)
MILKY_WAY = milky_way()


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sky-wallpaper"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


RETRY = {}  # name → earliest next attempt after a failure


def cached(name, every, refresh):
    """Cached text, refreshed when older than `every`; stale data beats none.
    A failed fetch waits 30 min (CelesTrak blocks clients that hammer it)."""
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


# ── Satellites: all propagated at once with SGP4 ─────────────────────────────
GP = "https://celestrak.org/NORAD/elements/gp.php?"
_sats = {"key": None}


def satellites():
    """(names, named-mask, SatrecArray) from the cached element sets; reparsed only on change."""
    named = cached("tle.txt", TLE_EVERY, lambda: "".join(fetch(f"{GP}CATNR={n}&FORMAT=TLE") for n in NAMED)) or ""
    visual = cached("visual.txt", TLE_EVERY, lambda: fetch(f"{GP}GROUP=visual&FORMAT=TLE")) or ""
    key = (len(named), len(visual), hash(named[:200] + visual[:200]))
    if _sats["key"] != key:
        found = {}
        for text in (visual, named):
            rows = [r.rstrip() for r in text.splitlines() if r.strip()]
            for i in range(0, len(rows) - 2, 3):
                if rows[i + 1].startswith("1 ") and rows[i + 2].startswith("2 "):
                    found[int(rows[i + 1][2:7])] = (rows[i + 1], rows[i + 2])
        cats = sorted(found)
        _sats.update(key=key, names=[NAMED.get(c, "") for c in cats], named=np.array([c in NAMED for c in cats]),
                     arr=SatrecArray([Satrec.twoline2rv(*found[c]) for c in cats]) if cats else None)
    return _sats


def sat_altaz(sats, times):
    """Alt/az (n_sats × n_times, degrees) and sunlit mask for every satellite at `times`."""
    t = ts.from_datetimes(times)
    whole = np.floor(t.ut1)
    err, pos, _ = sats["arr"].sgp4(whole, t.ut1 - whole)  # TEME km
    theta = np.radians(t.gmst * 15)
    c, s = np.cos(theta), np.sin(theta)
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    d = np.stack([c * x + s * y, -s * x + c * y, z], -1) - SITE_ECEF  # Earth-fixed, from the site
    la, lo = math.radians(LAT), math.radians(LON)
    east = -math.sin(lo) * d[..., 0] + math.cos(lo) * d[..., 1]
    north = (-math.sin(la) * math.cos(lo) * d[..., 0] - math.sin(la) * math.sin(lo) * d[..., 1]
             + math.cos(la) * d[..., 2])
    up = math.cos(la) * math.cos(lo) * d[..., 0] + math.cos(la) * math.sin(lo) * d[..., 1] + math.sin(la) * d[..., 2]
    alt = np.degrees(np.arcsin(up / np.linalg.norm(d, axis=-1)))
    az = np.degrees(np.arctan2(east, north)) % 360
    sun_dir = earth.at(t[0]).observe(sun).position.km
    sun_dir = sun_dir / np.linalg.norm(sun_dir)
    along = pos[:, 0] @ sun_dir
    lit = (along > 0) | (np.linalg.norm(pos[:, 0] - along[:, None] * sun_dir, axis=-1) > 6371)
    alt[err != 0] = -90
    return alt, az, lit


WMO = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
       51: "drizzle", 53: "drizzle", 55: "drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
       61: "rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
       71: "snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "showers", 81: "showers",
       82: "heavy showers", 85: "snow showers", 86: "snow showers", 95: "thunderstorm",
       96: "thunderstorm", 99: "thunderstorm"}


def weather():
    if not WEATHER:
        return None
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT:.2f}&longitude={LON:.2f}"
           "&current=temperature_2m,cloud_cover,weather_code,wind_speed_10m,wind_direction_10m&wind_speed_unit=ms")
    try:
        return json.loads(cached("weather.json", WEATHER_EVERY, lambda: fetch(url)) or "{}").get("current")
    except ValueError:
        return None


# ── Geometry: looking straight up ────────────────────────────────────────────
def project(alt, az):
    """Stereographic from the zenith; looking up, east is mirrored relative to a map."""
    r = R * np.tan(np.radians(90 - np.asarray(alt, float)) / 2)
    a = np.radians(np.asarray(az, float) - UP)
    return CX - r * np.sin(a), CY - r * np.cos(a)


def altaz(body, t):
    alt, az, _ = here.at(t).observe(body).apparent().altaz()
    return alt.degrees, az.degrees


def vec(alt, az):
    a, z = math.radians(alt), math.radians(az)
    return np.array([math.cos(a) * math.cos(z), math.cos(a) * math.sin(z), math.sin(a)])


def toward(alt0, az0, alt1, az1, deg=3.0):
    """Point `deg` along the great circle from (alt0, az0) toward (alt1, az1)."""
    v0, v1 = vec(alt0, az0), vec(alt1, az1)
    d = v1 - v0.dot(v1) * v0
    p = math.cos(math.radians(deg)) * v0 + math.sin(math.radians(deg)) * d / np.linalg.norm(d)
    return math.degrees(math.asin(p[2])), math.degrees(math.atan2(p[1], p[0])) % 360


def screen_dir(alt, az, alt1, az1):
    """Unit screen vector from (alt, az) toward (alt1, az1)."""
    x0, y0 = project(alt, az)
    x1, y1 = project(*toward(alt, az, alt1, az1))
    v = np.array([float(x1 - x0), float(y1 - y0)])
    return v / np.linalg.norm(v)


# Clouds: a soft periodic noise field in screen space, drifting with the wind.
def _noise(n=512, seed=11):
    rng = np.random.default_rng(seed)
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    amp = np.where(k >= 6, np.maximum(k, 1) ** -2.6, 0)
    field = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * amp))
    ranks = field.ravel().argsort().argsort().reshape(n, n)
    return ranks / ranks.max()  # uniform on [0,1]: threshold 1-c covers exactly c


CLOUD_K = 6  # cloud grid: one cell per 6 screen pixels, smoothed when scaled up
TEXEL = 4.0 * S  # screen pixels per noise texel: features come out ~340 px across
NOISE = _noise()
CLOUD_X, CLOUD_Y = np.meshgrid(np.arange(W // CLOUD_K + 1) * CLOUD_K / TEXEL, np.arange(H // CLOUD_K + 1) * CLOUD_K / TEXEL)


# ── Drawing ──────────────────────────────────────────────────────────────────
def glow(cr, x, y, radius, color, alpha):
    g = cairo.RadialGradient(x, y, 0, x, y, radius)
    g.add_color_stop_rgba(0, *color[:3], alpha)
    g.add_color_stop_rgba(1, *color[:3], 0)
    cr.set_source(g)
    cr.arc(x, y, radius, 0, 2 * math.pi)
    cr.fill()


def label(cr, x, y, text, color, alpha, size=11.5, spacing=1.2, align="left"):
    """Small uppercase type with tracking."""
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size * S)
    text = text.upper()
    widths = [cr.text_extents(ch).x_advance for ch in text]
    total = sum(widths) + spacing * S * (len(text) - 1)
    x -= total if align == "right" else total / 2 if align == "center" else 0
    cr.set_source_rgba(*color[:3], alpha)
    for ch, w in zip(text, widths):
        cr.move_to(x, y)
        cr.show_text(ch)
        x += w + spacing * S


def star_radius(mag):
    return S * max(0.55, 2.3 - 0.34 * mag)


def image_surface(argb):
    """(h, w, 4) premultiplied BGRA uint8 → cairo surface."""
    h, w, _ = argb.shape
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    buf = np.zeros((h, stride), np.uint8)
    buf[:, : w * 4] = argb.reshape(h, w * 4)
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, stride)  # holds `buf`


def paint_scaled(cr, surf, k, x=0.0, y=0.0):
    pat = cairo.SurfacePattern(surf)
    pat.set_filter(cairo.FILTER_GOOD)
    pat.set_matrix(cairo.Matrix(1 / k, 0, 0, 1 / k, -x / k, -y / k))  # device → pattern
    cr.set_source(pat)
    cr.paint()


# The Moon's surface: maria and bright craters at their real selenographic positions
# (lat, lon east, radius in degrees, albedo); the rest is highland with crater speckle.
MARIA = [(33, -16, 17, 0.30), (28, 17, 10, 0.32), (8, 31, 11, 0.30), (17, 59, 7, 0.28),
         (-8, 51, 9, 0.34), (-15, 35, 6, 0.36), (-21, -17, 9, 0.36), (-24, -39, 6, 0.33),
         (18, -57, 20, 0.33), (0, -45, 15, 0.35), (-8, -60, 9, 0.38), (56, -10, 6, 0.38),
         (56, 15, 6, 0.40), (13, 4, 4, 0.36), (7, -31, 7, 0.37), (-10, -23, 6, 0.38)]
CRATERS = [(-43, -11, 2.2, 0.98), (10, -20, 1.8, 0.92), (8, -38, 1.5, 0.92), (24, -48, 1.4, 0.98)]
_rng = np.random.default_rng(21)
SPECKLE = list(zip(_rng.uniform(-80, 80, 400), _rng.uniform(-90, 90, 400), _rng.uniform(0.8, 2.2, 400),
                   _rng.uniform(-0.07, -0.01, 400)))  # faint darkening only


def moon_surface(r, north, west, sun_vec):
    """Per-pixel Moon: albedo map × real lighting, supersampled ×3 for clean edges."""
    k = 3
    n = (int(2 * r) + 2) * k
    c = (n - 1) / 2
    yy, xx = np.mgrid[0:n, 0:n]
    u, v = (xx - c) / (r * k), (yy - c) / (r * k)
    q = u * u + v * v
    inside = q <= 1
    z = np.sqrt(np.clip(1 - q, 0, 1))
    # selenographic coordinates: lunar north toward celestial north, east toward sky west
    lat = np.degrees(np.arcsin(np.clip(u * north[0] + v * north[1], -1, 1)))
    lon = np.degrees(np.arctan2(u * west[0] + v * west[1], z))
    alb = np.full(u.shape, 0.74)
    lr, lor = np.radians(lat), np.radians(lon)
    for la, lo, rad, a in MARIA + CRATERS + SPECKLE:
        cosd = np.sin(lr) * math.sin(math.radians(la)) + np.cos(lr) * math.cos(math.radians(la)) * np.cos(lor - math.radians(lo))
        dist = np.degrees(np.arccos(np.clip(cosd, -1, 1)))
        if a > 0.2:  # maria (flat-topped, so neighbours merge) and bright craters set the albedo
            w = np.exp(-(dist / (rad * 1.35)) ** 4)
            alb = alb + w * (a - alb)
        else:  # speckle nudges it
            alb = alb + np.exp(-(dist / rad) ** 2) * a
    light = np.clip((u * sun_vec[0] + v * sun_vec[1] + z * sun_vec[2]) * 5 + 0.15, 0, 1)
    shade = alb * (0.82 + 0.18 * z) * light + 0.045 * alb  # limb darkening; earthshine on the dark side
    img = np.zeros((n, n, 4))
    for ch in range(3):
        img[..., 2 - ch] = np.clip(shade * MOON[ch] / 0.74, 0, 1)
    img[..., 3] = inside
    img[..., :3] *= img[..., 3:4]
    small = img.reshape(n // k, k, n // k, k, 4).mean((1, 3))
    return image_surface((small * 255).astype(np.uint8))


def draw_moon(cr, t, alt, az, sun_alt, sun_az, illum, r):
    x, y = (float(v) for v in project(alt, az))
    glow(cr, x, y, r * 6, MOON, 0.10 * illum)
    to_sun = screen_dir(alt, az, sun_alt, sun_az)
    i = math.acos(max(-1.0, min(1.0, 2 * illum - 1)))  # phase angle
    sun_vec = (math.sin(i) * to_sun[0], math.sin(i) * to_sun[1], math.cos(i))
    north = screen_dir(alt, az, LAT, 0)  # toward the celestial pole
    # sky west at the Moon: the way the sky turns, i.e. where a star there will be in a while
    ra, dec, _ = here.at(t).observe(moon).radec()
    star = Star(ra_hours=ra.hours, dec_degrees=dec.degrees)
    a1, z1 = altaz(star, ts.tt_jd(t.tt + 10 / 1440))
    west = screen_dir(alt, az, float(a1), float(z1))
    surf = moon_surface(r, north, west, sun_vec)
    side = surf.get_width()
    cr.set_source_surface(surf, x - side / 2, y - side / 2)
    cr.paint()


def draw_milky_way(cr, alt, az, strength):
    """Point density on a coarse grid, blurred, painted as a soft glow."""
    k = 8
    gw, gh = W // k + 1, H // k + 1
    x, y = project(alt, az)
    ok = (alt > 0) & (x >= 0) & (x < W) & (y >= 0) & (y < H)
    grid = np.zeros((gh, gw))
    np.add.at(grid, ((y[ok] / k).astype(int), (x[ok] / k).astype(int)), 1)
    for _ in range(4):
        grid = sum(np.roll(np.roll(grid, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    if grid.max() <= 0:
        return
    a = np.clip(grid / np.percentile(grid[grid > 0], 98), 0, 1) * strength
    img = np.zeros((gh, gw, 4), np.uint8)
    for c in range(3):
        img[..., 2 - c] = (MILKY[c] * a * 255).astype(np.uint8)
    img[..., 3] = (a * 255).astype(np.uint8)
    paint_scaled(cr, image_surface(img), k)


def render_base(now, wx):
    t = ts.from_datetime(now)
    sun_alt, sun_az = altaz(sun, t)
    moon_alt, moon_az = altaz(moon, t)
    illum = float(almanac.fraction_illuminated(eph, "moon", t))
    moon_bright = illum if moon_alt > 0 else 0.0
    lim = limiting_mag(sun_alt, moon_bright)

    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(surf)
    zen, hor = sky_colors(sun_alt, moon_bright)
    g = cairo.RadialGradient(CX, CY, 0, CX, CY, R)
    g.add_color_stop_rgba(0, *zen)
    g.add_color_stop_rgba(0.55, *[(a * 2 + b) / 3 for a, b in zip(zen, hor)])
    g.add_color_stop_rgba(1, *hor)
    cr.set_source(g)
    cr.paint()
    strength = float(np.interp(sun_alt, [-18, -10, -3, 3, 12], [0, 0.25, 0.55, 0.4, 0]))
    if strength > 0:  # twilight on the Sun's side, even with the Sun below the horizon
        sx, sy = project(max(sun_alt, -30), sun_az)
        glow(cr, float(sx), float(sy), R * 1.3, TWILIGHT, strength)
    if moon_alt > -5:
        mx, my = project(moon_alt, moon_az)
        glow(cr, float(mx), float(my), R * 0.35, MOON, 0.06 * moon_bright)
    surf.flush()  # ±1 noise on the dark gradient hides 8-bit banding
    px = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :W, :3]
    px[:] = np.clip(px.astype(np.int16) + DITHER_NOISE, 0, 255).astype(np.uint8)
    surf.mark_dirty()

    if lim > 4.8:
        draw_milky_way(cr, *altaz(MILKY_WAY, t), min(1.0, (lim - 4.8) / 1.2) * 0.16)

    alt, az = altaz(STARS, t)
    x, y = project(alt, az)
    dark = lim > 2.5
    if LINES and dark:
        cr.set_line_width(1.0 * S)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for want, color, a in ((False, LINE, 0.22), (True, GOLD_DIM, 0.30)):  # Sagittarius, a touch warmer
            for i, j, sgr in SEGMENTS:
                if sgr == want and alt[i] > -20 and alt[j] > -20:
                    cr.move_to(x[i], y[i])
                    cr.line_to(x[j], y[j])
            cr.set_source_rgba(*color[:3], a)
            cr.stroke()
    if NAMES and dark:  # constellation names, very faint, at the middle of their visible stars
        for con, idx in MEMBERS.items():
            idx = [i for i in idx if alt[i] > 8 and 0 <= x[i] < W and 0 <= y[i] < H]
            if len(idx) >= 3:
                label(cr, float(np.mean(x[idx])), float(np.mean(y[idx])), CON_NAMES.get(con, con), LABEL, 0.16,
                      size=11, spacing=3.5, align="center")

    vis = np.where((alt > 0) & (MAG < lim + 0.6) & (x > -10) & (x < W + 10) & (y > -10) & (y < H + 10))[0]
    twinkle = []
    for i in vis:
        fade = min(1.0, (lim + 0.6 - MAG[i]) / 1.2) * min(1.0, 0.35 + alt[i] / 20)  # faint, and dimmer low down
        r = star_radius(MAG[i])
        if MAG[i] < 1.5:
            glow(cr, x[i], y[i], r * 5, TINT[i], 0.18 * fade)
        cr.arc(x[i], y[i], r, 0, 2 * math.pi)
        cr.set_source_rgba(*TINT[i][:3], fade)
        cr.fill()
        if MAG[i] < 3.0:
            twinkle.append((float(x[i]), float(y[i]), r))
        if NAMES and STAR_NAMES[i] and MAG[i] < 1.6 and alt[i] > 4:
            label(cr, x[i] + r + 7 * S, y[i] + 4 * S, STAR_NAMES[i], TINT[i], 0.45 * fade)

    for name, (key, pmag) in PLANETS.items():
        palt, paz = altaz(eph[key], t)
        if palt > 0 and pmag < lim + 1:
            px_, py_ = (float(v) for v in project(palt, paz))
            glow(cr, px_, py_, 10 * S, GOLD_DIM, 0.25)
            r = (3.0 if pmag < -1 else 2.3) * S
            cr.arc(px_, py_, r, 0, 2 * math.pi)
            cr.set_source_rgba(*GOLD_DIM)
            cr.fill()
            if NAMES:
                label(cr, px_ + r + 7 * S, py_ + 4 * S, name, GOLD_DIM, 0.7)

    if sun_alt > -1:
        px_, py_ = (float(v) for v in project(sun_alt, sun_az))
        glow(cr, px_, py_, 140 * S, SUN, 0.35)
        cr.arc(px_, py_, 14 * S, 0, 2 * math.pi)
        cr.set_source_rgba(*SUN)
        cr.fill()
    if moon_alt > -1:
        draw_moon(cr, t, moon_alt, moon_az, sun_alt, sun_az, illum, 26 * S)

    state = {
        "place": PLACE, "lat": LAT, "lon": LON,
        "sun_alt": round(float(sun_alt), 1), "moon_alt": round(float(moon_alt), 1),
        "moon_illum": round(illum, 3), "waxing": float(almanac.moon_phase(eph, t).degrees) < 180,
        "weather": {"temp": wx.get("temperature_2m"), "cloud": wx.get("cloud_cover"),
                    "sky": WMO.get(wx.get("weather_code"), "")} if wx else None,
    }
    return {"surface": surf, "twinkle": twinkle, "bg": zen, "sun_alt": float(sun_alt),
            "moon_bright": moon_bright, "wx": wx, "state": state}


def draw_clouds(cr, base, now):
    """Soft translucent patches drifting with the real wind; real cover sets the amount (capped)."""
    wx = base["wx"]
    if not wx or wx.get("cloud_cover") is None:
        return
    cover = 0.05 + 0.40 * wx["cloud_cover"] / 100
    # wind blows "from" its direction; on screen, azimuth a points along (-sin(a-UP), -cos(a-UP))
    to = math.radians((wx.get("wind_direction_10m") or 0) + 180 - UP)
    shift = (wx.get("wind_speed_10m") or 0) * CLOUD_SPEED * 0.065 * now.timestamp() / TEXEL  # ~4 px/s at 3 m/s
    n = NOISE.shape[0]
    fx = (CLOUD_X + shift * math.sin(to)).astype(int) % n
    fy = (CLOUD_Y + shift * math.cos(to)).astype(int) % n
    d = np.clip((NOISE[fy, fx] - (1 - cover)) / 0.35, 0, 1)
    d = d * d * (3 - 2 * d)  # smoothstep: soft edges
    day = base["sun_alt"] > -4
    color = oklch(0.95, 0.006, 250) if day else oklch(0.30 + 0.10 * base["moon_bright"], 0.014, 270)
    a = d * (0.30 if day else 0.22)
    img = np.zeros(d.shape + (4,), np.uint8)
    for c in range(3):
        img[..., 2 - c] = (color[c] * a * 255).astype(np.uint8)
    img[..., 3] = (a * 255).astype(np.uint8)
    paint_scaled(cr, image_surface(img), CLOUD_K)


def render_frame(base, now, frame, frame_no):
    """Copy the base into `frame`, add twinkle, satellites and clouds. Returns whether a satellite shows."""
    cr = cairo.Context(frame)
    cr.set_source_surface(base["surface"])
    cr.paint()
    rng = np.random.default_rng(frame_no)
    for x, y, r in base["twinkle"]:  # now and then a bright star dips a little
        if rng.random() < 0.05:
            cr.arc(x, y, r + 0.5, 0, 2 * math.pi)
            cr.set_source_rgba(*base["bg"][:3], 0.12 + 0.18 * rng.random())
            cr.fill()

    shown = False
    sats = satellites()
    if sats["arr"] is not None:
        alt, az, lit = sat_altaz(sats, [now - timedelta(seconds=3 * k) for k in range(16)])
        dark = base["sun_alt"] < -6
        for i in np.where(alt[:, 0] > 0)[0]:
            named, visible = sats["named"][i], bool(lit[i] and dark)
            if not named and not (visible and alt[i, 0] > 5):
                continue  # unnamed ones only when you could really see them
            shown = True
            color = (GOLD if visible else GOLD_DIM) if named else SAT
            tx, ty = project(alt[i], az[i])
            cr.set_line_width((1.6 if named else 1.1) * S)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for k in range(15):  # 45 s of trail, fading out
                cr.move_to(tx[k], ty[k])
                cr.line_to(tx[k + 1], ty[k + 1])
                cr.set_source_rgba(*color[:3], (0.55 if named else 0.35) * (1 - k / 15))
                cr.stroke()
            x0, y0 = float(tx[0]), float(ty[0])
            glow(cr, x0, y0, (12 if named else 7) * S, color, 0.35 if visible else 0.15)
            cr.arc(x0, y0, (2.6 if named else 1.6) * S, 0, 2 * math.pi)
            cr.set_source_rgba(*color[:3], 1 if (named or visible) else 0.7)
            cr.fill()
            if named and NAMES:
                label(cr, x0 + 9 * S, y0 - 7 * S, sats["names"][i], color, 0.85)

    draw_clouds(cr, base, now)
    frame.flush()
    return shown


# ── Pixel stream (Noctalia companion protocol v1) ────────────────────────────
class Stream:
    """SOCK_SEQPACKET server; frames live in two sealed memfds, paced by Noctalia's REQUESTs."""

    def __init__(self, path):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.server.bind(str(path))
        os.chmod(path, 0o600)
        self.server.listen(1)
        self.server.setblocking(False)
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.server, selectors.EVENT_READ)
        self.bufs = []
        for i in range(2):
            fd = os.memfd_create(f"sky-{i}", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            os.ftruncate(fd, W * H * 4)
            fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_SHRINK)
            mm = mmap.mmap(fd, W * H * 4)
            px = np.frombuffer(mm, np.uint8).reshape(H, W, 4)
            px[..., 3] = 255  # opaque; only RGB is rewritten per frame
            self.bufs.append((fd, mm, px))
        self.conn = None
        self.reset()

    def reset(self):
        self.requested, self.inflight, self.pending = False, None, None

    def wants_frame(self):
        return self.conn is not None and self.pending is None

    def target(self):
        """The buffer that's safe to draw into now."""
        return 1 if self.inflight == 0 else 0

    def push(self, idx):
        self.pending = idx
        self._send_pending()

    def _send_pending(self):
        if self.requested and self.pending is not None:
            self.conn.send(struct.pack("<2I", 2, self.pending))
            self.inflight, self.pending, self.requested = self.pending, None, False

    def _drop(self):
        if self.conn:
            self.sel.unregister(self.conn)
            self.conn.close()
        self.conn = None
        self.reset()

    def poll(self, timeout):
        for key, _ in self.sel.select(max(0.0, timeout)):
            if key.fileobj is self.server:
                conn, _ = self.server.accept()
                self._drop()
                self.conn = conn
                self.sel.register(conn, selectors.EVENT_READ)
                continue
            try:
                msg = self.conn.recv(64)
            except OSError:
                msg = b""
            if len(msg) < 8:
                self._drop()
                continue
            kind, arg = struct.unpack("<2I", msg[:8])
            if kind == 1:  # HELLO
                if arg != 1:
                    self._drop()
                    continue
                for i, (fd, _, _) in enumerate(self.bufs):
                    socket.send_fds(self.conn, [struct.pack("<4I", 1, i, W, H)], [fd])
            elif kind == 2:  # REQUEST: the previous frame's buffer is free again
                self.requested, self.inflight = True, None
                self._send_pending()


def copy_rgb(frame, out):
    """Cairo's RGB24 is BGRX in memory; the stream wants RGBA."""
    src = np.ndarray((H, frame.get_stride() // 4, 4), np.uint8, frame.get_data())[:, :W]
    out[..., :3] = src[..., 2::-1]


def write_state(state):
    tmp = RUN / ".state.json"
    tmp.write_text(json.dumps(state))
    tmp.replace(RUN / "state.json")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--once", metavar="PNG")
    p.add_argument("--at", help="ISO time for --once (default: now)")
    args = p.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    frame = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)

    if args.once:
        now = datetime.fromisoformat(args.at).astimezone(timezone.utc) if args.at else datetime.now(timezone.utc)
        render_frame(render_base(now, weather()), now, frame, 0)
        frame.write_to_png(args.once)
        return

    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    stream = Stream(RUN / "stream.sock")
    base, base_at, frame_no, shown = None, 0.0, 0, False
    while True:
        start = time.time()
        now = datetime.now(timezone.utc)
        if base is None or start - base_at >= BASE_EVERY:
            base, base_at = render_base(now, weather()), start
            write_state(base["state"])
        if stream.wants_frame():
            shown = render_frame(base, now, frame, frame_no)
            frame_no += 1
            idx = stream.target()
            copy_rgb(frame, stream.bufs[idx][2])
            stream.push(idx)
        deadline = start + 1 / (FPS_PASS if shown else FPS)
        while (left := deadline - time.time()) > 0:
            stream.poll(left)


if __name__ == "__main__":
    main()
