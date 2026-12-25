# AGENTS.md

NixOS configuration for a small fleet, built with [den](https://github.com/vic/den)
(dendritic aspects) on top of a flake. Every `.nix` file under `modules/` is loaded
automatically by `import-tree`.

## Hard rules

- **Never activate a configuration.** No `nixos-rebuild switch|boot|test`, `nh os switch`,
  `just switch`, `switch-to-configuration`, or anything that changes the running system or
  bootloader. The owner switches by hand.
- **Verify read-only:** `nix eval` and `nix build --no-link` only (see Verifying).
- **The repo lives at `/config`** (bind mount of `/persistent/config`). Work there; other
  checkouts (e.g. `~/nixos`) are stale. Old pre-den config: branch `main`.
- **Never commit or print decrypted secrets.** `modules/aspects/secrets/secrets.yaml` is
  sops-encrypted; edit it only with `sops`. Don't create it with dummy content and leave it.
- New files must be `git add`ed before evaluating: flakes ignore untracked files.

## Commands for the owner: write nushell

The owner's interactive shell is **nushell** (bash only as login shell, then `exec nu`), and the
Justfile runs recipes with `nu`. Any command you give the owner to run, in chat or in docs, must
be valid nushell. Your own tool calls can use whatever shell the harness gives you.

| bash | nushell |
|---|---|
| `a && b` | `a; b` (`&&` is a parse error) |
| `a \|\| b` | `try { a } catch { b }` |
| `export X=1` | `$env.X = "1"` |
| `X=1 cmd` | `X=1 cmd` works, or `with-env { X: "1" } { cmd }` |
| `$(cmd)` | `(cmd)` |
| `cmd > f`, `2>/dev/null`, `&>` | `cmd \| save -f f` or `o> f`, `e> /dev/null`, `o+e> f` |
| line continuation `\` | wrap the command in `( … )` across lines |
| `mkdir -p dir` | `mkdir dir` (creates parents; `-p` is an error) |
| heredoc `<<EOF` | `"text" \| save -f file` |
| `if [ -e f ]` | `if ('f' \| path exists) { … }` |

Prefix `^` to force an external when a builtin has the same name (`^ls`). Keep shell code that
lives in files (bash in Nix strings, `install.nu`, Justfile) in that file's own language.

## Layout

```
flake.nix                  inputs; outputs come from den (`config.flake`)
modules/
  den.nix                  den setup, host/user schema options, global batteries
  defaults.nix             den.default: aspects on every host
  users.nix                all users, in one attrset → den.users + den.aspects.<user>
  nix.nix                  nix/Lix settings (den.default.nixos)
  hosts/<host>/host.nix    den.hosts entry + den.aspects.<host>
  hosts/<host>/_disko.nix  disk layout (underscore = not auto-imported)
  hosts/<host>/facter.json hardware report
  hosts/installer/         install ISO (also a den host) + install.nu
  aspects/<name>.nix       an aspect
  aspects/<name>/<name>.nix  an aspect with data files next to it (configs, TOML, Lua, Python)
  aspects/palette/         palette.toml (every color) + palette.py (conversion, exporters, checks)
  aspects/icons.nix        cursor (Posy Mono) + symbolic icons the bar's tray needs (Bitwarden, Vesktop)
  aspects/umbriel/         config.toml (all defaults), keybinds.toml, rules.toml
  aspects/noctalia/        config.toml (all defaults), theme.toml, plugins.toml, greeter
  aspects/sky/             sky.py (live sky renderer) + plugins/sky (its Noctalia plugin)
  aspects/terminal/        foot.ini (live)
  aspects/browser/         LibreWolf: policies, userChrome.css + userContent.css (live, linked into
                           every profile by the `librewolf-chrome` user service; colors: palette.css)
  aspects/shell/           config.nu, starship.toml (live), CLI toolbox
  aspects/music.nix        MPD (user service, ~/music) + mpd-mpris; `music` for the Mod+X keybinds
  aspects/ascii/           ascii.py: `galaxy`, `blackhole` (terminal animations); galaxy.png (Noctalia
                           wallpaper → control center card) and fastfetch's logo, rendered at build time
.sops.yaml                 sops recipients (age public keys of hosts and users)
Justfile, utils.nu         workflows (nushell)
```

Conventions:
- One aspect per file, `den.aspects.<name>`. Sub-aspects via `_.<sub>`, referenced as
  `<name/sub>` (angle brackets need `__findFile` in the module args).
- An aspect with data files gets a directory and the file `<name>/<name>.nix`, not `default.nix`.
- Helper `.nix` files that aren't modules start with `_` so import-tree skips them. Non-`.nix` files
  (TOML, Python, Luau) are never loaded as modules, so they need no prefix.
- Host roles: `<presets/desktop>` bundles what a graphical machine needs; heavy or
  machine-specific aspects (art, engineering, gaming, `<virtualisation/wolf>`) go on the host.
- Keep comments short and useful; no commented-out code.

## How den routes config (den ≥ 0.21, post-2027 behaviour)

`den.migrations.user-host-content.acknowledged = true` is set, so:

| Written on | `nixos` | `hjem` / `user` |
|---|---|---|
| host aspect and its includes | lands on the host | dropped… except users get it via `den.batteries.host-aspects` (enabled for all users) |
| user aspect and its includes | **dropped** | lands in that user |
| `den.default` | host, once | every user |

- Per-user home config uses the **hjem** class (`hjem.files`, `hjem.xdg.config.files`).
- Account settings use the **`user`** class (→ `users.users.<name>`), never `nixos.users.users` on a user.
- Need per-user host config? A `{ user, ... }:` function inside a host-included aspect's
  `includes` (see `aspects/sync.nix`). Need host data in user config? `{ host, ... }:` (see
  `aspects/umbriel/umbriel.nix` reading `host.outputs`).
- Host facts are schema options in `den.nix` (`den.schema.host.options`), set in `den.hosts`:
  `outputs` (Umbriel monitors, also the sky's render size), `location` (city-level, for the sky),
  `isLaptop` (declared, unused).

## Verifying

```sh
H=.#nixosConfigurations.<host>.config
nix eval $H.system.build.toplevel.drvPath        # whole system evaluates; watch for `trace: evaluation warning`
nix eval $H.warnings
nix eval $H.assertions --apply 'as: map (a: a.message) (builtins.filter (a: !a.assertion) as)'
nix eval $H.<some.option>                       # spot-check what you changed
nix build --no-link --print-out-paths .#nixosConfigurations.<host>.config.system.build.toplevel
```

Hosts: `sagittarius` (desktop), `installer` (ISO: `…installer.config.system.build.image`).
Fix deprecation traces (renamed packages/options) when they show up.

## Desktop: live files, palette, sky

### Live vs. built
`live ./file` (from `den.nix`) is the file's path in `/config` as a string, so hjem symlinks
`~/.config/...` straight to the repo file instead of a store copy. Programs that hot-reload then
pick up edits on save, no switch. Use it for hand-edited configs of hot-reloading programs.

| Takes effect on save | Needs a rebuild + switch |
|---|---|
| `umbriel/{config,keybinds,rules}.toml` | anything in `.nix` |
| `noctalia/{config,theme,plugins}.toml` | palette → Noctalia/Umbriel/greeter (generated files), `noctalia/greeter.toml` |
| `sky/plugins/sky/*.luau` | new env vars or data for the sky (`sky.nix`) |
| `sky/sky.py`, `palette/palette.toml` for the sky: after `systemctl --user restart sky` | |
| `terminal/foot.ini`, `shell/config.nu`, `shell/starship.toml`: new windows/shells | foot colors (from the palette) |
| `accent <name>` (Noctalia, Umbriel, sky) | the greeter's accent |

A switch replaces generated files' symlinks, which Umbriel and Noctalia don't notice (they watch
for edits). The `palette-reload` user service (in `<palette>`) has those files as restart
triggers and runs `umbriel msg config-reload` and `noctalia msg config-reload`.

### Umbriel (`aspects/umbriel`)
- `config.toml` is every option at its default, generated from `umbriel config schema --json`
  (skipped: options without a default, `<name>`/`[]` templates, `drm`, `include`, `environment`,
  `events`, `global_shortcuts`, keybinds, empty `""`/`[]` values). Customize by editing values in it.
- It includes `keybinds.toml` and `rules.toml` by their `/config` paths (live), and optionally
  `~/.config/umbriel/colors.toml` (palette; `accents/<name>.toml` after `accent <name>`) and
  `outputs.toml` (host `outputs`, plus `workspaces = "global"`), both generated.
- `window-opacity` (`Mod+A`, `umbriel/window-opacity.py`) cycles the focused app's opacity and writes
  window rules to `~/.local/state/umbriel/opacity.toml` (included last, optional). Per app: Umbriel
  1.1.0 rules can't match one window (no window-id match, no runtime opacity action).
- Workspaces are five named ones, α–ε (`[[workspace]]` in `config.toml`); keybinds use the names.
- Merge rule: includes first, **the including file wins**. So `config.toml` must not contain
  `[colors…]`, or it overrides the palette. Defining `[keybinds]` replaces Umbriel's built-in set.
- Validate before saving: `umbriel config validate -c <file>`. A config error at startup makes
  Umbriel fall back to built-in defaults (losing keybinds); a reload keeps the previous config.

### Noctalia (`aspects/noctalia`)
- `config.toml` is every setting at its default, from `noctalia config export full` run with
  empty `NOCTALIA_CONFIG_HOME`/`NOCTALIA_STATE_HOME` (Noctalia's `example.toml` is not the real
  defaults). Skipped: hooks, plugins, plugin_settings, empty values. One deliberate non-default:
  `shell.polkit_agent = true` (Noctalia is the session's polkit agent).
- It includes `theme.toml` (`source = "custom"`, `custom_palette = "Sagittarius"` or
  `"Sagittarius-<accent>"`) and
  `plugins.toml` (the sky plugin as a `path` source) from `/config`.
- `~/.local/state/noctalia/settings.toml` (GUI changes) loads last and **wins over every file**.
  `Mod+B` toggles `bar.default.enabled` there (instant, unlike `bar-toggle`'s slide).
  If a config change seems ignored, look there; picking a palette or moving a widget in the GUI
  writes an override. Back it up before editing it.
- Validate: `noctalia config validate <file>`. Merged view: `noctalia config export full`.
- Greeter (`greeter.toml`, `<noctalia/greeter>`): every option with a default, taken from the
  greeter's source (it has no export command; its `examples/greeter.toml` is a demo, not defaults).
  Exceptions: `[session].default = "umbriel"` and `scheme = "Synced"`. `greeter.nix` appends the
  palette as `[appearance.palette]`; it needs all 16 keys (`surface_variant`, `outline`, `shadow` are
  the old role names) or the greeter silently uses its built-in palette. Deployed to
  `/var/lib/noctalia-greeter/greeter.toml` on activation, so changes need a switch; it wins over the
  greeter's `sync.toml`.

### Palette (`aspects/palette`)
- `palette.toml` holds the rice's colors in OKLCH: 9 UI (`sky surface raised line text_dim text
  gold alert teal`; `gold` = warnings + terminal yellow) + 3 terminal hues (`green blue magenta`),
  plus `[accents.<name>]` pairs (`accent`, `accent_dim`), one selected by `accent = "<name>"`.
  Don't add colors or per-consumer shades; map roles onto these in `palette.py` (`noctalia()`,
  `umbriel()`, `terminal()`). `load(path, accent)` returns the base colors plus one accent pair.
- `accent` (a command, from `<palette>`) lists accents; `accent <name>` switches live: it edits
  `palette.toml`'s selection, `noctalia/theme.toml`'s `custom_palette` (`Sagittarius-<name>`) and
  `umbriel/config.toml`'s colors include (`~/.config/umbriel/accents/<name>.toml`), then restarts the
  sky. Every accent's files are prebuilt; the greeter and `Sagittarius.json`/`colors.toml` follow the
  selection on the next rebuild.
- `python3 -B modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml` must
  print `all good` (sRGB gamut, WCAG 4.5:1 for text roles and all terminal slots, no duplicates).
- Consumers: Noctalia palette JSON (with derived terminal colors), all 38 Umbriel color options,
  the greeter's `[appearance.palette]`, the sky (reads `palette.toml` live).
- No icon theme: apps keep their own icons. The bar's tray uses symbolic icons (monochrome, text
  color); apps without a `<app>-symbolic` icon get one drawn in `<icons>`.

### Sky (`aspects/sky`)
- `sky.py` runs as the `sky` user service: renders the real sky overhead at the host's `location`
  (stereographic from the zenith, always night, ground invisible) and streams frames to the
  `delorianec/sky` Noctalia plugin (`[[layer]]` on the background layer, `ui.pixelStream`) over
  `$XDG_RUNTIME_DIR/sky/stream.sock` (SOCK_SEQPACKET + memfd). The plugin hides Noctalia's wallpaper.
  A second stream, `lock.sock`, feeds the plugin's `lock` desktop widget, placed full-screen as the
  bottom lockscreen widget (`[lockscreen_widgets]` in noctalia/config.toml): the live sky when locked.
- Data is pinned in `sky.nix`: JPL DE421 ephemeris, HYG v4.1 stars (naked-eye set + mag 6.5–8.5
  for the Milky Way), Stellarium constellation lines/names, NASA LRO Moon map. Only network use:
  CelesTrak element sets (ISS, Tiangong, the ~150 "visual" satellites), cached 6 h, 30 min backoff.
- It keeps its latest frame at `SKY_LAST` = `/var/lib/sky/last.png` (every 5 min and on SIGTERM,
  atomically, mode 0644): Noctalia's `lockscreen.wallpaper` and the greeter's `[appearance.wallpaper]`.
  `/var/lib/sky` is `root:users 0775` (tmpfiles in `sky.nix`), preserved, readable by the greeter.
- ISS and Tiangong off screen get a chevron at the screen edge pointing their way (`edge_arrow`).
- Moonlight dims the Milky Way but never hides it: `MOON_MILKY` is what a full Moon leaves (0.4).
- Satellites fade, never pop: in through dusk (`DUSK`, the Sun 4.5° → 8° down, computed every frame)
  and into Earth's shadow over `SHADOW_EDGE` km of track (`sat_altaz` returns sunlight 0–1).
- The readout (`draw_readout`, `SKY_READOUT`) sits bottom right, drawn in the base layer once a minute
  in Noctalia's desktop-widget text (`BOX_TEXT`, `MARGIN_*`, kept in step with `noctalia/config.toml`);
  its area goes into `placed` first so labels dodge it, and satellites are clipped out of it.
- Noctalia desktop widgets: no explicit `box_width/height` on text widgets (a box scales the content,
  so sizes stop matching); only the clock has one, to be big. Each widget sets `output` and `placement_width/height`:
  without them Noctalia fills them in and saves the whole layout to `settings.toml`, which then wins
  (check there if positions stop following config.toml). Saving config.toml doesn't move widgets
  already placed: run `noctalia msg config-reload`. `umbriel layers --json` shows where they are.
- Tunables are env vars at the top of `sky.py` (`SKY_UP`, `SKY_ZOOM`, `SKY_STRETCH`, `SKY_FPS`, …).
- Test without touching the screen: `sky --once <png> [--at ISO-TIME]`. Imports must not write
  `__pycache__` into the repo (`sys.dont_write_bytecode`, `python3 -B`).

### Pitfalls seen here
- Don't restart Noctalia (`systemctl --user restart noctalia`) while tray apps run: it's the tray's
  host, and Electron apps (Vesktop) crash when it goes away; Steam's tray icon is lost too. Prefer
  `noctalia msg config-reload`. A switch doesn't refresh Noctalia's icon lookup (it watches icon dirs,
  and a switch only repoints /run/current-system), so new icons from `<icons>` show after a re-login.
- `hjem-activate` "differ from the old manifest while clobber is disabled": something replaced a
  file hjem manages. Find what wrote it before deleting anything (once it was nix-maid's leftover
  `~/.config/user-tmpfiles.d`, re-linking files on every activation).
- `/config` itself is owned by root: preservation's tmpfiles rule creates `/persistent/config` as
  `root:root 0755` on every boot. Top-level entries need sudo until the rule sets the owner.
- Secure Boot is configured (lanzaboote) but not enforced in firmware; hibernation is unavailable
  (swap is zram only).

## Secrets

sops-nix with age. Hosts decrypt with `/var/lib/sops-age-keys` (read from `/persistent` on
preserved hosts); humans edit with their own key in `~/.config/sops/age/keys.txt`.
Declare secrets with `nixos.sops.secrets.<name>` and use `config.sops.secrets.<name>.path`.
User login passwords: `secretPassword = true` in `users.nix` → `passwords/<user>` in secrets.yaml.
`mkpasswd` takes one unconfirmed line: an accidental Enter yields a valid hash of the **empty**
password (greetd accepts it via `nullok`, sudo doesn't). Check a new hash before switching.
