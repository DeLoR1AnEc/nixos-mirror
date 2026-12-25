{ live, ... }:
{
  # ASCII animations in the palette (./ascii.py), in the spirit of donut.c:
  # - `galaxy`: a spiral galaxy turning, seen from above and in front. A frame of it, rendered at
  #   build time, is Noctalia's wallpaper (the desktop shows the sky, so it appears in the control
  #   center's user card), set in ~/.config/noctalia/wallpaper.toml (Noctalia autoloads every *.toml
  #   there) by its store path: Noctalia caches thumbnails by path + mtime, and store files all
  #   have the same mtime, so a fixed path would keep showing the old image.
  # - `blackhole`: an accretion disk with its light bent by the hole. A still frame is fastfetch's
  #   logo (shown at every new shell in foot, config.nu); fastfetch runs a logo command only once,
  #   so it can't animate. `fetch` (config.nu) is an animated try, off for now.
  # Both commands run ./ascii.py live; q or Ctrl+C quits.
  den.aspects.ascii.hjem =
    { pkgs, ... }:
    let
      python = pkgs.python3.withPackages (ps: [
        ps.numpy
        ps.pycairo
      ]);

      command =
        scene:
        pkgs.writeShellScriptBin scene ''
          export ASCII_PALETTE=${live ../palette/palette.toml}
          exec ${python}/bin/python3 -B ${live ./ascii.py} ${scene} "$@"
        '';

      # Built from the repo's palette (no accent in these scenes, so `accent` doesn't matter).
      render =
        name: script:
        pkgs.runCommand name
          {
            FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.nerd-fonts.iosevka ]; };
          }
          ''
            export HOME=$TMPDIR ASCII_PALETTE=${../palette}/palette.toml
            run() { ${python}/bin/python3 -B ${./ascii.py} "$@"; }
            ${script}
          '';

      galaxy = render "galaxy.png" "run galaxy --png $out --cols 150 --rows 46 --size 1920x1080";

      # fastfetch: info.jsonc without a logo (for `fetch`, which animates the black hole beside it)
      # and config.jsonc with a still frame of it (plain `fastfetch`). Keys padded by hand: lowercase,
      # one column, like the sky's labels. One disk (/nix: root is a tmpfs), the discrete GPU only.
      key = name: name + builtins.substring 0 (9 - builtins.stringLength name) "         ";
      info = {
        "$schema" = "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json";
        logo.type = "none";
        display = {
          separator = " ";
          color = {
            keys = "white";
            title = "bright_white";
            separator = "bright_black";
          };
        };
        modules = [
          {
            type = "title";
            format = "{user-name}@{host-name}";
          }
          {
            type = "separator";
            string = "─";
          }
          {
            type = "os";
            key = key "os";
            format = "{pretty-name}";
          }
          {
            type = "kernel";
            key = key "kernel";
            format = "{release}";
          }
          {
            type = "uptime";
            key = key "uptime";
          }
          {
            type = "packages";
            key = key "packages";
            format = "{nix-all}";
          }
          {
            type = "shell";
            key = key "shell";
          }
          {
            type = "wm";
            key = key "wm";
            format = "{pretty-name} {version}";
          }
          {
            type = "terminal";
            key = key "terminal";
          }
          {
            type = "cpu";
            key = key "cpu";
            format = "{name}";
          }
          {
            type = "gpu";
            key = key "gpu";
            hideType = "integrated";
            format = "{name}";
          }
          {
            type = "memory";
            key = key "memory";
            format = "{used} / {total}";
          }
          {
            type = "disk";
            key = key "disk";
            folders = "/nix";
            format = "{size-used} / {size-total}";
          }
          "break"
          {
            type = "colors";
            symbol = "circle";
          }
        ];
      };

      fastfetch = render "fastfetch" ''
        mkdir $out
        cp ${pkgs.writeText "info.jsonc" (builtins.toJSON info)} $out/info.jsonc
        run blackhole --frame --trim --cols 46 --rows 20 > $out/logo.txt
        ${python}/bin/python3 - $out <<'EOF'
        import json, sys
        out = sys.argv[1]
        config = json.load(open(f"{out}/info.jsonc"))
        rows = sum(1 for _ in open(f"{out}/logo.txt"))
        config["logo"] = {"type": "file-raw", "source": f"{out}/logo.txt", "width": 46, "height": rows,
                          "padding": {"top": 2, "left": 1, "right": 3}}
        json.dump(config, open(f"{out}/config.jsonc", "w"), indent=2)
        EOF
      '';
    in
    {
      packages = [
        (command "galaxy")
        (command "blackhole")
      ];

      xdg.config.files."noctalia/wallpaper.toml".text = ''
        # Generated by aspects/ascii: a frame of the ASCII galaxy, shown in the control center.
        [wallpaper.default]
        path = "${galaxy}"
      '';

      # A switch swaps the file's symlink, which Noctalia doesn't notice: ask it to reload.
      systemd.services.noctalia-wallpaper = {
        description = "Reload Noctalia after the galaxy wallpaper changes";
        partOf = [ "graphical-session.target" ];
        after = [ "noctalia.service" ];
        wantedBy = [ "graphical-session.target" ];
        restartTriggers = [ galaxy ];
        enableDefaultPath = false; # the session PATH, which has `noctalia`
        serviceConfig = {
          Type = "oneshot";
          RemainAfterExit = true;
          ExecStart = "${pkgs.writeShellScript "noctalia-wallpaper" "noctalia msg config-reload || true"}";
        };
      };
      xdg.config.files."fastfetch/config.jsonc".source = "${fastfetch}/config.jsonc";
      xdg.config.files."fastfetch/info.jsonc".source = "${fastfetch}/info.jsonc";
    };
}
