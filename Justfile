set shell := ["nu", "--env-config", "./utils.nu", "-c"]

default:
    just --list

# ==== Nix ====

# Update inputs
[group('nix')]
update:
    nix flake update

# Rebuild and switch config
[group('nix')]
switch host=`hostname`:
    nh os switch -a .#{{ host }}

# ==== Install ====

# Build the installer image
[group('install')]
build:
    nix build .#nixosConfigurations.installer.config.system.build.image --log-format bar

# Flash the installer image to drive
[group('install')]
flash drive:
    flash {{ drive }}

# Generate an ssh key
[group('install')]
ssh host:
    sudo ssh-keygen -t ed25519 -C "{{ host }}" -f /etc/ssh/host
    ssh-keygen -t ed25519 -C "{{ host }}" -f ~/.ssh/host

# Unlock /config for the user
[group('install')]
unlock:
    chown -R ($env.SUDO_USER + ":users") /config
    chmod -R u+w /config

# ==== Misc =====

# Print the ansi colors
[group('misc')]
color args="":
    color {{ args }}

# Get current power level
[group('misc')]
power:
    cat /sys/class/power_supply/BAT0/capacity
