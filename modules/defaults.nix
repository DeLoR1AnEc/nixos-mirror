# Applies to every host (and, for home classes, every user).
{ __findFile, ... }:
{
  den.default = {
    includes = [
      <boot>
      <secrets>

      <networking>
      <networking/ssh>
      <locales>
      <xdg>

      <git>
      <shell>
      <neovim>
    ];

    nixos.system.stateVersion = "25.11";
  };
}
