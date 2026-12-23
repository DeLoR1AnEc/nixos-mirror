{
  # Login shell stays bash (safe for scripts / TTY rescue); interactive sessions exec into nushell.
  den.aspects.shell = {
    nixos =
      { pkgs, ... }:
      {
        programs.bash.enable = true;
        programs.bash.completion.enable = true;

        programs.bash.interactiveShellInit = ''
          if [[ $- == *i* ]] && [[ -z "$NU_SHELL_ACTIVE" ]]; then
            export NU_SHELL_ACTIVE=1
            exec ${pkgs.nushell}/bin/nu
          fi
        '';

        users.defaultUserShell = pkgs.bashInteractive;

        # CLI toolbox, on every host. (grep/sed/awk/tar/xz/zstd/curl/which come with NixOS itself.)
        environment.systemPackages = with pkgs; [
          # Shell & scripting
          nushell
          just
          gum
          zellij
          python3
          try

          # Monitoring
          btop-rocm
          fastfetch
          procs
          lurk
          progress
          psmisc
          pciutils

          # Archives
          ouch
          zip
          unzipNLS
          p7zip
          rar

          # Text & data
          jq
          yq
          jc
          sad
          choose
          glow
          hexyl
          eva

          # Files & disk (ripgrep, fd, gdu come with <neovim>)
          fzf
          findup
          edir
          tree
          file
          duf
          dust

          # Networking
          wget
          aria2
          httpie
          gping
          doggo
          nmap
          tcpdump
          traceroute
          whois
          ipcalc

          # Misc
          tealdeer
          imagemagick
          pv
          kew
        ];
      };

    hjem =
      { pkgs, ... }:
      {
        files.".bash_profile".text = ''
          # Programming Languages
          export CARGO_HOME="''${XDG_DATA_HOME:-$HOME/.local/share}/cargo"
          export GOPATH="''${XDG_DATA_HOME:-$HOME/.local/share}/go"
          export GRADLE_USER_HOME="''${XDG_DATA_HOME:-$HOME/.local/share}/gradle"
          export NPM_CONFIG_CACHE="''${XDG_CONFIG_HOME:-$HOME/.config}/npm"
          export NPM_CONFIG_PREFIX="''${XDG_DATA_HOME:-$HOME/.local/share}/npm"
          export PYTHON_HISTORY="''${XDG_CONFIG_HOME:-$HOME/.config}/python/history"
          export _JAVA_OPTIONS="-Djava.util.prefs.userRoot=''${XDG_CONFIG_HOME:-$HOME/.config}/java"
          export JAVA_HOME="${pkgs.jdk21}"

          # Misc
          export WINEPREFIX="''${XDG_DATA_HOME:-$HOME/.local/share}/wine"
          export XCOMPOSECACHE="''${XDG_CACHE_HOME:-$HOME/.cache}/X11/xcompose"

          # Path
          export PATH="$HOME/.local/bin:$GOPATH:$CARGO_HOME:$NPM_CONFIG_PREFIX:$PATH"
        '';

        xdg.config.files."nushell/config.nu".source = ./config.nu;
      };
  };
}
