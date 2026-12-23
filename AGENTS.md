# AGENTS.md

NixOS configuration for a small fleet, built with [den](https://github.com/vic/den)
(dendritic aspects) on top of a flake. Every `.nix` file under `modules/` is loaded
automatically by `import-tree`.

## Hard rules

- **Never activate a configuration.** No `nixos-rebuild switch|boot|test`, `nh os switch`,
  `just switch`, `switch-to-configuration`, or anything that changes the running system or
  bootloader. The owner switches by hand.
- **Verify read-only:** `nix eval` and `nix build --no-link` only (see Verifying).
- **Don't edit `/config`** if it exists: that's the currently deployed config, not this repo.
- **Never commit or print decrypted secrets.** `modules/aspects/secrets/secrets.yaml` is
  sops-encrypted; edit it only with `sops`. Don't create it with dummy content and leave it.
- New files must be `git add`ed before evaluating: flakes ignore untracked files.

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
  aspects/<name>/<name>.nix  an aspect with data files next to it (configs, TOML, Lua)
.sops.yaml                 sops recipients (age public keys of hosts and users)
Justfile, utils.nu         workflows (nushell)
```

Conventions:
- One aspect per file, `den.aspects.<name>`. Sub-aspects via `_.<sub>`, referenced as
  `<name/sub>` (angle brackets need `__findFile` in the module args).
- An aspect with data files gets a directory and the file `<name>/<name>.nix`, not `default.nix`.
- Helper `.nix` files that aren't modules start with `_` so import-tree skips them.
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
- Host facts are schema options in `den.nix` (`den.schema.host.options`), set in `den.hosts`.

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

## Secrets

sops-nix with age. Hosts decrypt with `/var/lib/sops-age-keys` (read from `/persistent` on
preserved hosts); humans edit with their own key in `~/.config/sops/age/keys.txt`.
Declare secrets with `nixos.sops.secrets.<name>` and use `config.sops.secrets.<name>.path`.
User login passwords: `secretPassword = true` in `users.nix` → `passwords/<user>` in secrets.yaml.
