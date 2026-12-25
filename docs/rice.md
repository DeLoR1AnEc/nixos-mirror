# Rice: "Sagittarius" star chart

## Concept
- Theme: cosmos, since hosts are named after stars (sagittarius = direction of the galactic center).
- Style: **Star Chart**, a middle ground between minimal and decorated. Thin lines, coordinate grid,
  diagram-style labels, one accent. Inherits the blueprint / technical-drawing feel.
- The theme lives in the frame (Umbriel, Noctalia and its login screen). Apps only get dark mode, nothing more.
- Same accent on every host (gold).

## Palette
The source of truth is `modules/aspects/palette/palette.toml`; this table is a snapshot.
Check it any time: `python3 modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml`.

| Color | OKLCH | Hex | Contrast vs sky | Used for |
|---|---|---|---|---|
| `sky` (~70%) | oklch(0.155 0.022 265) | #080c16 | n/a | background, the night sky |
| `surface` | oklch(0.195 0.026 265) | #0f1521 | 1.1 | panels, bar |
| `raised` | oklch(0.240 0.030 265) | #181f2e | 1.2 | cards, hover |
| `line` | oklch(0.320 0.032 265) | #2b3343 | 1.5 | borders, separators, constellation lines, grid |
| `text_dim` | oklch(0.700 0.025 265) | #979faf | 7.3 | secondary text, sky labels, Milky Way |
| `text` | oklch(0.915 0.012 265) | #dfe3eb | 15.2 | text, the Moon, bright satellites |
| `gold` (≤5%) | oklch(0.790 0.145 70) | #f5a843 | 9.9 | the accent: focus, active, warnings, ISS (OpenCode's amber) |
| `gold_dim` | oklch(0.620 0.115 70) | #b2782c | 5.2 | inactive accent, planets, Sagittarius |
| `alert` | oklch(0.700 0.150 32) | #ed7761 | 6.9 | errors (Antares red) |
| `teal` | oklch(0.740 0.075 195) | #6fbab9 | 8.8 | rare secondary state (nebula teal) |
| `green` | oklch(0.740 0.100 145) | #82bc83 | 8.8 | terminal green, success |
| `blue` | oklch(0.740 0.100 255) | #7faee9 | 8.5 | terminal blue |
| `magenta` | oklch(0.740 0.100 320) | #c796d2 | 8.1 | terminal magenta |

The terminal's 16 colors are derived from these (red = alert, yellow = gold, cyan = teal; bright ones a
lightness step up). Every text color and terminal slot is at least 4.5:1 against the background.

## Proportions (70 / 25 / 5)
- 70% sky: wallpaper, bar, panels.
- 25% starlight: text, lines, borders.
- 5% gold: only the focused border, active workspace, clock, selection, slider fill.
- Rare: red for alerts, teal for secondary states (charging, recording).

## Fonts
- Code/terminal: Maple Mono NF.
- Sky labels: Iosevka NF, small tracked caps.

## Live sky background
- The real sky straight overhead at **Lublin** (~51.25 N, 22.57 E), always as at night (no daylight,
  the Sun is never drawn), as if the ground were invisible: the sky carries on below the horizon.
  Stereographic projection, stretched into an ellipse to fit more sky (`SKY_STRETCH`, `SKY_ZOOM`, `SKY_UP`).
- Data, bundled via Nix: stars (HYG, Hipparcos-based) to magnitude 6.5 plus 53k fainter ones (6.5–8.5) for
  the Milky Way's dust and shape, constellation lines and names (Stellarium), Sun/Moon/planets (JPL DE421),
  the Moon's surface (NASA LRO albedo map, softened).
- Satellites: ISS and Tiangong always (gold when visible, dim in Earth's shadow), plus CelesTrak's ~150
  brightest only when they'd really be visible. Elements from CelesTrak every ~6 h, positions computed
  locally with SGP4.
- Drawing: constellation lines thin and stopping short of stars; a faint RA/Dec grid; labels in one color
  as callouts (leader + underline) pointing away from the screen's centre; the Moon at its real phase,
  lighting the sky and washing out faint stars and the Milky Way while it's up; gentle twinkle.
- How it runs: `sky.py` is a user service streaming frames to the `delorianec/sky` Noctalia plugin
  (a background layer with a pixel stream), ~2 fps, 6 fps while a satellite is in view.

## Rejected / parked ideas (for later)
Blueprint + Soviet art deco (navy, cream, brass, ГОСТ title-block bar), underwater sci-fi HUD,
mood-based wallpaper folders, per-host accents, pixel-art style, horizon panorama, weather effects,
desktop readout widgets.
