{
  den.aspects.office = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = with pkgs; [
          libreoffice-qt
          typst

          # Spell check & hyphenation
          hunspell
          hunspellDicts.en_US
          hunspellDicts.pl_PL
          hyphenDicts.en_US
          hyphenDicts.pl_PL
        ];
      };

    # Hidden from the launcher (the suite's own entry stays), keeping their file associations:
    # a copy of each desktop entry with NoDisplay=true in ~/.local/share/applications wins.
    hjem =
      { pkgs, lib, ... }:
      {
        xdg.data.files = lib.genAttrs' [ "base.desktop" "draw.desktop" "math.desktop" ] (id: {
          name = "applications/${id}";
          value.source = pkgs.runCommand id { } ''
            sed '/^\[Desktop Entry\]/a NoDisplay=true' ${pkgs.libreoffice-qt}/share/applications/${id} > $out
          '';
        });
      };
  };
}
