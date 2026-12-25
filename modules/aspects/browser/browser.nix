{ live, ... }:
let
  bitwardenExtension = "{446900e4-71c2-419f-a6a7-df9c091e268b}";

  # Preferences as policy defaults: the starting point, still changeable in Settings / about:config.
  defaults = {
    # Load userChrome.css / userContent.css (the rice's look, below).
    "toolkit.legacyUserProfileCustomizations.stylesheets" = true;
    # LibreWolf clears cookies and site data on every close; keep them, so logins survive.
    # The cache is still cleared.
    "privacy.clearOnShutdown_v2.cookiesAndStorage" = false;
    # Dark, compact, no window buttons in the tab strip (Umbriel has none either).
    "layout.css.prefers-color-scheme.content-override" = 0;
    "browser.theme.content-theme" = 0;
    "browser.theme.toolbar-theme" = 0;
    "devtools.theme" = "dark";
    "browser.compactmode.show" = true;
    "browser.uidensity" = 1;
    "browser.tabs.inTitlebar" = 0;
    "browser.toolbars.bookmarks.visibility" = "newtab";
  };
in
{
  # LibreWolf, built through its Nix wrapper so these policies merge with LibreWolf's own
  # (the NixOS programs.firefox module writes /etc/firefox/policies, which is Firefox-specific).
  # Look: ./userChrome.css (the browser's UI) and ./userContent.css (its own pages), live, with the
  # palette as CSS variables (~/.config/librewolf/palette.css, from aspects/palette).
  den.aspects.browser = {
    nixos =
      { pkgs, lib, ... }:
      let
        librewolf = pkgs.librewolf.override (old: {
          extraPolicies = (old.extraPolicies or { }) // {
            ExtensionSettings.${bitwardenExtension} = {
              install_url = "https://addons.mozilla.org/firefox/downloads/latest/bitwarden-password-manager/latest.xpi";
              installation_mode = "force_installed";
              default_area = "navbar";
            };

            # Bitwarden handles passwords.
            PasswordManagerEnabled = false;
            OfferToSaveLogins = false;

            Preferences = lib.mapAttrs (_: value: {
              Value = value;
              Status = "default";
            }) defaults;
          };
        });
      in
      {
        environment.systemPackages = [ librewolf ];

        xdg.mime.defaultApplications = {
          "text/html" = "librewolf.desktop";
          "application/xhtml+xml" = "librewolf.desktop";
          "x-scheme-handler/http" = "librewolf.desktop";
          "x-scheme-handler/https" = "librewolf.desktop";
          "x-scheme-handler/about" = "librewolf.desktop";
          "x-scheme-handler/unknown" = "librewolf.desktop";
        };
      };

    hjem =
      { pkgs, ... }:
      {
        # Lets the Bitwarden extension talk to the desktop app (system unlock, shared vault state).
        # LibreWolf reads ~/.librewolf, not ~/.mozilla, so the wrapper's nativeMessagingHosts
        # (which links into ~/.mozilla) wouldn't be found.
        files.".librewolf/native-messaging-hosts/com.8bit.bitwarden.json".text = builtins.toJSON {
          name = "com.8bit.bitwarden";
          description = "Bitwarden desktop <-> browser bridge";
          path = "${pkgs.bitwarden-desktop}/libexec/desktop_proxy";
          type = "stdio";
          allowed_extensions = [ bitwardenExtension ];
        };

        # Profiles have random directory names, so the look is linked into every profile listed in
        # profiles.ini at login (and on each switch), not placed by hjem.
        systemd.services.librewolf-chrome = {
          description = "Link the rice's userChrome/userContent into LibreWolf profiles";
          wantedBy = [ "default.target" ];
          restartTriggers = [ ./userChrome.css ./userContent.css ];
          serviceConfig = {
            Type = "oneshot";
            RemainAfterExit = true;
            ExecStart = "${pkgs.writeShellScript "librewolf-chrome" ''
              root=$HOME/.config/librewolf/librewolf
              [ -f "$root/profiles.ini" ] || exit 0
              sed -n 's/^Path=//p' "$root/profiles.ini" | while IFS= read -r path; do
                case $path in /*) dir=$path ;; *) dir=$root/$path ;; esac
                [ -d "$dir" ] || continue
                mkdir -p "$dir/chrome"
                ln -sfn ${live ./userChrome.css} "$dir/chrome/userChrome.css"
                ln -sfn ${live ./userContent.css} "$dir/chrome/userContent.css"
                ln -sfn "$HOME/.config/librewolf/palette.css" "$dir/chrome/palette.css"
              done
            ''}";
          };
        };
      };
  };
}
