#!/usr/bin/env python3
"""Live sky: the real sky straight overhead at SKY_LAT/SKY_LON, streamed to Noctalia.

Looking up at the zenith (stereographic), with the ground invisible: the sky carries on below
the horizon. SKY_ZOOM 1 puts the horizon at the screen's corners; less shows more. SKY_STRETCH
squashes the dome vertically, so more sky fits at the cost of wider constellation shapes.
SKY_UP is the azimuth at the top of the screen.

  base    stars, names, Milky Way, constellations, Moon, planets, moonlight   every BASE_EVERY s
  frame   twinkle and satellites over the cached base                      SKY_FPS (more during passes)

Frames go to the `delorianec/sky` Noctalia plugin over its pixel-stream socket
(SOCK_SEQPACKET + memfd, see Noctalia's "Pixel streams" docs). Network (cached, optional): CelesTrak.

  sky.py                                   companion (systemd user unit `sky`)
  sky.py --once out.png [--at ISO-TIME]    render one frame to a PNG

The companion also keeps the latest frame as a PNG at SKY_LAST (every LAST_EVERY s, and when it
stops): the lock screen's and the login screen's wallpaper.
"""

import argparse
import csv
import fcntl
import math
import mmap
import os
import re
import selectors
import signal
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
from skyfield.api import EarthSatellite, Star, load, load_file, wgs84

env = os.environ
LAT, LON = float(env["SKY_LAT"]), float(env["SKY_LON"])
PLACE = env.get("SKY_PLACE", "")
W, H = (int(v) for v in env.get("SKY_SIZE", "1920x1080").split("x"))
UP = float(env.get("SKY_UP", "270"))  # azimuth at the top of the screen; 270: west up, south right
ZOOM = float(env.get("SKY_ZOOM", "0.85"))  # 1: the horizon at the corners; less shows more sky
STRETCH = float(env.get("SKY_STRETCH", "0.6"))  # 0: round dome; 1: horizon ellipse matches the screen
FPS = float(env.get("SKY_FPS", "2"))  # twinkle
FPS_PASS = float(env.get("SKY_FPS_PASS", "6"))  # while a satellite is in view
LINES = env.get("SKY_LINES", "1") == "1"
NAMES = env.get("SKY_NAMES", "1") == "1"
FONT = env.get("SKY_FONT", "Iosevka NF")
GRID = env.get("SKY_GRID", "1") == "1"  # right ascension / declination lines
READOUT = env.get("SKY_READOUT", "1") == "1"  # the chart's legend, top left: Sun, Moon, planets, passes
# The desktop's layout (logical px at 1080p), shared with Noctalia's widgets (noctalia/config.toml):
# the readout sits bottom right, the PC stats bottom left, in the same 14 px text, no boxes.
MARGIN_X, MARGIN_BOTTOM = 110, 100
BOX_TEXT = 14  # Noctalia's body text
BAR = 40  # the bar's height plus a little: edge arrows stay below it
CACHE = Path(env.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "sky"
RUN = Path(env.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "sky"

BASE_EVERY = 60
MOON_MILKY = 0.4  # how much of the Milky Way a full Moon leaves
DUSK = (4.5, 8.0)  # satellites fade in as the Sun goes this far below the horizon (degrees)
SHADOW_EDGE = 120  # km of track over which a satellite fades into Earth's shadow
LAST = env.get("SKY_LAST", "")  # where to keep the latest frame; empty: don't
LAST_EVERY = 300
TLE_EVERY = 6 * 3600  # CelesTrak asks for no more than every 2 h
# Always drawn (dim while in Earth's shadow) and labelled. Hubble never rises at Lublin's latitude.
NAMED = {25544: "ISS", 48274: "TIANGONG"}
STATION = "\U000F1383"  # Nerd Font md-space_station, before their names
# Plus CelesTrak's ~150 brightest satellites, drawn only when they'd really be visible.
PLANETS = {"VENUS": ("venus", -4.2), "JUPITER": ("jupiter barycenter", -2.4), "MARS": ("mars", 0.5),
           "SATURN": ("saturn barycenter", 0.7), "MERCURY": ("mercury", 0.0)}

CX, CY = W / 2, H / 2
R = ZOOM * math.hypot(W, H) / 2  # horizontal horizon radius on screen
RY = R / (1 + STRETCH * (W / H - 1))  # vertical one: squashed, so more sky fits top to bottom
S = H / 1080  # size scale for dots, strokes and type
DITHER_NOISE = np.random.default_rng(1).integers(-1, 2, (H, W, 1), dtype=np.int16)


# ── Colors: the rice's palette (aspects/palette/palette.toml), read live ─────
sys.dont_write_bytecode = True  # no __pycache__ in the repo
PALETTE = env.get("SKY_PALETTE", "/config/modules/aspects/palette/palette.toml")
sys.path.insert(0, os.path.dirname(PALETTE))
import palette  # noqa: E402

oklch = palette.oklch
P = palette.load(PALETTE)
LINE, LABEL, MILKY = oklch(*P["line"]), oklch(*P["text_dim"]), oklch(*P["text_dim"])
TEXT = oklch(*P["text"])  # the readout's values
GOLD, GOLD_DIM = oklch(*P["accent"]), oklch(*P["accent_dim"])  # the selected accent
SAT, MOON = oklch(*P["text"]), oklch(*P["text"])


def lifted(color, by):
    """A palette color made lighter by `by` in OKLCH lightness."""
    L, C, h, a = color
    return oklch(L + by, C, h, a)


# Always night: the real sky overhead, as if the Sun weren't there. The Moon still lights it.
def sky_color(moon_bright):
    return lifted(P["sky"], 0.035 * moon_bright)


def limiting_mag(moon_bright):
    # Suburban dark sky; a bright Moon washes out faint stars and the Milky Way.
    return 6.0 - 2.4 * moon_bright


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


def load_faint():
    """Stars from magnitude 6.5 to 8.5 (binocular depth): the Milky Way's dust, and its shape."""
    ra, dec, mag = np.loadtxt(env["SKY_FAINT"], delimiter=",", skiprows=1, unpack=True)
    return Star(ra_hours=ra, dec_degrees=dec), mag


STARS, HIP_INDEX, MAG, TINT, STAR_NAMES = load_stars()
SEGMENTS, MEMBERS, CON_NAMES = load_constellations(HIP_INDEX)
FAINT, FAINT_MAG = load_faint() if env.get("SKY_FAINT") else (None, None)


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
    """Alt/az (n_sats × n_times, degrees) and sunlight (0–1) for every satellite at `times`."""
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
    # Into Earth's shadow over ~120 km of track (~15 s), not at once: about how they really dim.
    off_axis = np.linalg.norm(pos[:, 0] - along[:, None] * sun_dir, axis=-1)
    light = np.where(along > 0, 1.0, np.clip((off_axis - 6371) / SHADOW_EDGE + 0.5, 0, 1))
    alt[err != 0] = -90
    return alt, az, light


# ── Geometry: looking straight up ────────────────────────────────────────────
def project(alt, az):
    """Stereographic from the zenith; looking up, east is mirrored relative to a map."""
    r = np.tan(np.radians(90 - np.asarray(alt, float)) / 2)  # 1 at the horizon
    a = np.radians(np.asarray(az, float) - UP)
    return CX - R * r * np.sin(a), CY - RY * r * np.cos(a)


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


# ── Drawing ──────────────────────────────────────────────────────────────────
def glow(cr, x, y, radius, color, alpha):
    g = cairo.RadialGradient(x, y, 0, x, y, radius)
    g.add_color_stop_rgba(0, *color[:3], alpha)
    g.add_color_stop_rgba(1, *color[:3], 0)
    cr.set_source(g)
    cr.arc(x, y, radius, 0, 2 * math.pi)
    cr.fill()


TEXT_ALPHA = 0.7  # every label: one color (text_dim), one opacity


def _type(cr, size):
    cr.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size * S)


def text_width(cr, text, size=11.5, spacing=0.8):
    _type(cr, size)
    text = text.upper()
    return sum(cr.text_extents(ch).x_advance for ch in text) + spacing * S * (len(text) - 1)


def label(cr, x, y, text, alpha=TEXT_ALPHA, size=11.5, spacing=0.8, align="left", color=None):
    """Small uppercase type with tracking; returns its width."""
    total = text_width(cr, text, size, spacing)
    x -= total if align == "right" else total / 2 if align == "center" else 0
    cr.set_source_rgba(*(color or LABEL)[:3], alpha)
    for ch in text.upper():
        cr.move_to(x, y)
        cr.show_text(ch)
        x += cr.text_extents(ch).x_advance + spacing * S
    return total


def callout(cr, x, y, r, text, placed):
    """Diagram-style label: a leader from just outside the body to an elbow, then the underline
    the name sits on. It points outward from the screen's centre (so labels on the lower half go
    down), else the first other diagonal that doesn't hit a label in `placed` (boxes, appended
    to) or the screen edge."""
    gap, rise, height = r + 3 * S, 12 * S, 14 * S
    width = text_width(cr, text) + 6 * S
    out = (1 if x >= CX else -1, 1 if y >= CY else -1)
    for dx, dy in [out] + [d for d in ((1, -1), (1, 1), (-1, -1), (-1, 1)) if d != out]:
        x0, y0 = x + dx * gap * 0.7071, y + dy * gap * 0.7071
        ex, ey = x0 + dx * rise, y0 + dy * rise
        x1, x2 = (ex, ex + width) if dx > 0 else (ex - width, ex)
        box = (x1, ey - height, x2, ey + 2 * S)
        clear = all(box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3] for b in placed)
        if clear and box[0] > 4 * S and box[2] < W - 4 * S and box[1] > 4 * S and box[3] < H - 4 * S:
            break
    placed.append(box)
    label(cr, x1 + 3 * S, ey - 3 * S, text)
    cr.move_to(x0, y0)
    cr.line_to(ex, ey)
    cr.line_to(x2 if dx > 0 else x1, ey)
    cr.set_line_width(0.7 * S)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_source_rgba(*LABEL[:3], 0.45)
    cr.stroke()


def edge_arrow(cr, az, color, text):
    """A station off screen: a chevron at the screen's edge pointing its way, its name just inside.
    The direction from the centre depends only on azimuth in this projection, so it holds even for
    a station far below the horizon (where projecting its altitude would run off to infinity)."""
    ex, ey = project(0.0, az)
    dx, dy = float(ex) - CX, float(ey) - CY
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    m, top = 16 * S, (16 + BAR) * S
    tx = ((W / 2 - m) / abs(ux)) if ux else math.inf
    ty = (((CY - top) if uy < 0 else (H / 2 - m)) / abs(uy)) if uy else math.inf
    t = min(tx, ty)
    px, py = CX + t * ux, CY + t * uy
    vx, vy = -uy, ux
    size = 6 * S
    cr.move_to(px - ux * size + vx * size, py - uy * size + vy * size)
    cr.line_to(px, py)
    cr.line_to(px - ux * size - vx * size, py - uy * size - vy * size)
    cr.set_line_width(1.6 * S)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgba(*color[:3], 0.9)
    cr.stroke()
    # The name inward from the chevron, kept on screen.
    width = text_width(cr, text)
    lx = min(max(px - ux * (size + 6 * S + width / 2), m + width / 2), W - m - width / 2)
    ly = min(max(py - uy * (size + 12 * S) + 4 * S, top + 10 * S), H - m)
    label(cr, lx, ly, text, align="center")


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


# The Moon's surface: NASA's LRO albedo map (equirectangular, longitude 0 at the centre).
# Softened on load: blurred so craters and rays dissolve into the maria, and lower in contrast.
def _soft_moon(path, passes=6, contrast=0.65):
    m = np.fromfile(path, np.uint8).reshape(512, 1024) / 255
    for _ in range(passes):  # box blur, wrapping in longitude
        m = sum(np.roll(m, d, 1) for d in range(-2, 3)) / 5
        m = sum(np.roll(m, d, 0) for d in range(-2, 3)) / 5
    return m.mean() + (m - m.mean()) * contrast


_moon_map = env.get("SKY_MOON_MAP")
MOON_MAP = _soft_moon(_moon_map) if _moon_map else None


def moon_surface(r, north, west, sun_vec):
    """Per-pixel Moon: the real albedo map × real lighting, supersampled ×3 for clean edges."""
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
    if MOON_MAP is not None:
        col = ((lon + 180) / 360 * MOON_MAP.shape[1]).astype(int) % MOON_MAP.shape[1]
        row = np.clip(((90 - lat) / 180 * MOON_MAP.shape[0]).astype(int), 0, MOON_MAP.shape[0] - 1)
        alb = MOON_MAP[row, col]
    else:
        alb = np.full(u.shape, 0.6)
    light = np.clip((u * sun_vec[0] + v * sun_vec[1] + z * sun_vec[2]) * 5 + 0.15, 0, 1)
    shade = alb * (0.82 + 0.18 * z) * light + 0.045 * alb  # limb darkening; earthshine on the dark side
    img = np.zeros((n, n, 4))
    for ch in range(3):
        img[..., 2 - ch] = np.clip(shade * MOON[ch] * 1.45, 0, 1)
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


def on_screen(x, y, margin=0.0):
    return (x > -margin) & (x < W + margin) & (y > -margin) & (y < H + margin)


def _grid_lines():
    """Declination circles every 30° and right-ascension meridians every 2 h, as point runs."""
    runs = [(np.arange(0, 24.01, 0.1), np.full(241, d), d == 0) for d in (-60, -30, 0, 30, 60)]
    runs += [(np.full(161, h), np.arange(-80, 80.1, 1.0), False) for h in range(0, 24, 2)]
    ra = np.concatenate([r for r, _, _ in runs])
    dec = np.concatenate([d for _, d, _ in runs])
    sizes = [len(r) for r, _, _ in runs]
    return Star(ra_hours=ra, dec_degrees=dec), sizes, [eq for _, _, eq in runs]


GRID_POINTS, GRID_SIZES, GRID_EQUATOR = _grid_lines()


def draw_grid(cr, t):
    """The celestial coordinate grid, very faint; it turns with the stars."""
    x, y = project(*altaz(GRID_POINTS, t))
    near = on_screen(x, y, W / 2)
    cr.set_line_width(0.8 * S)
    for equator in (False, True):
        start = 0
        for size, eq in zip(GRID_SIZES, GRID_EQUATOR):
            if eq == equator:
                pen = False
                for k in range(start, start + size):
                    if not near[k] or (pen and abs(x[k] - x[k - 1]) + abs(y[k] - y[k - 1]) > W / 4):
                        pen = False  # off screen, or a jump: lift the pen
                        continue
                    (cr.line_to if pen else cr.move_to)(x[k], y[k])
                    pen = True
            start += size
        cr.set_source_rgba(*LINE[:3], 0.75 if equator else 0.45)
        cr.stroke()


def draw_milky_way(cr, surf, alt, az, darkness):
    """The real Milky Way: a glow from where faint stars crowd (their density above the sky-wide
    background), and the faint stars themselves as dust. `darkness` 0–1 fades both."""
    x, y = project(alt, az)
    ok = on_screen(x, y)
    x, y, mag = x[ok], y[ok], FAINT_MAG[ok]

    k = 12  # glow: density on a coarse grid, smoothed, background subtracted
    grid = np.zeros((H // k + 1, W // k + 1))
    np.add.at(grid, ((y / k).astype(int), (x / k).astype(int)), 1)
    for _ in range(9):
        grid = sum(np.roll(np.roll(grid, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    base, top = np.percentile(grid, 50), np.percentile(grid, 99.5)
    if top > base:
        a = np.clip((grid - base) / (top - base), 0, 1) ** 1.2 * 0.30 * darkness
        img = np.zeros(grid.shape + (4,), np.uint8)
        for c in range(3):
            img[..., 2 - c] = (MILKY[c] * a * 255).astype(np.uint8)
        img[..., 3] = (a * 255).astype(np.uint8)
        paint_scaled(cr, image_surface(img), k)

    surf.flush()  # dust: one pixel per star, brighter for brighter stars, added in one pass
    light = np.zeros((H, W))
    np.add.at(light, (y.astype(int), x.astype(int)), np.clip((8.7 - mag) / 2.2, 0.15, 1) * 0.42 * darkness)
    px = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :W, :3]
    tint = np.array(MILKY[:3])[::-1] * 255  # BGR
    px[:] = np.clip(px + np.minimum(light, 1)[..., None] * (tint - px), 0, 255).astype(np.uint8)
    surf.mark_dirty()


# ── Readout: the chart's legend ──────────────────────────────────────────────
_readout = {"day": None, "sun": "", "passes_at": 0.0, "passes": {}}
PHASES = ["NEW", "WAXING CRESCENT", "FIRST QUARTER", "WAXING GIBBOUS", "FULL", "WANING GIBBOUS",
          "LAST QUARTER", "WANING CRESCENT"]


def _local(t):
    return t.utc_datetime().astimezone().strftime("%H:%M")


def _sun_today(t):
    """Today's sunrise and sunset, local time; computed once a day."""
    day = t.utc_datetime().astimezone().date()
    if _readout["day"] != day:
        start = datetime.combine(day, datetime.min.time()).astimezone()
        t0, t1 = ts.from_datetime(start), ts.from_datetime(start + timedelta(days=1))
        observer = eph["earth"] + site
        rise, _ = almanac.find_risings(observer, sun, t0, t1)
        sets, _ = almanac.find_settings(observer, sun, t0, t1)
        parts = ([f"RISE {_local(rise[0])}"] if len(rise) else []) + ([f"SET {_local(sets[0])}"] if len(sets) else [])
        _readout.update(day=day, sun="  ".join(parts) or "NO RISE OR SET")
    return _readout["sun"]


def _passes(t):
    """The next pass above 10° of each station in the coming day; recomputed every 10 minutes."""
    if time.time() - _readout["passes_at"] < 600:
        return _readout["passes"]
    _readout["passes_at"] = time.time()
    found = {}
    text = (CACHE / "tle.txt").read_text() if (CACHE / "tle.txt").exists() else ""
    rows = [r.rstrip() for r in text.splitlines() if r.strip()]
    for i in range(len(rows) - 1):
        if rows[i].startswith("1 ") and rows[i + 1].startswith("2 ") and int(rows[i][2:7]) in NAMED:
            name = NAMED[int(rows[i][2:7])]
            sat = EarthSatellite(rows[i], rows[i + 1], name, ts)
            times, events = sat.find_events(site, t, t + 1.0, altitude_degrees=10.0)
            for k, ev in enumerate(events):
                if ev == 0:  # rises above 10°: the next pass starts
                    peak = next((times[j] for j in range(k, len(events)) if events[j] == 1), times[k])
                    alt = (sat - site).at(peak).altaz()[0].degrees
                    found[name] = f"{_local(times[k])}  MAX {alt:.0f}°"
                    break
            found.setdefault(name, "NONE IN 24 H")
    _readout["passes"] = found
    return found


def draw_readout(cr, t, moon_alt, illum):
    """The chart's legend, bottom right, in Noctalia's desktop-widget text (14 px, no box), keys
    and values meeting at one gap. Returns the area it takes."""
    lst = (t.gmst + LON / 15) % 24
    phase = float(almanac.moon_phase(eph, t).degrees)
    rows = [("LST", f"{int(lst):02d}:{int(lst % 1 * 60):02d}"),
            ("SUN", _sun_today(t)),
            ("MOON", f"{PHASES[int((phase + 22.5) // 45) % 8]}  {illum * 100:.0f}%  {'UP' if moon_alt > 0 else 'DOWN'}")]
    up = [name for name, (key, _) in PLANETS.items() if altaz(eph[key], t)[0] > 0]
    rows.append(("PLANETS", "  ".join(up) or "NONE UP"))
    try:
        rows += [(f"{STATION} {name}", when) for name, when in _passes(t).items()]
    except Exception as e:  # no elements yet, or skyfield trouble: the rest still shows
        print(f"sky: passes: {e}", file=sys.stderr)
    place = f"{PLACE.upper()}  {abs(LAT):.2f}°{'N' if LAT >= 0 else 'S'} {abs(LON):.2f}°{'E' if LON >= 0 else 'W'}"
    rows.insert(0, ("SKY", place))

    # Two columns meeting at one gap: keys right-aligned to it, values left-aligned from it.
    size, line, gap = BOX_TEXT, BOX_TEXT * 1.6, 8 * S
    val_w = max(text_width(cr, v, size, 0) for _, v in rows)
    key_w = max(text_width(cr, k, size, 0) for k, _ in rows)
    right, bottom = W - MARGIN_X * S, H - MARGIN_BOTTOM * S
    mid = right - val_w - gap  # the gap's left edge
    top = bottom - line * len(rows) * S
    for i, (k, v) in enumerate(rows):
        y = top + (line * i + size * 1.05) * S
        label(cr, mid, y, k, 1.0, size=size, spacing=0, align="right")
        label(cr, mid + 2 * gap, y, v, 1.0, size=size, spacing=0, color=TEXT)
    return (mid - key_w - gap, top - gap, right + gap, bottom + gap)


def render_base(now):
    t = ts.from_datetime(now)
    sun_alt, sun_az = altaz(sun, t)
    moon_alt, moon_az = altaz(moon, t)
    illum = float(almanac.fraction_illuminated(eph, "moon", t))
    moon_bright = illum if moon_alt > 0 else 0.0
    lim = limiting_mag(moon_bright)

    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(surf)
    zen = sky_color(moon_bright)
    cr.set_source_rgba(*zen)  # no horizon, so no horizon haze: one tone
    cr.paint()
    if on_screen(*project(moon_alt, moon_az), 400 * S):
        mx, my = project(moon_alt, moon_az)
        glow(cr, float(mx), float(my), R * 0.35, MOON, 0.06 * moon_bright)
    surf.flush()  # ±1 noise on the dark gradient hides 8-bit banding
    px = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :W, :3]
    px[:] = np.clip(px.astype(np.int16) + DITHER_NOISE, 0, 255).astype(np.uint8)
    surf.mark_dirty()

    if FAINT is not None:  # moonlight dims it (to MOON_MILKY under a full Moon) but never hides it
        draw_milky_way(cr, surf, *altaz(FAINT, t), 1.0 - (1.0 - MOON_MILKY) * moon_bright)

    alt, az = altaz(STARS, t)
    x, y = project(alt, az)
    dark = lim > 2.5
    near = on_screen(x, y, W)  # endpoints far off screen (near the nadir) would streak across
    if GRID:
        draw_grid(cr, t)
    if LINES and dark:  # thin, and stopping short of the stars they join
        cr.set_line_width(0.7 * S)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for want, color, a in ((False, LINE, 0.62), (True, GOLD_DIM, 0.42)):  # Sagittarius, a touch warmer
            for i, j, sgr in SEGMENTS:
                if sgr != want or not (near[i] and near[j]):
                    continue
                dx, dy = x[j] - x[i], y[j] - y[i]
                length = math.hypot(dx, dy)
                gi, gj = star_radius(MAG[i]) + 4 * S, star_radius(MAG[j]) + 4 * S
                if length <= gi + gj + 2 * S:
                    continue
                ux, uy = dx / length, dy / length
                cr.move_to(x[i] + ux * gi, y[i] + uy * gi)
                cr.line_to(x[j] - ux * gj, y[j] - uy * gj)
            cr.set_source_rgba(*color[:3], a)
            cr.stroke()
    placed = []  # label boxes, so callouts can dodge each other
    if READOUT:  # before the labels, so they all steer around it
        placed.append(draw_readout(cr, t, moon_alt, illum))
    if NAMES and dark:  # constellation names, very faint, at the middle of their visible stars
        for con, idx in MEMBERS.items():
            idx = [i for i in idx if on_screen(x[i], y[i])]
            if len(idx) >= 3:
                cx_, cy_ = float(np.mean(x[idx])), float(np.mean(y[idx]))
                name = CON_NAMES.get(con, con)
                half = text_width(cr, name, 11, 2.5) / 2 + 8 * S
                if any(cx_ + half > b[0] and cx_ - half < b[2] and cy_ + 8 * S > b[1] and cy_ - 14 * S < b[3]
                       for b in placed):
                    continue
                label(cr, cx_, cy_, name, 0.16, size=11, spacing=2.5, align="center")

    vis = np.where((MAG < lim + 0.6) & on_screen(x, y, 10))[0]
    twinkle = []
    for i in vis:
        fade = min(1.0, (lim + 0.6 - MAG[i]) / 1.2)
        r = star_radius(MAG[i])
        if MAG[i] < 1.5:
            glow(cr, x[i], y[i], r * 5, TINT[i], 0.18 * fade)
        cr.arc(x[i], y[i], r, 0, 2 * math.pi)
        cr.set_source_rgba(*TINT[i][:3], fade)
        cr.fill()
        if MAG[i] < 3.0:
            twinkle.append((float(x[i]), float(y[i]), r))
        if NAMES and STAR_NAMES[i] and MAG[i] < 1.6:
            callout(cr, float(x[i]), float(y[i]), r, STAR_NAMES[i], placed)

    for name, (key, pmag) in PLANETS.items():
        palt, paz = altaz(eph[key], t)
        if pmag < lim + 1 and on_screen(*project(palt, paz), 10):
            px_, py_ = (float(v) for v in project(palt, paz))
            glow(cr, px_, py_, 10 * S, GOLD_DIM, 0.25)
            r = (3.0 if pmag < -1 else 2.3) * S
            cr.arc(px_, py_, r, 0, 2 * math.pi)
            cr.set_source_rgba(*GOLD_DIM)
            cr.fill()
            if NAMES:
                callout(cr, px_, py_, r, name, placed)

    if on_screen(*project(moon_alt, moon_az), 40 * S):
        draw_moon(cr, t, moon_alt, moon_az, sun_alt, sun_az, illum, 26 * S)

    return {"surface": surf, "twinkle": twinkle, "bg": zen, "sun_alt": float(sun_alt), "labels": placed,
            "readout": placed[0] if READOUT else None}


def render_frame(base, now, frame, frame_no):
    """Copy the base into `frame`, add twinkle and satellites. Returns whether a satellite shows."""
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
    if base["readout"]:  # satellites pass behind the readout's box, not over it
        x0, y0, x1, y1 = base["readout"]
        cr.rectangle(0, 0, W, H)
        cr.rectangle(x0, y0, x1 - x0, y1 - y0)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.clip()
    sats = satellites()
    if sats["arr"] is not None:
        alt, az, light = sat_altaz(sats, [now - timedelta(seconds=3 * k) for k in range(16)])
        # How dark the sky is for them: fading in through dusk (Sun 4.5° → 8° down), not at a line.
        sun_alt = float(altaz(sun, ts.from_datetime(now))[0])
        dark = min(1.0, max(0.0, (-sun_alt - DUSK[0]) / (DUSK[1] - DUSK[0])))
        seen = light * dark  # 0: invisible, 1: sunlit against a dark sky
        sx, sy = project(alt[:, 0], az[:, 0])
        in_view = on_screen(sx, sy, 20) & (alt[:, 0] > -60)
        shade = lambda v: tuple(a + (b - a) * v for a, b in zip(GOLD_DIM, GOLD))
        for i in np.where(sats["named"] & ~in_view)[0]:  # stations elsewhere: an arrow at the edge
            if NAMES:
                edge_arrow(cr, float(az[i, 0]), shade(float(seen[i])), f"{STATION} {sats['names'][i]}")
        for i in np.where(in_view)[0]:
            named, v = bool(sats["named"][i]), float(seen[i])
            if not named and v < 0.01:
                continue  # unnamed ones only as far as they're sunlit against a dark sky
            shown = True
            color = shade(v) if named else SAT
            fade = 1.0 if named else v
            tx, ty = project(alt[i], az[i])
            cr.set_line_width((1.6 if named else 1.1) * S)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for k in range(15):  # 45 s of trail, fading out
                cr.move_to(tx[k], ty[k])
                cr.line_to(tx[k + 1], ty[k + 1])
                cr.set_source_rgba(*color[:3], (0.55 if named else 0.35) * (1 - k / 15) * fade)
                cr.stroke()
            x0, y0 = float(tx[0]), float(ty[0])
            glow(cr, x0, y0, (12 if named else 7) * S, color, (0.15 + 0.2 * v) if named else 0.35 * v)
            cr.arc(x0, y0, (2.6 if named else 1.6) * S, 0, 2 * math.pi)
            cr.set_source_rgba(*color[:3], fade)
            cr.fill()
            if named and NAMES:
                callout(cr, x0, y0, 2.6 * S, f"{STATION} {sats['names'][i]}", list(base["labels"]))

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


def save_last(frame):
    """The frame as SKY_LAST, replaced atomically so readers never see half a PNG."""
    if not LAST:
        return
    tmp = LAST + ".tmp"
    try:
        frame.write_to_png(tmp)
        os.chmod(tmp, 0o644)  # the greeter reads it as another user
        os.replace(tmp, LAST)
    except OSError as e:
        print(f"sky: can't save {LAST}: {e}", file=sys.stderr)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--once", metavar="PNG")
    p.add_argument("--at", help="ISO time for --once (default: now)")
    args = p.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    frame = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)

    if args.once:
        now = datetime.fromisoformat(args.at).astimezone(timezone.utc) if args.at else datetime.now(timezone.utc)
        render_frame(render_base(now), now, frame, 0)
        frame.write_to_png(args.once)
        return

    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    # One stream per viewer: the background layer, and the lock screen's widget (plugin `lock`).
    streams = [Stream(RUN / "stream.sock"), Stream(RUN / "lock.sock")]
    base, base_at, frame_no, shown, last_at = None, 0.0, 0, False, 0.0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # systemd stops us: save the last frame
    try:
        while True:
            start = time.time()
            now = datetime.now(timezone.utc)
            if base is None or start - base_at >= BASE_EVERY:
                base, base_at = render_base(now), start
            wanting = [st for st in streams if st.wants_frame()]
            if wanting:
                shown = render_frame(base, now, frame, frame_no)
                frame_no += 1
                for st in wanting:
                    idx = st.target()
                    copy_rgb(frame, st.bufs[idx][2])
                    st.push(idx)
            if not wanting and start - last_at >= LAST_EVERY:
                render_frame(base, now, frame, frame_no)  # nobody's watching, but keep SKY_LAST fresh
            if start - last_at >= LAST_EVERY:
                save_last(frame)
                last_at = start
            deadline = start + 1 / (FPS_PASS if shown else FPS)
            while (left := deadline - time.time()) > 0:
                for st in streams:  # each waits a share; together no longer than the frame
                    st.poll(left / len(streams))
                    left = deadline - time.time()
    finally:
        if base is not None:
            render_frame(base, datetime.now(timezone.utc), frame, frame_no)
            save_last(frame)


if __name__ == "__main__":
    main()
