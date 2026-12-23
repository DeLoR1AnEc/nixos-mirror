{
  den.aspects.gaming.nixos =
    { pkgs, ... }:
    {
      programs.steam = {
        enable = true;
        remotePlay.openFirewall = true;
        dedicatedServer.openFirewall = true;
        gamescopeSession.enable = true;
      };

      programs.gamemode.enable = true;

      environment.systemPackages = with pkgs; [
        prismlauncher
        lutris
        protonup-ng
        r2modman
        qbittorrent
        goldberg-emu
        love
        ryubing
        libva-utils
        libxtst
        samrewritten # Steam achievement manager
        en-croissant # chess
      ];

      # Game streaming host. Started by hand (`systemctl --user start sunshine`), like before.
      services.sunshine = {
        enable = true;
        autoStart = false;
        capSysAdmin = true; # needed for KMS screen capture
      };

      # Where protonup-ng puts GE-Proton etc.
      environment.sessionVariables.STEAM_EXTRA_COMPAT_TOOLS_PATHS = "\${HOME}/.steam/root/compatibilitytools.d";

      # 32-bit Mesa for Proton / older games.
      hardware.graphics = {
        enable = true;
        enable32Bit = true;
      };
    };
}
