{ inputs, live, ... }:
{
  # Noctalia shell (bar, launcher, panels).
  # Include on a host; its users get the hjem half through host-aspects.
  den.aspects.noctalia = {
    nixos = {
      imports = [ inputs.noctalia.nixosModules.default ];

      programs.noctalia = {
        enable = true;
        # NetworkManager, Bluetooth, UPower, power-profiles-daemon (all mkDefault).
        recommendedServices.enable = true;
        # The user service is started from the hjem side, per user.
        systemd.enable = false;
      };

      # Prebuilt Noctalia (only matches while the input doesn't follow our nixpkgs).
      nix.settings = {
        extra-substituters = [ "https://noctalia.cachix.org" ];
        extra-trusted-public-keys = [ "noctalia.cachix.org-1:pCOR47nnMEo5thcxNDtzWpOxNFQsBRglJzxWPp3dkU4=" ];
      };
    };

    hjem = {
      imports = [ inputs.noctalia.hjemModules.default ];

      programs.noctalia = {
        enable = true;
        # Starts with graphical-session.target (Umbriel brings it up).
        systemd.enable = true;
      };

      # ~/.config/noctalia/config.toml → ./config.toml in /config (live: Noctalia hot-reloads).
      # config.toml holds every setting at its default (from `noctalia config export full`) and
      # includes ./theme.toml (the palette) and ./plugins.toml (the sky) from /config directly.
      # Check edits with `noctalia config validate <file>`. GUI changes go to
      # ~/.local/state/noctalia/settings.toml, which wins over these files.
      xdg.config.files."noctalia/config.toml".source = live ./config.toml;
    };
  };
}
