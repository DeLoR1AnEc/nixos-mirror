{
  den.aspects.engineering = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = with pkgs; [
          kicad
          freecad
          ltspice

          (callPackage ./_simulide.nix { })
        ];
      };

    # Hidden from the launcher (the suite's own entry stays), keeping their file associations:
    # a copy of each desktop entry with NoDisplay=true in ~/.local/share/applications wins.
    hjem =
      { pkgs, lib, ... }:
      {
        xdg.data.files =
          lib.genAttrs'
            [
              "org.kicad.eeschema.desktop"
              "org.kicad.pcbnew.desktop"
              "org.kicad.gerbview.desktop"
              "org.kicad.pcbcalculator.desktop"
              "org.kicad.bitmap2component.desktop"
            ]
            (id: {
              name = "applications/${id}";
              value.source = pkgs.runCommand id { } ''
                sed '/^\[Desktop Entry\]/a NoDisplay=true' ${pkgs.kicad}/share/applications/${id} > $out
              '';
            });
      };
  };
}
