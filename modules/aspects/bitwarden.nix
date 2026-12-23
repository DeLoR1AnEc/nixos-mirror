{
  # Bitwarden desktop app + `bw` CLI. The browser side (extension + bridge) lives in <browser>.
  #
  # After first login, in the desktop app: Settings →
  #   - "Allow browser integration"        (extension ↔ app)
  #   - "Unlock with system authentication" (polkit prompt; policy ships with the package)
  # Then in the extension: Settings → Account security → "Unlock with biometrics".
  den.aspects.bitwarden.nixos =
    { pkgs, ... }:
    {
      environment.systemPackages = with pkgs; [
        bitwarden-desktop
        bitwarden-cli
      ];

      # System-authentication unlock goes through polkit.
      security.polkit.enable = true;
    };
}
