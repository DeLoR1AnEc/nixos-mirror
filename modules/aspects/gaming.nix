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
        xorg.libXtst
      ];

      environment.sessionVariables = {
        STEAM_EXTRA_COMPAT_TOOLS_PATHS = "\${HOME}/.steam/root/compatibilitytools.d";
      };

      hardware.graphics = {
        enable = true;
        enable32Bit = true;
        package = pkgs.mesa;
        package32 = pkgs.pkgsi686Linux.mesa;
      };
    };
}
