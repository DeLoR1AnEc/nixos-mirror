{ inputs, ... }:
{
  # Umbriel, Noctalia's Wayland compositor.
  # The NixOS module also sets up its portal, dconf, polkit and the session entry for the greeter.
  den.aspects.umbriel = {
    nixos = {
      imports = [ inputs.umbriel.nixosModules.default ];
      programs.umbriel.enable = true;
    };

    hjem = {
      imports = [ inputs.umbriel.hjemModules.default ];

      programs.umbriel = {
        enable = true;
        # ./config.toml → ~/.config/umbriel/config.toml.
        # Started as a copy of Umbriel's packaged starter config (examples/config.toml).
        # Umbriel reports config errors at runtime; check edits with `umbriel config validate`.
        settings = ./config.toml;
      };
    };

    # Monitors are per machine: the host's `outputs` become ~/.config/umbriel/outputs.toml,
    # which config.toml pulls in via [include.optional].
    includes = [
      (
        { host, ... }:
        {
          hjem =
            { pkgs, lib, ... }:
            {
              xdg.config.files."umbriel/outputs.toml" = lib.mkIf (host.outputs != { }) {
                source = (pkgs.formats.toml { }).generate "umbriel-outputs.toml" { output = host.outputs; };
              };
            };
        }
      )
    ];
  };
}
