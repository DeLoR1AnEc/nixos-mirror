{
  den.aspects.wayland = {
    nixos =
      { pkgs, ... }:
      {
        programs.dconf.enable = true;
        environment = {
          systemPackages = with pkgs; [
            wl-clipboard
            cliphist
          ];
          sessionVariables.NIXOS_OZONE_WL = "1";
        };
      };

    maid = {
      file.xdg_config."gtk-3.0/bookmarks".text = ''
        "file:///{{home}}/downloads Downloads"
        "file:///{{home}}/documents Documents"
        "file:///{{home}}/coding Coding"
        "file:///{{home}}/pictures Pictures"
        "file:///games Games"
      '';

      file.xdg_config."gtk-3.0/settings.ini".text = ''
        [Settings]
        gtk-decoration-layout=appmenu:none
      '';
    };
  };
}
