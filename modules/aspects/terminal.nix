{
  den.aspects.terminal = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = [ pkgs.foot ];
      };

    hjem =
      { pkgs, ... }:
      {
        xdg.config.files."foot/foot.ini".text = ''
          [main]
          term=foot
          font=Maple Mono NF:size=13
          dpi-aware=no
          resize-keep-grid=no
          shell=${pkgs.bash}/bin/bash --login

          [mouse]
          hide-when-typing=yes
        '';
      };
  };
}
