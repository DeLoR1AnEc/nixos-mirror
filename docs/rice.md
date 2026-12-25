# Rice: "Sagittarius" star chart

## Concept
- Theme: cosmos, since hosts are named after stars (sagittarius = direction of the galactic center).
- Style: **Star Chart**, a middle ground between minimal and decorated. Thin lines, coordinate grid,
  diagram-style labels, one accent. Inherits the blueprint / technical-drawing feel.
- The theme lives in the frame (Umbriel, Noctalia and its login screen). Apps only get dark mode, nothing more.
- Same accent on every host, chosen from five (`accent <name>` switches live; see below).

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
| `gold` | oklch(0.790 0.145 70) | #f5a843 | 9.9 | warnings, terminal yellow |
| `alert` | oklch(0.700 0.150 32) | #ed7761 | 6.9 | errors (Antares red) |
| `teal` | oklch(0.740 0.075 195) | #6fbab9 | 8.8 | rare secondary state (nebula teal) |
| `green` | oklch(0.740 0.100 145) | #82bc83 | 8.8 | terminal green, success |
| `blue` | oklch(0.740 0.100 255) | #7faee9 | 8.5 | terminal blue |
| `magenta` | oklch(0.740 0.100 320) | #c796d2 | 8.1 | terminal magenta |

The terminal's 16 colors are derived from these (red = alert, yellow = gold, cyan = teal; bright ones a
lightness step up; the cursor is the accent). Every text color and terminal slot is at least 4.5:1
against the background.

### Accents (≤5%)
`accent`: focus, active, the clock, ISS and Tiangong. `accent_dim`: inactive accent, planets,
Sagittarius. `accent` lists them, `accent <name>` switches (Noctalia, Umbriel and the sky at once; the
login screen at the next rebuild).

| Accent | `accent` | Hex | vs sky | `accent_dim` | Hex | vs sky |
|---|---|---|---|---|---|---|
| `gold`: amber, the original | 0.790 0.145 70 | #f5a843 | 9.9 | 0.620 0.115 70 | #b2782c | 5.2 |
| `rose`: H-alpha nebula glow | 0.720 0.140 355 | #e87da9 | 7.4 | 0.610 0.110 355 | #b66686 | 4.9 |
| `phosphor`: radar/plotter phosphor | 0.860 0.160 128 | #b2e46b | 13.3 | 0.650 0.120 128 | #7a9d48 | 6.3 |
| `ice`: Vega, hot blue-white | 0.820 0.090 225 | #81d1f0 | 11.5 | 0.630 0.070 225 | #5892a9 | 5.7 |
| `brass`: an old instrument's dial | 0.860 0.090 95 | #e3d18c | 12.8 | 0.650 0.075 95 | #9d8f59 | 6.1 |

## Proportions (70 / 25 / 5)
- 70% sky: wallpaper, bar, panels.
- 25% starlight: text, lines, borders.
- 5% accent: only the focused border, active workspace, clock, selection, slider fill.
- Rare: red for alerts, teal for secondary states (charging, recording).

## Fonts
- Code/terminal: Maple Mono NF.
- Shell (bar, panels, login screen) and tab bars: Iosevka Nerd Font.
- Sky labels: Iosevka NF, small tracked caps.

## Live sky background
- The real sky straight overhead at **Lublin** (~51.25 N, 22.57 E), always as at night (no daylight,
  the Sun is never drawn), as if the ground were invisible: the sky carries on below the horizon.
  Stereographic projection, stretched into an ellipse to fit more sky (`SKY_STRETCH`, `SKY_ZOOM`, `SKY_UP`).
- Data, bundled via Nix: stars (HYG, Hipparcos-based) to magnitude 6.5 plus 53k fainter ones (6.5–8.5) for
  the Milky Way's dust and shape, constellation lines and names (Stellarium), Sun/Moon/planets (JPL DE421),
  the Moon's surface (NASA LRO albedo map, softened).
- Satellites: ISS and Tiangong always (accent when visible, dim in Earth's shadow; off screen, a chevron
  at the edge points their way), plus CelesTrak's ~150
  brightest only when they'd really be visible. Elements from CelesTrak every ~6 h, positions computed
  locally with SGP4.
- Drawing: constellation lines thin and stopping short of stars; a faint RA/Dec grid; labels in one color
  as callouts (leader + underline) pointing away from the screen's centre; the Moon at its real phase,
  lighting the sky and washing out faint stars and the Milky Way while it's up; gentle twinkle.
- How it runs: `sky.py` is a user service streaming frames to the `delorianec/sky` Noctalia plugin
  (a background layer with a pixel stream), ~2 fps, 6 fps while a satellite is in view.

## Frame
- Everything square: windows, bar, panels, controls, the login screen. A thin line border, no shadows.
- Almost static: only window moves, resizes and workspace switches animate (80 ms); Noctalia at 4×
  speed (the bar hides in 50 ms, ahead of the windows), the lock screen just fades.
- Bar: three boxes, each as wide as its content, 2 px from the top: the clock in the middle, the other
  two at the sides, one clock-box width in from the edges: workspaces α–ε (text between thin lines, the active one in the accent), the clock
  with seconds (date on hover), and the status box: tray, notifications, keyboard layout, network, Bluetooth, volume, each button reaching the
  lines between them. Tray icons are symbolic (monochrome). Anything with a keybind isn't on it.
  `Mod+B` hides it, instantly.
- Apps keep their own icons. Cursor: Posy's Mono set, 32 px.
- Lock screen: the live sky (its own stream) with the clock where it is on the desktop, and the login
  box. Login screen: the sky's last frame (saved every 5 minutes and when the session ends).
- Translucency per app: `Mod+A` cycles 100 → 90 → 75 → 50% (remembered); everything starts at 100%.
- New windows open full width. Keyboard: Polish and Russian (`Mod+Right Alt` switches); Compose on
  Right Win or Menu.

## Terminal
- foot (`aspects/terminal/foot.ini`, live): Maple Mono NF 13, palette colors (cursor in the accent),
  beam cursor, 20k lines of scrollback, no padding (full-screen apps reach the edges).
- nushell (`aspects/shell/config.nu`, live): vi keys, SQLite history shared between shells, fuzzy
  completions, thin-line tables.
- Starship prompt (`aspects/shell/starship.toml`, live): directory, git, nix shell, duration, exit code,
  the time on the right, `✦` on the input line. Only the 16 terminal colors.

## Browser
- LibreWolf (`aspects/browser`): `userChrome.css` (its UI) and `userContent.css` (its own pages), live
  (restart LibreWolf), with the palette as `--sag-*` variables. Square, flat, compact, Iosevka for the
  UI, thin lines; the accent only on the selected tab, the focused address bar and loading.
- Keeps cookies and site data on close (LibreWolf clears them by default), so logins last; the cache
  is still cleared. Websites keep their own look, dark where they support it.

## Desktop
- Middle: the time, large, in Saira Light (tabular digits keep the colon centred), with the
  weather under it. Upper right: now playing, an audio visualizer under it.
- Bottom left: CPU, memory and GPU temperature as graphs. Bottom right: the sky's readout (drawn by
  `sky.py`, `SKY_READOUT`), keys and values meeting at one gap: place, sidereal time, sunrise and
  sunset, the Moon's phase, planets up, the next ISS and Tiangong passes.
- No boxes; one text style (14 px, Noctalia's body size); margins 110 px from the sides and 100 px
  from the bottom. The clock sits a little below centre.
- Launcher: Steam's game shortcuts and Wine's start menu moved to `~/.local/share/applications-hidden`;
  KiCad's and LibreOffice's sub-tools hidden. No Blueman or pavucontrol: Noctalia does both.

## Music
- MPD plays `~/music` in the background, no window; Noctalia's player widget, the visualizer and the
  media keys control it (mpd-mpris). `Mod+X` play/pause (the first time: the whole library,
  shuffled, on repeat), `Mod+Alt+X` play/pause too, `Mod+Shift+X` next, `Mod+Ctrl+X` previous. The visualizer under the player shows only while MPD plays
  (it would otherwise follow all sound, a Discord call too). kew stays for browsing.

## ASCII scenes (`aspects/ascii`)
- `galaxy`: a two-armed spiral galaxy turning, seen from above and in front (gold bulge, blue rim). A
  frame of it is Noctalia's wallpaper, which (with the sky on the desktop) shows only behind the
  control center's user card. Set by store path in `~/.config/noctalia/wallpaper.toml`: Noctalia
  caches thumbnails by path and mtime, and every store file has the same mtime.
- `blackhole`: an accretion disk ray-traced around a Schwarzschild hole: the far side arcs over the
  shadow, a thin lensed ring under it, the approaching side brighter. Every new terminal (foot) starts
  with `fastfetch`: a short list of system facts beside a still frame of it (fastfetch can't animate a
  logo; `fetch`, an animated try, is there but off).
- Both animate in the terminal (`q` quits), in the palette's colors, not the accent.

## Rejected / parked ideas (for later)
Blueprint + Soviet art deco (navy, cream, brass, ГОСТ title-block bar), underwater sci-fi HUD,
mood-based wallpaper folders, per-host accents, pixel-art style, horizon panorama, weather effects.
