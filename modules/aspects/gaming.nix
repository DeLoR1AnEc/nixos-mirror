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
      
      services.qbittorrent = {
        enable = true;
        openFirewall = true;
      };

      environment.systemPackages = with pkgs; [
        prismlauncher
        lutris
        protonup-ng
      ];

      environment.sessionVariables = {
        STEAM_EXTRA_COMPAT_TOOLS_PATHS = "\${HOME}/.steam/root/compatibilitytools.d";
      };
    };
}
