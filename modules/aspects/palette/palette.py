#!/usr/bin/env python3
"""The rice's palette (palette.toml, OKLCH) as sRGB for everything that needs it.

  palette.py noctalia palette.toml   Noctalia palette JSON (format 2) on stdout
  palette.py umbriel  palette.toml   Umbriel [colors] TOML on stdout
  palette.py check    palette.toml   every color, with a warning for any outside sRGB

Also imported by the sky: load() gives {name: (L, C, h, alpha)}, oklch() → RGBA floats.
"""

import json
import math
import re
import sys
import tomllib

_OKLCH = re.compile(r"oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*(?:/\s*([\d.]+))?\s*\)")


def oklch(L, C, h, a=1.0):
    """OKLCH → sRGB floats (0–1) plus alpha, clipped to the sRGB gamut."""
    return _to_srgb(L, C, h)[0] + (a,)


def _to_srgb(L, C, h):
    ar, br = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l_ = (L + 0.3963377774 * ar + 0.2158037573 * br) ** 3
    m_ = (L - 0.1055613458 * ar - 0.0638541728 * br) ** 3
    s_ = (L - 0.0894841775 * ar - 1.2914855480 * br) ** 3
    lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
           -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
           -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    gamma = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    in_gamut = all(-1e-4 <= v <= 1 + 1e-4 for v in lin)
    return tuple(min(1, max(0, gamma(max(0, v)))) for v in lin), in_gamut


def parse(text):
    m = _OKLCH.fullmatch(text.strip())
    if not m:
        raise ValueError(f"not an oklch() color: {text!r}")
    L, C, h, a = m.groups()
    return float(L), float(C), float(h), float(a) if a else 1.0


def load(path):
    """{name: (L, C, h, alpha)} for the ten colors."""
    with open(path, "rb") as f:
        return {k: parse(v) for k, v in tomllib.load(f).items()}


def hexcode(color, alpha=False):
    r, g, b, a = oklch(*color)
    out = "#" + "".join(f"{round(v * 255):02x}" for v in (r, g, b))
    return out + (f"{round(a * 255):02x}" if alpha else "")


def noctalia(p):
    """Noctalia's palette roles, all from the ten colors; it derives terminal colors itself."""
    roles = {
        "surface": "surface", "surface_container": "raised", "hover": "raised", "outline_variant": "line",
        "on_surface": "text", "on_surface_variant": "text_dim", "on_hover": "text",
        "primary": "gold", "on_primary": "sky", "secondary": "teal", "on_secondary": "sky",
        "tertiary": "gold_dim", "on_tertiary": "sky", "error": "alert", "on_error": "sky",
    }
    dark = {role: hexcode(p[name]) for role, name in roles.items()}
    return json.dumps({"version": 2, "base": "Sagittarius", "dark": dark}, indent=2)


def umbriel(p):
    """Umbriel's [colors], all from the ten colors."""
    a = lambda name, alpha: p[name][:3] + (alpha,)
    sections = {
        "colors": {
            "background": p["surface"], "text_primary": p["text"], "text_muted": p["text_dim"],
            "accent_primary": p["gold"], "accent_secondary": p["teal"], "warning": p["gold_dim"],
            "error": p["alert"], "insert_hint": a("gold", 0.5), "backdrop": p["sky"],
            "shadow": (0.0, 0.0, 0.0, 0.5),
        },
        "colors.border": {"focused": p["gold"], "unfocused": p["line"], "outer": p["surface"]},
        "colors.overview": {"background_tint": a("sky", 0.35), "workspace_background": a("surface", 0.4),
                            "badge": p["gold"]},
    }
    lines = ["# Generated from palette.toml by palette.py; edit the palette, not this."]
    for name, keys in sections.items():
        lines += ["", f"[{name}]"] + [f'{k} = "{hexcode(c, alpha=True)}"' for k, c in keys.items()]
    return "\n".join(lines) + "\n"


def check(p):
    for k, v in p.items():
        _, ok = _to_srgb(*v[:3])
        print(f"{k:9s} {hexcode(v)}{'' if ok else '  ! outside sRGB, clipped'}")


if __name__ == "__main__":
    what, path = sys.argv[1], sys.argv[2]
    palette = load(path)
    if what == "check":
        check(palette)
    else:
        print({"noctalia": noctalia, "umbriel": umbriel}[what](palette), end="")
