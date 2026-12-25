{
  # Cursor theme and the few symbolic icons the bar needs. Apps keep their own icons (no icon theme).
  # - Cursor: Posy's Mono set (unfree), precise and colorless; selected in <wayland>, Umbriel and the
  #   greeter.
  # - Symbolic icons: Noctalia's tray (icon_type = "symbolic") asks for `<app>-symbolic` and draws it
  #   as a monochrome glyph in the text color. Apps that ship none show their normal icon, so the
  #   missing ones are drawn here (hicolor, scalable).
  den.aspects.icons.nixos =
    { pkgs, ... }:
    let
      symbolic = {
        # Bitwarden: a shield, its right half filled.
        bitwarden = ''
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
            <path fill="#bebebe" fill-rule="evenodd" d="M2.5 1h11v7c0 3.5-2.7 5.8-5.5 7C5.2 13.8 2.5 11.5 2.5 8z M4 2.5v5.5c0 2.6 1.9 4.4 4 5.4c2.1-1 4-2.8 4-5.4V2.5z"/>
            <path fill="#bebebe" d="M8 3.5h3v4.5c0 1.9-1.4 3.4-3 4.2z"/>
          </svg>
        '';
        # Vesktop: a square speech bubble, three dots.
        vesktop = ''
          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
            <path fill="#bebebe" fill-rule="evenodd" d="M1.5 2h13v9h-7.5l-3.5 3v-3h-2z M3 3.5v6h2.5v1.4l1.6-1.4h5.9v-6z"/>
            <rect fill="#bebebe" x="4.5" y="5.75" width="1.5" height="1.5"/>
            <rect fill="#bebebe" x="7.25" y="5.75" width="1.5" height="1.5"/>
            <rect fill="#bebebe" x="10" y="5.75" width="1.5" height="1.5"/>
          </svg>
        '';
      };

      icons = pkgs.runCommand "sagittarius-symbolic-icons" { } ''
        dir=$out/share/icons/hicolor/scalable/apps
        mkdir -p $dir
        ${pkgs.lib.concatStrings (
          pkgs.lib.mapAttrsToList (name: svg: ''
            cp ${pkgs.writeText "${name}-symbolic.svg" svg} $dir/${name}-symbolic.svg
          '') symbolic
        )}
      '';
    in
    {
      environment.systemPackages = [
        icons
        pkgs.posy-cursors
      ];
    };
}
