{ inputs, ... }:
{
  den.default.nixos =
    { pkgs, ... }:
    {
      # Additional stuff
      imports = [ inputs.nix-index-database.nixosModules.default ];

      nixpkgs.config.allowUnfree = true;
      programs.nix-index-database.comma.enable = true;
      programs.nix-ld.enable = true;
      programs.nh = {
        enable = true;

        clean.enable = true;
        clean.dates = "weekly";
        clean.extraArgs = "--delete-older-than 7d";
      };

      nix = {
        # Lix Implementation
        package = pkgs.lixPackageSets.stable.lix;

        optimise = {
          automatic = true;
          dates = "weekly";
        };

        settings = {
          keep-outputs = true;
          keep-derivations = true;
          use-xdg-base-directories = true;
          auto-optimise-store = true;
          trusted-users = [ "@wheel" ];

          experimental-features = [
            "nix-command"
            "flakes"
          ];

          # Trusted caches
          trusted-substituters = [
            "https://nix-community.cachix.org"
          ];
          trusted-public-keys = [
            "nix-community.cachix.org-1:mB9FSh9qf2dCimDSUo8Zy7bkq5CX+/rkCWyvRCYg3Fs="
          ];
        };
      };

      # Nix tools built against Lix instead of CppNix.
      nixpkgs.overlays = [
        (final: prev: {
          inherit (prev.lixPackageSets.stable)
            nixpkgs-review
            nix-eval-jobs
            nix-fast-build
            ;
        })
      ];
    };
}
