#!/usr/bin/env python3
"""The rice's palette (palette.toml, OKLCH) as sRGB for everything that needs it.

  palette.py noctalia palette.toml [accent]   Noctalia palette JSON (format 2) on stdout
  palette.py umbriel  palette.toml [accent]   Umbriel [colors] TOML on stdout
  palette.py greeter  palette.toml [accent]   the Noctalia greeter's [appearance.palette] on stdout
  palette.py foot     palette.toml [accent]   foot's [colors-dark] on stdout
  palette.py css      palette.toml [accent]   CSS custom properties (--sag-<name>) on stdout
  palette.py accents  palette.toml            the accents' names, the selected one first
  palette.py check    palette.toml            every color and accent: sRGB gamut and contrast

[accent] defaults to the one palette.toml selects (`accent = "..."`).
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


def _read(path):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    accents = data.pop("accents")
    selected = data.pop("accent")
    return data, accents, selected


def accents(path):
    """The accents' names, the selected one first."""
    _, all_accents, selected = _read(path)
    return [selected] + [name for name in all_accents if name != selected]


def load(path, accent=None):
    """{name: (L, C, h, alpha)}: the base colors plus `accent` and `accent_dim` of one accent."""
    base, all_accents, selected = _read(path)
    colors = {k: parse(v) for k, v in base.items()}
    colors.update({k: parse(v) for k, v in all_accents[accent or selected].items()})
    return colors


def hexcode(color, alpha=False):
    r, g, b, a = oklch(*color)
    out = "#" + "".join(f"{round(v * 255):02x}" for v in (r, g, b))
    return out + (f"{round(a * 255):02x}" if alpha else "")


def brighter(color, step=0.08):
    """One lightness step up; chroma eased off only as far as needed to stay in sRGB."""
    L, C, h, a = color
    L = min(L + step, 0.97)
    while C > 0 and not _to_srgb(L, C, h)[1]:
        C -= 0.002
    return (L, max(C, 0.0), h, a)


def terminal(p):
    """The 16 ANSI colors and the terminal basics, all from the palette."""
    normal = {"black": p["line"], "red": p["alert"], "green": p["green"], "yellow": p["gold"],
              "blue": p["blue"], "magenta": p["magenta"], "cyan": p["teal"], "white": p["text_dim"]}
    bright = {k: brighter(v) for k, v in normal.items()}
    bright["black"] = brighter(p["line"], 0.28)  # comments, muted text: 4.5:1+, still below text_dim
    bright["white"] = p["text"]
    basics = {"background": p["sky"], "foreground": p["text"], "cursor": p["accent"], "cursor_text": p["sky"],
              "selection_bg": p["line"], "selection_fg": p["text"]}
    return basics, normal, bright


def noctalia(p):
    """Noctalia's palette roles and terminal colors, all from the palette."""
    roles = {
        "surface": "surface", "surface_container": "raised", "hover": "raised", "outline_variant": "line",
        "on_surface": "text", "on_surface_variant": "text_dim", "on_hover": "text",
        "primary": "accent", "on_primary": "sky", "secondary": "teal", "on_secondary": "sky",
        "tertiary": "accent_dim", "on_tertiary": "sky", "error": "alert", "on_error": "sky",
    }
    dark = {role: hexcode(p[name]) for role, name in roles.items()}
    basics, normal, bright = terminal(p)
    dark["terminal"] = {k: hexcode(v) for k, v in basics.items()}
    dark["terminal"]["normal"] = {k: hexcode(v) for k, v in normal.items()}
    dark["terminal"]["bright"] = {k: hexcode(v) for k, v in bright.items()}
    return json.dumps({"version": 2, "base": "Sagittarius", "dark": dark}, indent=2)


def umbriel(p):
    """All of Umbriel's [colors], from the palette. Opacities follow Umbriel's own defaults."""
    a = lambda name, alpha: p[name][:3] + (alpha,)
    sections = {
        "colors": {
            "background": p["surface"], "text_primary": p["text"], "text_muted": p["text_dim"],
            "accent_primary": p["accent"], "accent_secondary": p["teal"], "warning": p["gold"],
            "error": p["alert"], "insert_hint": a("accent", 0.5), "backdrop": p["sky"],
            "shadow": a("sky", 0.5),
        },
        "colors.border": {"focused": p["accent"], "unfocused": p["line"], "outer": p["surface"]},
        "colors.overview": {"background_tint": a("sky", 0.19), "workspace_background": a("sky", 0.27),
                            "badge": p["accent"]},
        "colors.tab_bar": {
            "background": p["surface"], "tab_gap": p["sky"], "text": p["text_dim"],
            "active": p["accent"], "active_text": p["sky"],
            "active_unfocused": p["line"], "active_unfocused_text": p["text"],
            "urgent": p["alert"], "urgent_text": p["sky"],
        },
        "colors.title_bar": {
            "background": p["raised"], "background_unfocused": p["surface"],
            "text": p["text"], "text_unfocused": p["text_dim"],
            "close": p["alert"], "close_glyph": p["sky"], "close_glyph_hover": p["sky"],
            "maximize": p["accent"], "maximize_glyph": p["sky"], "maximize_glyph_hover": p["sky"],
            "minimize": p["accent_dim"], "minimize_glyph": p["sky"], "minimize_glyph_hover": p["sky"],
        },
    }
    lines = ["# Generated from palette.toml by palette.py; edit the palette, not this."]
    for name, keys in sections.items():
        lines += ["", f"[{name}]"] + [f'{k} = "{hexcode(c, alpha=True)}"' for k, c in keys.items()]
    return "\n".join(lines) + "\n"


def greeter(p):
    """The greeter's [appearance.palette]: all 16 keys (any missing makes it ignore the palette)."""
    roles = {
        "primary": "accent", "on_primary": "sky", "secondary": "teal", "on_secondary": "sky",
        "tertiary": "accent_dim", "on_tertiary": "sky", "error": "alert", "on_error": "sky",
        "surface": "surface", "on_surface": "text", "surface_variant": "raised", "on_surface_variant": "text_dim",
        "outline": "line", "shadow": "sky", "hover": "raised", "on_hover": "text",
    }
    lines = ["", "# Generated from palette.toml by palette.py; edit the palette, not this.", "[appearance.palette]"]
    return "\n".join(lines + [f'{role} = "{hexcode(p[name])}"' for role, name in roles.items()]) + "\n"


def foot(p):
    """foot's [colors-dark]: the terminal colors, the cursor in the accent."""
    basics, normal, bright = terminal(p)
    h = lambda c: hexcode(c)[1:]
    names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    lines = ["# Generated from palette.toml by palette.py; edit the palette, not this.", "[colors-dark]",
             f"background={h(basics['background'])}", f"foreground={h(basics['foreground'])}",
             f"cursor={h(basics['cursor_text'])} {h(basics['cursor'])}",
             f"selection-background={h(basics['selection_bg'])}", f"selection-foreground={h(basics['selection_fg'])}"]
    lines += [f"regular{i}={h(normal[n])}" for i, n in enumerate(names)]
    lines += [f"bright{i}={h(bright[n])}" for i, n in enumerate(names)]
    return "\n".join(lines) + "\n"


def css(p):
    """Every color as a CSS custom property, --sag-<name> (LibreWolf's userChrome/userContent)."""
    lines = ["/* Generated from palette.toml by palette.py; edit the palette, not this. */", ":root {"]
    lines += [f"  --sag-{k.replace('_', '-')}: {hexcode(v)};" for k, v in p.items()]
    return "\n".join(lines + ["}"]) + "\n"


def luminance(color):
    lin = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b, _ = oklch(*color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check(p):
    """Every color: hex, in sRGB, and WCAG contrast; fails where text would be hard to read."""
    problems = []

    def row(name, color, against, need):
        _, ok = _to_srgb(*color[:3])
        ratio = contrast(color, against) if against else None
        bad = (not ok) or (need and ratio < need)
        if bad:
            problems.append(name)
        shown = f"{ratio:5.1f}:1" if ratio else "       "
        print(f"  {name:22s} {hexcode(color)}  {shown}  {'ok' if not bad else '!! ' + ('outside sRGB' if not ok else f'below {need}:1')}")

    print("palette (contrast vs sky; text needs 4.5:1)")
    text_like = {"text", "text_dim", "gold", "accent", "accent_dim", "alert", "teal", "green", "blue", "magenta"}
    for k, v in p.items():
        row(k, v, p["sky"], 4.5 if k in text_like else None)
    print("UI text on its surfaces")
    for fg in ("text", "text_dim"):
        for bg in ("surface", "raised"):
            row(f"{fg} on {bg}", p[fg], p[bg], 4.5)
    row("sky on accent (buttons)", p["sky"], p["accent"], 4.5)
    basics, normal, bright = terminal(p)
    print("terminal (vs its background)")
    for group, colors in (("normal", normal), ("bright", bright)):
        for k, v in colors.items():
            row(f"{group}.{k}", v, basics["background"], None if k == "black" and group == "normal" else 4.5)
    row("text on selection", basics["selection_fg"], basics["selection_bg"], 4.5)
    hexes = [hexcode(v) for v in list(normal.values()) + list(bright.values())]
    if len(set(hexes)) != len(hexes):
        problems.append("duplicate terminal colors")
    print("all good" if not problems else f"problems: {', '.join(problems)}")
    return not problems


if __name__ == "__main__":
    what, path = sys.argv[1], sys.argv[2]
    accent = sys.argv[3] if len(sys.argv) > 3 else None
    if what == "check":
        ok = True
        for name in accents(path):
            print(f"── accent: {name}")
            ok = check(load(path, name)) and ok
        sys.exit(0 if ok else 1)
    elif what == "accents":
        print("\n".join(accents(path)))
    else:
        print({"noctalia": noctalia, "umbriel": umbriel, "greeter": greeter, "foot": foot, "css": css}[what](load(path, accent)), end="")
