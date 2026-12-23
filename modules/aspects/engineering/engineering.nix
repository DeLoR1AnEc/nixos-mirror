{
  den.aspects.engineering.nixos =
    { pkgs, ... }:
    {
      environment.systemPackages = with pkgs; [
        kicad
        freecad
        ltspice

        # Custom build of the SimulIDE dev line (not in nixpkgs at this version).
        (callPackage ./_simulide.nix { versionNum = "2.1.0"; })
      ];
    };
}
