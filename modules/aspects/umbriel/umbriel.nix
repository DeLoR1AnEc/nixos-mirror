{ inputs, live, ... }:
{
  # Umbriel, Noctalia's Wayland compositor.
  # The NixOS module also sets up its portal, dconf, polkit and the session entry for the greeter.
  den.aspects.umbriel = {
    nixos = {
      imports = [ inputs.umbriel.nixosModules.default ];
      programs.umbriel.enable = true;
    };

    hjem =
      { pkgs, ... }:
      {
        imports = [ inputs.umbriel.hjemModules.default ];

        programs.umbriel.enable = true;

        # `window-opacity` (Mod+A): the focused app's opacity, round-robin (./window-opacity.py).
        packages = [
          (pkgs.writeScriptBin "window-opacity" ("#!${pkgs.python3}/bin/python3 -I\n" + builtins.readFile ./window-opacity.py))
        ];

        # ~/.config/umbriel/config.toml → ./config.toml in /config (live: Umbriel reloads on save).
        # config.toml holds every option at its default (generated from `umbriel config schema`);
        # ./keybinds.toml and ./rules.toml are included from /config directly, so they're live too.
        # Check edits with `umbriel config validate`; a broken file at startup means built-in defaults.
        xdg.config.files."umbriel/config.toml".source = live ./config.toml;
      };

    # Monitors are per machine: the host's `outputs` become ~/.config/umbriel/outputs.toml,
    # which config.toml pulls in via [include.optional]. Every output holds only the named
    # workspaces α–ε from config.toml (`workspaces = "global"`) unless the host says otherwise.
    includes = [
      (
        { host, ... }:
        {
          hjem =
            { pkgs, lib, ... }:
            {
              xdg.config.files."umbriel/outputs.toml" = lib.mkIf (host.outputs != { }) {
                source = (pkgs.formats.toml { }).generate "umbriel-outputs.toml" {
                  output = lib.mapAttrs (_: o: { workspaces = "global"; } // o) host.outputs;
                };
              };
            };
        }
      )
    ];
  };
}
