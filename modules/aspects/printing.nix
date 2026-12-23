{
  den.aspects.printing.nixos =
    { pkgs, ... }:
    {
      services.printing.enable = true;

      hardware.sane = {
        enable = true;
        extraBackends = with pkgs; [
          sane-airscan
          hplipWithPlugin
        ];
      };

      # Network printer / scanner discovery.
      services.avahi = {
        enable = true;
        nssmdns4 = true;
        openFirewall = true;
      };

      environment.systemPackages = with pkgs; [
        simple-scan
        psutils # PostScript page tools
      ];
    };
}
