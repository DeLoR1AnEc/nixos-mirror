{
  den.aspects.art.nixos =
    { pkgs, ... }:
    {
      environment.systemPackages = with pkgs; [
        krita
        gimp
        aseprite
        blockbench
      ];
    };
}
