{ live, lib, ... }:
{
  # The rice's palette: ./palette.toml (OKLCH) is the one place colors are defined.
  # Built into Noctalia's palette (~/.config/noctalia/palettes/Sagittarius.json) and Umbriel's
  # colors (~/.config/umbriel/colors.toml, for config.toml's [include]) with the accent palette.toml
  # selects; palette changes reach those on the next rebuild. Every accent also gets its own pair
  # (Sagittarius-<accent>.json, umbriel/accents/<accent>.toml) for `accent <name>`, which switches
  # live. The greeter gets it in its greeter.toml (aspects/noctalia/greeter.nix); the sky reads
  # palette.toml live (see aspects/sky); foot gets ~/.config/foot/colors.ini (cursor in the selected
  # accent, so `accent` reaches it at the next rebuild).
  # Inspect every color: `python3 modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml`
  den.aspects.palette.hjem =
    { pkgs, ... }:
    let
      accents = lib.attrNames (lib.importTOML ./palette.toml).accents;

      generate =
        what: name: accent:
        pkgs.runCommand name { nativeBuildInputs = [ pkgs.python3 ]; } ''
          python3 -B ${./palette.py} ${what} ${./palette.toml} ${accent} > $out
        '';
      noctalia = generate "noctalia" "noctalia-palette.json" "";
      umbriel = generate "umbriel" "umbriel-colors.toml" "";
      foot = generate "foot" "foot-colors.ini" ""; # foot reads it at start: new windows get changes
      css = generate "css" "palette.css" ""; # LibreWolf's chrome (aspects/browser), read at start
      perAccent = lib.genAttrs accents (a: {
        noctalia = generate "noctalia" "noctalia-palette-${a}.json" a;
        umbriel = generate "umbriel" "umbriel-colors-${a}.toml" a;
      });

      # `accent`: list the accents; `accent <name>`: select one in palette.toml and point Noctalia
      # (theme.toml), Umbriel (config.toml) and the sky at it. All three are live files in /config.
      # Writes in place (`>`), keeping each file's inode for the programs that watch it.
      accentCmd = pkgs.writeShellScriptBin "accent" ''
        set -euo pipefail
        palette=${live ./palette.toml}
        theme=${live ../noctalia/theme.toml}
        umbriel=${live ../umbriel/config.toml}
        names=$(${pkgs.python3}/bin/python3 -B ${live ./palette.py} accents "$palette")
        current=$(head -n1 <<<"$names")

        if [ $# -eq 0 ]; then
          for n in $names; do [ "$n" = "$current" ] && echo "* $n" || echo "  $n"; done
          exit 0
        fi
        name=$1
        grep -qx "$name" <<<"$names" || { echo "unknown accent: $name (try: $(echo $names))" >&2; exit 1; }

        edit() { local out; out=$(sed "$2" "$1"); printf '%s\n' "$out" > "$1"; }
        edit "$palette" "s/^accent = \".*\"/accent = \"$name\"/"
        edit "$theme" "s/^\(custom_palette *= \)\".*\"/\1\"Sagittarius-$name\"/"
        edit "$umbriel" "s#~/.config/umbriel/\(colors\|accents/[a-z]*\)\.toml#~/.config/umbriel/accents/$name.toml#"
        systemctl --user try-restart sky.service || true
        echo "accent: $name (the greeter follows on the next rebuild)"
      '';
    in
    {
      packages = [ accentCmd ];

      xdg.config.files = {
        "noctalia/palettes/Sagittarius.json".source = noctalia;
        "umbriel/colors.toml".source = umbriel;
        "foot/colors.ini".source = foot;
        "librewolf/palette.css".source = css;
      }
      // lib.concatMapAttrs (a: f: {
        "noctalia/palettes/Sagittarius-${a}.json".source = f.noctalia;
        "umbriel/accents/${a}.toml".source = f.umbriel;
      }) perAccent;

      # A switch swaps those files' symlinks, which neither program notices (they watch for edits).
      # hjem restarts this when the files change, and it asks both to reload.
      systemd.services.palette-reload = {
        description = "Reload Umbriel and Noctalia after a palette change";
        partOf = [ "graphical-session.target" ];
        after = [ "noctalia.service" ];
        wantedBy = [ "graphical-session.target" ];
        restartTriggers = [
          noctalia
          umbriel
        ]
        ++ lib.concatMap (f: [
          f.noctalia
          f.umbriel
        ]) (lib.attrValues perAccent);
        enableDefaultPath = false; # the session PATH, which has `umbriel` and `noctalia`
        serviceConfig = {
          Type = "oneshot";
          RemainAfterExit = true;
          ExecStart = "${pkgs.writeShellScript "palette-reload" ''
            umbriel msg config-reload || true
            noctalia msg config-reload || true
          ''}";
        };
      };
    };
}
