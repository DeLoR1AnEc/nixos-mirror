{
  outputs =
    inputs:
    (inputs.nixpkgs.lib.evalModules {
      specialArgs.inputs = inputs;
      modules = [ (inputs.import-tree ./modules) ];
    }).config.flake;

  inputs = {
    # Packages
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
    nixpkgs-stable.url = "github:nixos/nixpkgs/nixos-26.11";
    nur.url = "github:nix-community/NUR";

    # Home
    hjem = {
      url = "github:feel-co/hjem";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Noctalia ecosystem
    # No nixpkgs.follows: Noctalia's own pin is what noctalia.cachix.org has prebuilt.
    noctalia.url = "github:noctalia-dev/noctalia";
    noctalia-greeter = {
      url = "github:noctalia-dev/noctalia-greeter";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    luciole = {
      url = "github:noctalia-dev/luciole";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    umbriel = {
      url = "github:noctalia-dev/umbriel";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Dendritic
    den.url = "github:vic/den";
    import-tree.url = "github:vic/import-tree";

    # Hardware
    nixos-hardware.url = "github:nixos/nixos-hardware";
    nixos-facter.url = "github:nix-community/nixos-facter";
    disko.url = "github:nix-community/disko";

    # Other
    sops-nix.url = "github:Mic92/sops-nix";
    lanzaboote.url = "github:nix-community/lanzaboote";
    preservation.url = "github:nix-community/preservation";
    nix-index-database.url = "github:nix-community/nix-index-database";
  };
}
