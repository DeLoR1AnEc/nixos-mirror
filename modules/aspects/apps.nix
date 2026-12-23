{
  den.aspects.apps.nixos =
    { pkgs, ... }:
    {
      environment.systemPackages = with pkgs; [
        # Communication & notes
        vesktop
        obsidian

        # Development
        zed-editor
        intellij-idea
        jdk21
        cargo
        gnumake
      ];
    };
}
