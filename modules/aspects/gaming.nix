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
      programs.nix-ld.enable = true; 
      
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
      ];

      environment.sessionVariables = {
        STEAM_EXTRA_COMPAT_TOOLS_PATHS = "\${HOME}/.steam/root/compatibilitytools.d";
      };

      hardware.graphics.enable32Bit = true;
    };
}
