> [!WARNING]
> Please note that this config may not work on your machine as is.

# Install
## Building and flashing the installer
1. `just build`
2. Find your USB drive with `lsblk`
3. `sudo just flash '<your usb drive>'`

## On the target machine
1. `nu /etc/install`
2. Go through the installer. Near the end it prints the new host's age key (see Secrets).
3. Reboot into the system and log in
4. `cd /config`
5. `sudo just unlock`
6. `just ssh <host>`

# Secrets
Encrypted with [sops](https://github.com/getsops/sops) + age in `modules/aspects/secrets/secrets.yaml`.
Recipients are listed in `.sops.yaml`.

## Your personal key (once per person)
```sh
mkdir -p ~/.config/sops/age
age-keygen -o ~/.config/sops/age/keys.txt   # prints "Public key: age1…"
chmod 600 ~/.config/sops/age/keys.txt
```
Back this file up somewhere safe (e.g. Bitwarden). Losing it and every host key means losing the secrets.
Put the public key in `.sops.yaml` under `keys:` and in the creation rule.

## A host's key
Created by the installer, or by sops-nix on first activation. Print its public key on the host:
```sh
sudo age-keygen -y /var/lib/sops-age-keys
```
Add it to `.sops.yaml`, then re-encrypt for the new recipient list:
```sh
sops updatekeys modules/aspects/secrets/secrets.yaml
```

## Editing
```sh
sops modules/aspects/secrets/secrets.yaml
```
Login password for a user with `secretPassword = true` (in `modules/users.nix`):
```sh
mkpasswd -m yescrypt   # paste the hash as passwords.<user> in secrets.yaml
```
Once that's in place, delete the user's fallback `hashedPassword` from `users.nix`.
