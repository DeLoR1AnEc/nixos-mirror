{
  den.aspects.neovim = {
    nixos =
      { pkgs, ... }:
      {
        environment.systemPackages = with pkgs; [
          neovim
          ripgrep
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

        environment.sessionVariables.EDITOR = "vim";
      };

    maid.file.xdg_config."nvim".source = ./config;
  };
}
