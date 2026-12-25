#!/usr/bin/env python3
"""ASCII animations in the rice's palette, in the spirit of donut.c.

  galaxy      a two-armed spiral galaxy, rotating, seen from above and in front
  blackhole   a black hole's accretion disk, its light bent by the hole (Interstellar-style):
              the far side of the disk arcs over the shadow, the near side passes in front,
              the side turning toward you is brighter

  ascii.py <scene>                                animate in the terminal (q or Ctrl+C quits)
  ascii.py <scene> --frame [--cols N --rows N]    print one frame (ANSI colors; --plain: none;
                                                  --trim: without the empty rows above and below)
  ascii.py <scene> --png OUT [--size WxH]         render one frame as an image (the font: FONT)
  … | ascii.py <scene> --fetch                    stdin's lines (fastfetch) beside the scene: it turns
                                                  for FETCH_SECONDS (any key stops it), then stays

Colors come from the palette (ASCII_PALETTE, read like the sky does). No accent: the scenes keep
their physical colors whatever accent is selected.
"""

import argparse
import math
import os
import select
import shutil
import signal
import sys
import termios
import time
import tty

import numpy as np

sys.dont_write_bytecode = True  # no __pycache__ in the repo
PALETTE = os.environ.get("ASCII_PALETTE", "/config/modules/aspects/palette/palette.toml")
sys.path.insert(0, os.path.dirname(PALETTE))
import palette  # noqa: E402

P = {k: np.array(palette.oklch(*v)[:3]) for k, v in palette.load(PALETTE).items()}
RAMP = np.array(list(" .'`,:;-~=+*xX#%@"))
FONT = os.environ.get("ASCII_FONT", "Iosevka Nerd Font")
FPS = 24


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


# ── Galaxy ───────────────────────────────────────────────────────────────────
class Galaxy:
    TILT = math.radians(58)  # 0: face-on from above; 90: edge-on
    SPIN = 0.12  # radians per second

    def __init__(self, cols, rows, seed=7):
        rng = np.random.default_rng(seed)
        self.cols, self.rows = cols, rows

        # Disk: exponential radii, two logarithmic arms, stars scattered around them.
        n = 9000
        r = np.minimum(rng.exponential(0.30, n) + 0.06, 1.0)
        arm = rng.integers(0, 2, n) * math.pi
        pitch = math.radians(16)  # low pitch: tightly wound arms, about a turn and a half each
        spread = rng.normal(0, 0.10, n) * (0.35 + 0.65 * r)
        theta = np.log(r / 0.06) / math.tan(pitch) + arm + spread / (0.4 + r)
        field = rng.random(n) < 0.12  # some stars between the arms
        theta[field] = rng.uniform(0, 2 * math.pi, field.sum())
        z = rng.normal(0, 0.018, n)
        weight = np.where(field, 0.35, 1.0) * (0.6 + 0.4 * rng.random(n))
        hue = np.clip(r * 1.4 + rng.normal(0, 0.12, n), 0, 1)  # warm inside, blue at the rim

        # Bulge: a squashed ball of old, warm stars.
        m = 1500
        br = np.abs(rng.normal(0, 0.075, m))
        bt = rng.uniform(0, 2 * math.pi, m)
        bz = rng.normal(0, 0.05, m)
        self.r = np.concatenate([r, br])
        self.theta = np.concatenate([theta, bt])
        self.z = np.concatenate([z, bz])
        self.w = np.concatenate([weight, 1.0 + rng.random(m)])
        self.hue = np.concatenate([hue, np.zeros(m)])
        # Colors: bulge gold → arms text → rim blue/teal.
        self.color = np.where(
            (self.hue < 0.35)[:, None],
            mix(P["gold"], P["text"], self.hue / 0.35),
            mix(P["text"], mix(P["blue"], P["teal"], self.hue), (self.hue - 0.35) / 0.65),
        )

    def frame(self, t):
        cols, rows = self.cols, self.rows
        a = self.theta + t * self.SPIN * (1.0 + 0.25 / (0.15 + self.r))  # inner parts a bit faster
        x, y, z = self.r * np.cos(a), self.r * np.sin(a), self.z
        sy = y * math.cos(self.TILT) - z * math.sin(self.TILT)  # screen up/down
        scale = min(cols / 2.05, rows * 2.05 / (2.05 * math.cos(self.TILT) + 0.25))  # fit the tilted disk
        px = (cols / 2 + x * scale).astype(int)
        py = (rows / 2 + sy * scale / 2.05).astype(int)  # cells are about twice as tall as wide
        ok = (px >= 0) & (px < cols) & (py >= 0) & (py < rows)
        idx = py[ok] * cols + px[ok]
        acc = np.zeros(rows * cols)
        rgb = np.zeros((rows * cols, 3))
        np.add.at(acc, idx, self.w[ok])
        np.add.at(rgb, idx, self.color[ok] * self.w[ok, None])
        if not hasattr(self, "ref"):  # exposure fixed on the first frame, so it doesn't flicker
            self.ref = np.percentile(acc[acc > 0], 80) if (acc > 0).any() else 1.0
        light = np.log1p(acc / self.ref * 1.5) / np.log1p(6.0)  # log: the arms show next to the core
        rgb = rgb / np.maximum(acc, 1e-9)[:, None]
        return light.reshape(rows, cols), rgb.reshape(rows, cols, 3)


# ── Black hole ───────────────────────────────────────────────────────────────
class BlackHole:
    """Schwarzschild, rs = 1. Rays from the camera are bent by a = -1.5 h² x / r⁵ (the photon
    orbit equation in Cartesian form) until they hit the disk, fall in, or escape. That geometry is
    computed once; each frame only turns the disk's texture (Keplerian: inner parts faster)."""

    R_IN, R_OUT = 3.0, 9.5
    INCLINE = math.radians(9)  # camera height above the disk plane
    DIST = 26.0

    def __init__(self, cols, rows, seed=3):
        self.cols, self.rows = cols, rows
        cam = np.array([0.0, self.DIST * math.sin(self.INCLINE), -self.DIST * math.cos(self.INCLINE)])
        fwd = -cam / np.linalg.norm(cam)
        right = np.cross(np.array([0.0, 1.0, 0.0]), fwd)
        right /= np.linalg.norm(right)
        up = np.cross(fwd, right)
        fov = math.tan(math.radians(22))
        aspect = rows * 2.05 / cols
        jx = (np.arange(cols) + 0.5) / cols * 2 - 1
        iy = (np.arange(rows) + 0.5) / rows * 2 - 1
        gx, gy = np.meshgrid(jx * fov, -iy * fov * aspect)
        d = fwd + gx[..., None] * right + gy[..., None] * up
        d = (d / np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3)
        n = d.shape[0]

        pos = np.tile(cam, (n, 1))
        vel = d.copy()
        h2 = np.sum(np.cross(pos, vel) ** 2, axis=1)[:, None]
        alive = np.ones(n, bool)
        self.hit = np.zeros(n, bool)
        self.hr = np.zeros(n)
        self.hphi = np.zeros(n)
        self.dop = np.ones(n)
        dt = 0.08
        for _ in range(900):
            if not alive.any():
                break
            r = np.linalg.norm(pos, axis=1, keepdims=True)
            acc = -1.5 * h2 * pos / r**5
            new_vel = vel + acc * dt
            new_pos = pos + new_vel * dt
            # Crossing the disk plane (y = 0) inside the disk: the first one is what we see.
            cross = alive & (np.sign(pos[:, 1]) != np.sign(new_pos[:, 1]))
            if cross.any():
                f = pos[cross, 1] / (pos[cross, 1] - new_pos[cross, 1])
                p = pos[cross] + (new_pos[cross] - pos[cross]) * f[:, None]
                rr = np.hypot(p[:, 0], p[:, 2])
                on = (rr >= self.R_IN) & (rr <= self.R_OUT)
                ids = np.where(cross)[0][on]
                self.hit[ids] = True
                self.hr[ids] = rr[on]
                phi = np.arctan2(p[on, 2], p[on, 0])
                self.hphi[ids] = phi
                # Doppler and gravitational shift: orbital speed toward the light's path to us.
                beta = np.sqrt(1 / (2 * (rr[on] - 1)))
                orbit = np.stack([-np.sin(phi), np.zeros_like(phi), np.cos(phi)], axis=1)
                toward = -new_vel[ids] / np.linalg.norm(new_vel[ids], axis=1, keepdims=True)
                cosang = np.sum(orbit * toward, axis=1)
                gamma = 1 / np.sqrt(1 - beta**2)
                g = np.sqrt(1 - 1 / rr[on]) / (gamma * (1 - beta * cosang))
                self.dop[ids] = g
                alive[ids] = False
            pos, vel = new_pos, new_vel
            rn = np.linalg.norm(pos, axis=1)
            alive &= (rn > 1.0) & (rn < self.DIST * 1.6)

        rng = np.random.default_rng(seed)
        self.seeds = rng.uniform(0, 2 * math.pi, 4)

    def frame(self, t):
        rows, cols = self.rows, self.cols
        r, h = self.hr, self.hit
        phi = self.hphi - t * 1.6 * np.where(h, r, 1.0) ** -1.5 * 6  # Keplerian shear
        lr = np.log(np.where(h, r, 1.0))
        s1, s2, s3, s4 = self.seeds
        tex = (0.62 + 0.22 * np.sin(2 * phi + 9 * lr + s1) + 0.12 * np.sin(5 * phi + 23 * lr + s2)
               + 0.08 * np.sin(13 * phi + 41 * lr + s3) + 0.06 * np.sin(29 * phi + 7 * r + s4))
        heat = np.where(h, (self.R_IN / np.where(h, r, 1.0)) ** 1.6, 0.0)
        edge = np.clip((self.R_OUT - r) / 2.5, 0, 1) * np.clip((r - self.R_IN) / 0.4 + 0.3, 0, 1)
        light = np.where(h, heat * tex * edge * self.dop**2.2, 0.0)  # beaming, softened
        if not hasattr(self, "ref"):  # exposure fixed on the first frame
            self.ref = np.percentile(light[h], 85) if h.any() else 1.0
        light = 1 - np.exp(-light / self.ref * 1.6)
        # Hot white near the hole and on the bright side, gold in the middle, Antares red outside.
        temp = np.clip(heat * self.dop**1.5, 0, 1.4)
        rgb = np.where(
            (temp > 0.55)[:, None],
            mix(P["gold"], P["text"], (temp - 0.55) / 0.6),
            mix(P["alert"], P["gold"], temp / 0.55),
        )
        return light.reshape(rows, cols), rgb.reshape(rows, cols, 3)


SCENES = {"galaxy": Galaxy, "blackhole": BlackHole}


# ── Output ───────────────────────────────────────────────────────────────────
def to_text(light, rgb, color=True, pad=False):
    """One string per row. pad: keep every row at full width (to put text beside it)."""
    chars = RAMP[np.clip((light * (len(RAMP) - 1) + 0.25).astype(int), 0, len(RAMP) - 1)]
    lines = []
    for y in range(light.shape[0]):
        out, last = [], None
        for x in range(light.shape[1]):
            ch = chars[y, x]
            if color and ch != " ":
                # Dim cells toward the background, so faint stars don't shout.
                c = mix(P["sky"], rgb[y, x], 0.35 + 0.65 * light[y, x])
                code = tuple(int(v * 255 + 0.5) for v in c)
                if code != last:
                    out.append("\x1b[38;2;%d;%d;%dm" % code)
                    last = code
            out.append(ch)
        line = "".join(out)
        lines.append((line if pad else line.rstrip()) + ("\x1b[0m" if color else ""))
    return lines if pad else "\n".join(lines)


def to_png(light, rgb, path, width, height):
    import cairo

    rows, cols = light.shape
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    cr = cairo.Context(surf)
    cr.set_source_rgb(*P["sky"])
    cr.paint()
    cw, ch = width / cols, height / rows
    cr.select_font_face(FONT)
    cr.set_font_size(ch * 0.95)
    chars = RAMP[np.clip((light * (len(RAMP) - 1) + 0.25).astype(int), 0, len(RAMP) - 1)]
    for y in range(rows):
        for x in range(cols):
            if chars[y, x] == " ":
                continue
            cr.set_source_rgb(*mix(P["sky"], rgb[y, x], 0.35 + 0.65 * light[y, x]))
            cr.move_to(x * cw, (y + 0.8) * ch)
            cr.show_text(chars[y, x])
    surf.write_to_png(path)


def animate(scene_cls):
    out = sys.stdout
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd) if os.isatty(fd) else None
    scene, size = None, None
    stop = []
    signal.signal(signal.SIGINT, lambda *_: stop.append(1))
    signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
    out.write("\x1b[?1049h\x1b[?25l\x1b[2J")  # alternate screen, hide the cursor
    try:
        if old:
            tty.setcbreak(fd)
        start = time.time()
        while not stop:
            cols, rows = shutil.get_terminal_size()
            if (cols, rows) != size:
                size = (cols, rows)
                if scene_cls is BlackHole:  # the ray tracing takes a moment: say so
                    out.write("\x1b[2J\x1b[H tracing light around the hole …")
                    out.flush()
                scene = scene_cls(cols, rows - 1)
                out.write("\x1b[2J")
            t0 = time.time()
            light, rgb = scene.frame(t0 - start)
            out.write("\x1b[H" + "\x1b[K\n".join(to_text(light, rgb).split("\n")) + "\x1b[K\x1b[J")
            out.flush()
            wait = max(0.0, 1 / FPS - (time.time() - t0))
            if old and select.select([fd], [], [], wait)[0]:
                if os.read(fd, 16) in (b"q", b"Q", b"\x1b"):
                    break
            elif not old:
                time.sleep(wait)
    finally:
        if old:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        out.flush()


def fetch(scene_cls, cols=46, rows=20, gap=3):
    """The scene beside stdin's lines, turning for FETCH_SECONDS or until a key, then left in place."""
    info = sys.stdin.read().rstrip("\n").split("\n")
    width = shutil.get_terminal_size().columns
    if width < cols + gap + 30:  # too narrow for both: just the text
        print("\n".join(info))
        return
    scene = scene_cls(cols, rows)
    light, _ = scene.frame(0.0)
    keep = np.where(light.max(axis=1) > 0.2)[0]  # the rows that have the disk, as the static logo
    top, bottom = (keep[0], keep[-1] + 1) if len(keep) else (0, rows)
    height = max(bottom - top, len(info))
    lift = (height - (bottom - top)) // 2  # the scene centred against the text

    def draw(t, first):
        light, rgb = scene.frame(t)
        art = to_text(light[top:bottom], rgb[top:bottom], pad=True)
        blank = " " * cols
        out = [] if first else ["\x1b[%dF" % height]  # back to the block's first line
        for i in range(height):
            a = art[i - lift] if 0 <= i - lift < len(art) else blank
            out.append(a + " " * gap + (info[i] if i < len(info) else "") + "\x1b[0m\x1b[K\n")
        sys.stdout.write("".join(out))
        sys.stdout.flush()

    seconds = float(os.environ.get("FETCH_SECONDS", "2.5"))
    try:
        tty_fd = os.open("/dev/tty", os.O_RDONLY | os.O_NONBLOCK)
    except OSError:
        tty_fd = None
    old = termios.tcgetattr(tty_fd) if tty_fd is not None else None
    sys.stdout.write("\x1b[?25l")
    try:
        if old:
            tty.setcbreak(tty_fd)
        start = time.time()
        draw(0.0, True)
        while (t := time.time() - start) < seconds:
            if tty_fd is not None and select.select([tty_fd], [], [], 1 / FPS)[0]:
                os.read(tty_fd, 64)  # a key: stop here (and swallow it)
                break
            elif tty_fd is None:
                time.sleep(1 / FPS)
            draw(t, False)
    except KeyboardInterrupt:
        pass
    finally:
        if old:
            termios.tcsetattr(tty_fd, termios.TCSADRAIN, old)
        if tty_fd is not None:
            os.close(tty_fd)
        sys.stdout.write("\x1b[?25h")
        sys.stdout.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scene", choices=SCENES)
    p.add_argument("--frame", action="store_true", help="print one frame and exit")
    p.add_argument("--fetch", action="store_true", help="stdin's lines beside a short animation")
    p.add_argument("--png", metavar="OUT", help="render one frame to a PNG")
    p.add_argument("--cols", type=int, default=60)
    p.add_argument("--rows", type=int, default=26)
    p.add_argument("--size", default="1920x1080", help="PNG size")
    p.add_argument("--t", type=float, default=2.0, help="time of the frame, seconds")
    p.add_argument("--plain", action="store_true", help="no colors")
    p.add_argument("--trim", action="store_true", help="drop rows above and below with only faint stars")
    a = p.parse_args()
    cls = SCENES[a.scene]
    if a.png:
        w, h = (int(v) for v in a.size.split("x"))
        light, rgb = cls(a.cols, a.rows).frame(a.t)
        to_png(light, rgb, a.png, w, h)
    elif a.fetch:
        fetch(cls)
    elif a.frame:
        light, rgb = cls(a.cols, a.rows).frame(a.t)
        if a.trim:
            rows = np.where(light.max(axis=1) > 0.2)[0]
            if len(rows):
                light, rgb = light[rows[0]:rows[-1] + 1], rgb[rows[0]:rows[-1] + 1]
        print(to_text(light, rgb, color=not a.plain))
    else:
        animate(cls)


if __name__ == "__main__":
    main()
