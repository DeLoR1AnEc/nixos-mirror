{
  # The rice's palette: ./palette.toml (OKLCH) is the one place colors are defined.
  # Built into Noctalia's palette (~/.config/noctalia/palettes/Sagittarius.json) and Umbriel's
  # colors (~/.config/umbriel/colors.toml, for config.toml's [include]); palette changes reach
  # those on the next rebuild. The greeter gets it in its greeter.toml (aspects/noctalia/greeter.nix);
  # the sky reads palette.toml live (see aspects/sky).
  # Inspect every color: `python3 modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml`
  den.aspects.palette.hjem =
    { pkgs, ... }:
    let
      generate =
        what: name:
        pkgs.runCommand name { nativeBuildInputs = [ pkgs.python3 ]; } ''
          python3 -B ${./palette.py} ${what} ${./palette.toml} > $out
        '';
      noctalia = generate "noctalia" "noctalia-palette.json";
      umbriel = generate "umbriel" "umbriel-colors.toml";
    in
    {
      xdg.config.files = {
        "noctalia/palettes/Sagittarius.json".source = noctalia;
        "umbriel/colors.toml".source = umbriel;
      };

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
        ];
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
