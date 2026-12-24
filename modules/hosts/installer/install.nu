#!/usr/bin/env nu
# Installs a host from this flake. Shipped on the ISO as /etc/install (see host.nix).

const repo = "https://codeberg.org/DeLoRiAnEc/NixOS.git"
const flake = "/tmp/config"

def say [msg: string] { print $"(ansi magenta_bold)==>(ansi reset) ($msg)" }

def die [msg: string] {
  print $"(ansi red_bold)error:(ansi reset) ($msg)"
  exit 1
}

# Pick one item; Esc aborts the install.
def pick [prompt: string]: list<string> -> string {
  let choice = ($in | input list --fuzzy $prompt)
  if ($choice | is-empty) { die "Aborted." }
  $choice
}

# "no" comes first, so Enter on autopilot never says yes.
def confirm [question: string]: nothing -> bool {
  (["no" "yes"] | input list $question) == "yes"
}

def main [] {
  print $"\n(ansi magenta_bold)  NixOS installer(ansi reset)\n"

  # ── Source ────────────────────────────────────────────────────
  let branches = try {
    git ls-remote --heads $repo | lines | each { split row "\t" | last | str replace "refs/heads/" "" }
  } catch {
    die "Can't reach the repo. Connect first (`nmtui`), then rerun."
  }
  let branch = ($branches | pick "Branch:")

  say $"Cloning ($branch)…"
  rm -rf $flake
  git clone --depth 1 --branch $branch $repo $flake

  let hosts = (nix eval --json $"($flake)#nixosConfigurations" --apply builtins.attrNames | from json)
  let host = ($hosts | where $it != "installer" | pick "Host:")
  let cfg = $"($flake)#nixosConfigurations.($host).config"

  # What this host needs, read from its config.
  let info = (nix eval --json $cfg --apply 'c: {
    preserved = c.preservation.enable or false;
    secureBoot = c.boot.lanzaboote.enable or false;
    pkiBundle = c.boot.lanzaboote.pkiBundle or null;
    ageKey = c.sops.age.keyFile or null;
  }' | from json)

  # ── Hardware report ───────────────────────────────────────────
  let facter = $"($flake)/modules/hosts/($host)/facter.json"
  if (not ($facter | path exists)) or (confirm $"Regenerate facter.json for ($host)?") {
    say "Generating facter.json…"
    nixos-facter -o $facter
    git -C $flake add $facter # flakes ignore untracked files
  }

  # ── Disks ─────────────────────────────────────────────────────
  if not (confirm $"Install ($host) from '($branch)'? This ERASES its disks.") { die "Aborted." }
  say "Partitioning with disko…"
  disko --mode destroy,format,mount --yes-wipe-all-disks --flake $"($flake)#($host)"

  # Live root (seen by nixos-install) plus /persistent (seen after boot) on preserved hosts.
  let roots = if $info.preserved { ["/mnt" "/mnt/persistent"] } else { ["/mnt"] }

  # ── Secure Boot ───────────────────────────────────────────────
  if $info.secureBoot {
    say "Creating Secure Boot keys…"
    sbctl create-keys
    for root in $roots {
      let dest = $"($root)($info.pkiBundle)"
      mkdir ($dest | path dirname)
      cp -r /var/lib/sbctl $dest # GUID + keys/, the layout lanzaboote's pkiBundle expects
    }
    try { chattr -i ...(glob "/sys/firmware/efi/efivars/{db,KEK}-*") }
    try { sbctl enroll-keys --microsoft } catch {
      print "Couldn't enroll keys (firmware not in Setup Mode?). Enroll later with `sudo sbctl enroll-keys --microsoft`."
    }
  }

  # ── Secrets ───────────────────────────────────────────────────
  if $info.ageKey != null {
    let key = $"/mnt($info.ageKey)"
    mkdir ($key | path dirname)
    age-keygen -o $key
    chmod 600 $key
    let pubkey = (age-keygen -y $key | str trim)

    say $"Host key for ($host):"
    print $pubkey
    print ""
    print "The host can't decrypt secrets (including login passwords) until it's a recipient."
    print $"On a machine with your key: add it to .sops.yaml as &($host), then run"
    print "  sops updatekeys modules/aspects/secrets/secrets.yaml"
    print "and push."
    if (confirm "Pushed? Pull it now (no = install without it)") {
      git -C $flake pull --ff-only
    }
  }

  # ── Install ───────────────────────────────────────────────────
  say "Running nixos-install…"
  nixos-install --flake $"($flake)#($host)" --no-root-passwd

  let dest = if $info.preserved { "/mnt/persistent/config" } else { "/mnt/config" }
  say $"Copying the flake to ($dest)…"
  cp -r $flake $dest

  print $"\n(ansi green_bold)Done.(ansi reset) Remove the USB and reboot. Then run `sudo just unlock` in /config.\n"
}
