{
  den.aspects.neovim = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = with pkgs; [
          neovim
          (ripgrep.override { withPCRE2 = true; })
          lazygit
          tree-sitter
          nil

          fd
          gdu
          gcc
          git
          unzip
          nodejs
          bottom
        ];

        environment.sessionVariables.EDITOR = "nvim";
      };

    # AstroNvim config → ~/.config/nvim
    hjem.xdg.config.files."nvim".source = ./config;
  };
}
