{ inputs, den, lib, ... }:
{
  _module.args.__findFile = den.lib.__findFile;

  imports = [ inputs.den.flakeModule ];

  # `live ./file` → the same file in the /config checkout instead of the store, as a string.
  # hjem then links straight to it, so programs that hot-reload pick up edits without a rebuild.
  _module.args.live =
    path:
    let
      root = toString inputs.self;
      p = toString path;
    in
    if lib.hasPrefix root p then
      "/config" + lib.removePrefix root p
    else
      throw "live: ${p} is not inside the flake source";

  # Use the post-2027 behaviour now: user `nixos` content stays with the user.
  # Delete this line once den releases the version that removes the flag.
  den.migrations.user-host-content.acknowledged = true;

  # ── Hosts ──────────────────────────────────────────────
  # Facts about the machine, read by aspects as `host.<name>`.
  den.schema.host.options = {
    outputs = lib.mkOption {
      type = lib.types.attrsOf (lib.types.attrsOf lib.types.anything);
      default = { };
      description = "Umbriel [output.<name>] settings keyed by connector (see `umbriel outputs`).";
    };
    isLaptop = lib.mkEnableOption "laptop-specific config";
    location = lib.mkOption {
      type = lib.types.nullOr (
        lib.types.submodule {
          options = {
            name = lib.mkOption { type = lib.types.str; };
            latitude = lib.mkOption { type = lib.types.float; };
            longitude = lib.mkOption { type = lib.types.float; };
          };
        }
      );
      default = null;
      description = "City-level location (the sky wallpaper's sky and weather). Keep it coarse.";
    };
  };

  # Host-only things go here, not in den.default (which also runs per user).
  den.schema.host.includes = [ den.batteries.hostname ];

  # ── Users ──────────────────────────────────────────────
  # Every user gets the hjem/user halves of whatever their host includes.
  den.schema.user.includes = [ den.batteries.host-aspects ];
}
