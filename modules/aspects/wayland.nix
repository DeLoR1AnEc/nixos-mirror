{
  den.aspects.wayland = {
    nixos =
      { pkgs, ... }:
      {
        programs.dconf.enable = true;
        environment = {
          systemPackages = with pkgs; [
            wl-clipboard # wl-copy / wl-paste (history is Noctalia's)
            slurp # pick a screen region
            wtype # type text / send keys
            pavucontrol
          ];
          sessionVariables.NIXOS_OZONE_WL = "1";
        };

        # Realtime scheduling for PipeWire.
        security.rtkit.enable = true;

        # Secret Service provider (Noctalia's encrypted storage key, Bitwarden, Vesktop, IDEs, …).
        # The Login keyring is unlocked by the login password via PAM.
        services.gnome.gnome-keyring.enable = true;
        programs.seahorse.enable = true; # keyring GUI ("Passwords and Keys")
      };

    hjem =
      { config, ... }:
      {
        xdg.config.files."gtk-3.0/bookmarks".text = ''
          file://${config.directory}/downloads Downloads
          file://${config.directory}/documents Documents
          file://${config.directory}/coding Coding
          file://${config.directory}/pictures Pictures
          file:///games Games
        '';

        xdg.config.files."gtk-3.0/settings.ini".text = ''
          [Settings]
          gtk-decoration-layout=appmenu:none
        '';
      };
  };
}
