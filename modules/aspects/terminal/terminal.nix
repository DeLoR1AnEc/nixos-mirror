{ live, ... }:
{
  # foot. ./foot.ini is live (new windows read it); its colors are generated from the palette
  # (aspects/palette writes ~/.config/foot/colors.ini). The prompt is in <shell>.
  den.aspects.terminal = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = [ pkgs.foot ];
      };

    hjem.xdg.config.files."foot/foot.ini".source = live ./foot.ini;
  };
}
