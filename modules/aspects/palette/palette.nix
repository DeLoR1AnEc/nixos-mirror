{
  # The rice's palette: ./palette.toml (OKLCH) is the one place colors are defined.
  # Built into Noctalia's palette (~/.config/noctalia/palettes/Sagittarius.json) and Umbriel's
  # colors (~/.config/umbriel/colors.toml, for config.toml's [include]); palette changes reach
  # those on the next rebuild. The sky reads palette.toml live (see aspects/sky).
  # Inspect every color: `python3 modules/aspects/palette/palette.py check modules/aspects/palette/palette.toml`
  den.aspects.palette.hjem =
    { pkgs, ... }:
    let
      generate =
        what: name:
        pkgs.runCommand name { nativeBuildInputs = [ pkgs.python3 ]; } ''
          python3 -B ${./palette.py} ${what} ${./palette.toml} > $out
        '';
    in
    {
      xdg.config.files = {
        "noctalia/palettes/Sagittarius.json".source = generate "noctalia" "noctalia-palette.json";
        "umbriel/colors.toml".source = generate "umbriel" "umbriel-colors.toml";
      };
    };
}
