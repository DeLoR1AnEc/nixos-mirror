# ✦ NixOS

My NixOS fleet, written as [den](https://github.com/vic/den) aspects: small, composable pieces
that hosts and users pick from.

> [!WARNING]
> Made for my machines. It probably won't work on yours as is.

## Hosts

| Host | What | Status |
|---|---|---|
| `sagittarius` | Desktop (AMD) | ✅ |
| `installer` | Install ISO | ✅ |
| `electron` | ThinkPad T480 | ⏳ not ported yet |

## Stack

| | |
|---|---|
| **Structure** | [den](https://github.com/vic/den) + [import-tree](https://github.com/vic/import-tree): every file under `modules/` is loaded |
| **Desktop** | [Umbriel](https://github.com/noctalia-dev/umbriel) compositor, [Noctalia](https://github.com/noctalia-dev/noctalia) shell and greeter, [Luciole](https://github.com/noctalia-dev/luciole) files, a live sky background ([skyfield](https://rhodesmill.org/skyfield/)) |
| **Home** | [hjem](https://github.com/feel-co/hjem) |
| **Nix** | [Lix](https://lix.systems), [nh](https://github.com/nix-community/nh) |
| **Disks** | [disko](https://github.com/nix-community/disko), [nixos-facter](https://github.com/nix-community/nixos-facter), tmpfs root with [preservation](https://github.com/nix-community/preservation) |
| **Boot** | Secure Boot via [lanzaboote](https://github.com/nix-community/lanzaboote) |
| **Secrets** | [sops-nix](https://github.com/Mic92/sops-nix) with age |

## Layout

```
modules/
├── den.nix          den setup, host/user options
├── defaults.nix     aspects every host gets
├── users.nix        all users
├── nix.nix          nix / Lix settings
├── hosts/<host>/    host definition, disk layout, hardware report
└── aspects/         everything else, one aspect per file
```

Hosts pick aspects with `<name>` in their `includes`; `<presets/desktop>` bundles a graphical machine.
More detail for contributors (and AI agents) in [AGENTS.md](AGENTS.md).

## Everyday

Run from the repo root. Recipes run in nushell.

| Command | Does |
|---|---|
| `just switch` | Rebuild and switch this machine (`just switch <host>` for another) |
| `just update` | Update flake inputs |
| `just build` | Build the installer ISO into `./result` |
| `just flash <drive>` | Write the ISO to a drive (e.g. `sda`) |
| `just ssh <host>` | Create the host's and your SSH keys |
| `just unlock` | Hand `/config` to your user after an install |
| `just color` | Print the terminal colour palette |
| `just power` | Battery level |

## Desktop

A night-sky star chart: Umbriel and Noctalia carry the look, apps just get dark mode. Details in
[docs/rice.md](docs/rice.md).

| What | Where | Applies |
|---|---|---|
| Colors (OKLCH) | `modules/aspects/palette/palette.toml` | rebuild + switch (sky: restart it) |
| Accent (5 to pick from) | `accent` lists them, `accent <name>` | at once (login screen: rebuild + switch) |
| Umbriel | `modules/aspects/umbriel/config.toml`, `keybinds.toml`, `rules.toml` | on save |
| Noctalia | `modules/aspects/noctalia/config.toml`, `theme.toml`, `plugins.toml` | on save |
| Login screen | `modules/aspects/noctalia/greeter.toml` | rebuild + switch |
| Live sky background | `modules/aspects/sky/sky.py` | `systemctl --user restart sky` |

The Umbriel, Noctalia and greeter configs start as every option at its default; change values in place.

```nu
python3 modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml   # gamut + contrast
umbriel config validate                    # before trusting an Umbriel edit
noctalia config validate modules/aspects/noctalia/config.toml
sky --once ~/sky.png                       # render the sky to a file
journalctl --user -u sky -f                # sky log
```

> [!NOTE]
> Changes made in Noctalia's settings GUI are saved to `~/.local/state/noctalia/settings.toml`
> and win over the files here. If an edit seems to do nothing, check that file.

## Installing

**Make the USB**

1. `just build`
2. Find the drive with `lsblk`
3. `sudo just flash <drive>`

**On the target machine**

1. Boot the USB, then run `nu /etc/install`
2. Pick the branch and the host, confirm. ⚠️ The disk is erased.
3. Near the end, the installer prints the new host's age public key: add it to `.sops.yaml`
   (see [Secrets](#secrets)) and let the installer re-fetch the repo.
4. Reboot and log in, then:
   ```nu
   cd /config
   sudo just unlock
   just ssh <host>
   ```

## Secrets

Encrypted with [sops](https://github.com/getsops/sops) + age in
`modules/aspects/secrets/secrets.yaml`. Who can decrypt it is listed in [`.sops.yaml`](.sops.yaml):
public keys only, private keys never enter the repo.

| Key | Private key lives in | Public key |
|---|---|---|
| You | `~/.config/sops/age/keys.txt` | `age-keygen -y ~/.config/sops/age/keys.txt` |
| A host | `/persistent/var/lib/sops-age-keys` | `sudo age-keygen -y /persistent/var/lib/sops-age-keys` |

> [!IMPORTANT]
> Back up your personal key (e.g. in Bitwarden). Lose it and every host key, and the secrets are gone.

**Your key, once**

```nu
mkdir ~/.config/sops/age
age-keygen -o ~/.config/sops/age/keys.txt
chmod 600 ~/.config/sops/age/keys.txt
```

**A host's key**: made by the installer. To make one by hand:

```nu
sudo age-keygen -o /persistent/var/lib/sops-age-keys
sudo chmod 600 /persistent/var/lib/sops-age-keys
```

**Adding a recipient**: paste the public key into `.sops.yaml` (the file shows where), then

```nu
sops updatekeys modules/aspects/secrets/secrets.yaml
```

**Editing**

```nu
sops modules/aspects/secrets/secrets.yaml
```

**Login passwords**: users with `secretPassword = true` in `modules/users.nix` read their hash
from `passwords.<user>`:

```nu
mkpasswd -m yescrypt   # paste the output as passwords.<user> in secrets.yaml
```
