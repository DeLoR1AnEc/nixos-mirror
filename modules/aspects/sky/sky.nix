{ live, lib, ... }:
{
  # Live sky: the real sky straight overhead at the host's `location`, as Noctalia's background.
  # ./sky.py (the `sky` user service) renders frames and streams them to the ./plugins/sky
  # Noctalia plugin (wired up in noctalia's config). Stars, Moon and planets are computed offline;
  # satellite elements come from CelesTrak and are cached. Everything is live: edit sky.py, then
  # `systemctl --user restart sky`. Test a frame: `sky --once ~/sky.png [--at 2026-12-25T22:00:00+01:00]`.
  den.aspects.sky.includes = [
    (
      { host, ... }:
      {
        # The latest frame (SKY_LAST) lives where the greeter can read it: the lock screen and the
        # login screen show it. Preserved across boots by <preservation>.
        nixos.systemd.tmpfiles.rules = [ "d /var/lib/sky 0775 root users -" ];

        hjem =
          { pkgs, ... }:
          let
            loc = host.location;

            ephemeris = pkgs.fetchurl {
              # NASA JPL DE421: Sun, Moon and planets, 1900–2050.
              url = "https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de421.bsp";
              hash = "sha256-ogpxOdoEy8RiRUY0kY6anKaRJwROLMnU+cFuI40t7tw=";
            };
            # NASA SVS CGI Moon Kit: LRO global albedo map (public domain), as raw 1024×512 grey.
            moonMap = pkgs.runCommand "moon-albedo.gray" { nativeBuildInputs = [ pkgs.imagemagick ]; } ''
              magick ${
                pkgs.fetchurl {
                  url = "https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_poles_1k.jpg";
                  hash = "sha256-MbuTHqbjBKm0nM5Xnxc/ePlJoW5GktVnssL6CxkoqbE=";
                }
              } -colorspace gray -resize 1024x512! -depth 8 gray:$out
            '';
            constellationNames = pkgs.fetchurl {
              url = "https://raw.githubusercontent.com/Stellarium/stellarium/v24.4/skycultures/modern/constellation_names.eng.fab";
              hash = "sha256-KC+RPKXcefTWHv3i0DZvg4WjKColxjXQkCZQTNXM1NU=";
            };
            constellations = pkgs.fetchurl {
              url = "https://raw.githubusercontent.com/Stellarium/stellarium/v24.4/skycultures/modern/constellationship.fab";
              hash = "sha256-kkQcoJ1xMg7ClwmvblH/a3bwkOdXbx0OiyWj/lYmcHw=";
            };
            hyg = pkgs.fetchurl {
              # HYG v4.1 (Hipparcos-based, CC BY-SA 4.0), pinned to a commit.
              url = "https://raw.githubusercontent.com/astronexus/HYG-Database/c7f7f883fe678cc7680169a50ccd7dcc49b060ce/hyg/CURRENT/hygdata_v41.csv";
              hash = "sha256-2faf2Gu/kKTk1StMXFPqz6bfwL/e+Fv9lPCV4L6+Tr0=";
            };
            # Naked-eye stars plus any star a constellation line needs: ~9k rows instead of 120k.
            stars = pkgs.runCommand "sky-stars.csv" { nativeBuildInputs = [ pkgs.python3 ]; } ''
              python3 - ${hyg} ${constellations} > $out <<'EOF'
              import csv, sys
              lines = {int(h) for row in open(sys.argv[2]) for h in row.split()[2:]}
              out = csv.writer(sys.stdout)
              out.writerow(["hip", "ra", "dec", "mag", "ci", "proper"])
              for r in csv.DictReader(open(sys.argv[1])):
                  hip = int(r["hip"]) if r["hip"] else None
                  if r["id"] != "0" and (float(r["mag"]) <= 6.5 or hip in lines):
                      out.writerow([r["hip"], r["ra"], r["dec"], r["mag"], r["ci"], r["proper"]])
              EOF
            '';

            # Magnitude 6.5–8.5 (~53k stars): the Milky Way's dust and shape. Position and brightness only.
            faint = pkgs.runCommand "sky-faint.csv" { nativeBuildInputs = [ pkgs.python3 ]; } ''
              python3 - ${hyg} > $out <<'EOF'
              import csv, sys
              out = csv.writer(sys.stdout)
              out.writerow(["ra", "dec", "mag"])
              for r in csv.DictReader(open(sys.argv[1])):
                  if r["id"] != "0" and 6.5 < float(r["mag"]) <= 8.5:
                      out.writerow([r["ra"], r["dec"], r["mag"]])
              EOF
            '';

            python = pkgs.python3.withPackages (ps: [
              ps.skyfield
              ps.pycairo
              ps.numpy
            ]);

            # Render at the first output's resolution.
            mode = lib.head (lib.attrValues host.outputs ++ [ { mode = "1920x1080"; } ]);
            size = lib.head (lib.splitString "@" mode.mode);

            environment = {
              SKY_LAT = toString loc.latitude;
              SKY_LON = toString loc.longitude;
              SKY_PLACE = loc.name;
              SKY_SIZE = size;
              SKY_EPHEMERIS = "${ephemeris}";
              SKY_STARS = "${stars}";
              SKY_FAINT = "${faint}";
              SKY_CONSTELLATIONS = "${constellations}";
              SKY_CONSTELLATION_NAMES = "${constellationNames}";
              SKY_MOON_MAP = "${moonMap}";
              SKY_PALETTE = live ../palette/palette.toml; # live, with palette.py next to it
              SKY_LAST = "/var/lib/sky/last.png"; # lock screen + greeter wallpaper
            };

            sky = pkgs.writeShellScriptBin "sky" ''
              ${lib.concatStrings (lib.mapAttrsToList (n: v: "export ${n}=${lib.escapeShellArg v}\n") environment)}
              exec ${python}/bin/python3 ${live ./sky.py} "$@"
            '';
          in
          lib.mkIf (loc != null) {
            packages = [ sky ];

            systemd.services.sky = {
              description = "Live sky background (companion of the Noctalia sky plugin)";
              partOf = [ "graphical-session.target" ];
              after = [ "noctalia.service" ];
              wantedBy = [ "graphical-session.target" ];
              serviceConfig = {
                ExecStart = "${sky}/bin/sky";
                Restart = "always";
                RestartSec = 10;
                Nice = 10;
              };
            };
          };
      }
    )
  ];
}
