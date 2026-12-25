{
  den.aspects.wayland = {
    nixos =
      { pkgs, lib, ... }:
      {
        programs.dconf.enable = true;
        environment = {
          systemPackages = with pkgs; [
            wl-clipboard # wl-copy / wl-paste (history is Noctalia's)
            slurp # pick a screen region
            wtype # type text / send keys
            adw-gtk3 # libadwaita look for GTK3 apps; Noctalia's gtk templates expect it
          ];
          sessionVariables = {
            NIXOS_OZONE_WL = "1";
            # Cursor for apps that don't ask the compositor (Xwayland, some toolkits); same as Umbriel's.
            XCURSOR_THEME = "Posy_Cursor_Mono";
            XCURSOR_SIZE = "32";
          };
        };

        # Dark by default. These are system defaults: Noctalia writes the user's own color-scheme
        # (from [theme] mode), which takes precedence. GTK4/libadwaita, browsers and Electron read
        # color-scheme through the portal; GTK3 needs a dark theme.
        programs.dconf.profiles.user.databases = [
          {
            settings."org/gnome/desktop/interface" = {
              color-scheme = "prefer-dark";
              gtk-theme = "adw-gtk3-dark";
              cursor-theme = "Posy_Cursor_Mono"; # from <icons>
              cursor-size = lib.gvariant.mkInt32 32;
            };
          }
        ];

        # Qt apps get their style and palette from qt5ct/qt6ct (configured on the hjem side).
        qt = {
          enable = true;
          platformTheme = "qt5ct";
        };

        # Realtime scheduling for PipeWire.
        security.rtkit.enable = true;

        # Secret Service provider (Noctalia's encrypted storage key, Bitwarden, Vesktop, IDEs, …).
        # The Login keyring is unlocked by the login password via PAM.
        services.gnome.gnome-keyring.enable = true;
        programs.seahorse.enable = true; # keyring GUI ("Passwords and Keys")
      };

    hjem =
      { config, pkgs, ... }:
      let
        # Fusion with qt*ct's bundled dark palette.
        qtct = name: pkg: ''
          [Appearance]
          style=Fusion
          custom_palette=true
          color_scheme_path=${pkg}/share/${name}/colors/darker.conf
        '';
      in
      {
        xdg.config.files."gtk-3.0/bookmarks".text = ''
          file://${config.directory}/downloads Downloads
          file://${config.directory}/documents Documents
          file://${config.directory}/projects Projects
          file://${config.directory}/pictures Pictures
          file:///games Games
        '';

        xdg.config.files."gtk-3.0/settings.ini".text = ''
          [Settings]
          gtk-decoration-layout=appmenu:none
          gtk-theme-name=adw-gtk3-dark
          gtk-cursor-theme-name=Posy_Cursor_Mono
          gtk-cursor-theme-size=32
          gtk-application-prefer-dark-theme=1
        '';

        xdg.config.files."qt5ct/qt5ct.conf".text = qtct "qt5ct" pkgs.libsForQt5.qt5ct;
        xdg.config.files."qt6ct/qt6ct.conf".text = qtct "qt6ct" pkgs.qt6Packages.qt6ct;
      };
  };
}
