let
  bitwardenExtension = "{446900e4-71c2-419f-a6a7-df9c091e268b}";
in
{
  # LibreWolf, built through its Nix wrapper so these policies merge with LibreWolf's own
  # (the NixOS programs.firefox module writes /etc/firefox/policies, which is Firefox-specific).
  den.aspects.browser = {
    nixos =
      { pkgs, ... }:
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

    # Lets the Bitwarden extension talk to the desktop app (system unlock, shared vault state).
    # LibreWolf reads ~/.librewolf, not ~/.mozilla, so the wrapper's nativeMessagingHosts
    # (which links into ~/.mozilla) wouldn't be found.
    hjem =
      { pkgs, ... }:
      {
        files.".librewolf/native-messaging-hosts/com.8bit.bitwarden.json".text = builtins.toJSON {
          name = "com.8bit.bitwarden";
          description = "Bitwarden desktop <-> browser bridge";
          path = "${pkgs.bitwarden-desktop}/libexec/desktop_proxy";
          type = "stdio";
          allowed_extensions = [ bitwardenExtension ];
        };
      };
  };
}
