```markdown
# Rice: "Sagittarius" star chart

## Concept
- Theme: cosmos, since hosts are named after stars (sagittarius = direction of the galactic center).
- Style: **Star Chart**, a middle ground between minimal and decorated. Thin 1px lines, coordinate labels,
  light blur, no glow, one accent. Inherits the blueprint / technical-drawing feel (title-block bar idea).
- The theme lives in the frame (Umbriel + Noctalia). Apps only get dark mode, nothing more.
- Same accent on every host (gold).

## Palette (OKLCH, hue 265 for the sky)
| Role | OKLCH | Hex | Contrast vs sky |
|---|---|---|---|
| Sky (bg, ~70%) | oklch(0.155 0.022 265) | #080c16 | n/a |
| Surface | oklch(0.195 0.026 265) | #0f1521 | 1.07 |
| Raised | oklch(0.240 0.030 265) | #181f2e | 1.19 |
| Line | oklch(0.320 0.032 265) | #2b3343 | 1.54 |
| Text dim | oklch(0.700 0.025 265) | #979faf | 7.3 |
| Text | oklch(0.915 0.012 265) | #dfe3eb | 15.2 |
| Gold accent (≤5%) | oklch(0.810 0.115 80) | #e8b966 | 10.7 |
| Gold dim | oklch(0.620 0.090 75) | #a67e44 | 5.3 |
| Alert (Antares red) | oklch(0.700 0.150 32) | #ed7761 | 6.9 |
| Second (nebula teal, rare) | oklch(0.740 0.075 195) | #6fbab9 | 8.8 |

## Proportions (70 / 25 / 5)
- 70% sky: wallpaper, bar, panels.
- 25% starlight: text, lines, borders.
- 5% gold: only the focused border, active workspace, clock, selection, slider fill.
- Rare: red for alerts, teal for secondary states (charging, recording).

## Fonts
- Code/terminal: Maple Mono NF.
- UI: a clean sans. Optional condensed font (Oswald) for bar labels.

## Live sky wallpaper
- The real sky over **Lublin** (~51.25 N, 22.57 E), drawn as a full-sky star chart (stereographic disk) with
  info panels at the sides. An ASCII style (Maple Mono glyphs · ∙ • ✦ ✶) can be toggled on.
- Data:
  - Offline, bundled via Nix: stars (Hipparcos), constellation lines (Stellarium), Moon, planets and Sun (JPL de421).
  - Satellites: ISS (25544), Tiangong (48274), Hubble (20580). Orbital elements from CelesTrak every ~6h,
    positions computed locally with SGP4 (skyfield).
  - Weather: Open-Meteo every ~15 min, city-level coordinates only. Cloud cover dims stars, rain/snow adds
    streaks, corner label like `+2°C · CLOUD 80% · WIND 4 m/s`.
- Rendering: one systemd user service (graphical session), Python + skyfield + pycairo.
  - Base layer re-rendered every 2 min.
  - Satellite overlay every 5 s, only while a tracked satellite is above the horizon (ISS ≈ 1°/s overhead).
  - Writes alternating ~/.cache/sky/sky-{a,b}.png, then runs `noctalia msg wallpaper-set`.
  - Noctalia: use a custom palette (`theme.source = "custom"`, palettes/<name>.json), not a wallpaper-generated
    one, and a short or `fade` wallpaper transition so frequent updates aren't distracting.
- Drawing details: Moon at its real phase with a glow, sky brightness following the Sun (day → twilight →
  night), satellites as gold dots with short trails and labels (`ISS ↗`) only while above the horizon.

## Rejected / parked ideas (for later)
Blueprint + Soviet art deco (navy, cream, brass, ГОСТ title-block bar), underwater sci-fi HUD,
mood-based wallpaper folders, per-host accents.
```
