{
  den.aspects.office.nixos =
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
}
