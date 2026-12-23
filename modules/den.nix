{ inputs, den, lib, ... }:
{
  _module.args.__findFile = den.lib.__findFile;

  imports = [ inputs.den.flakeModule ];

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
  };

  # Host-only things go here, not in den.default (which also runs per user).
  den.schema.host.includes = [ den.batteries.hostname ];

  # ── Users ──────────────────────────────────────────────
  # Every user gets the maid/hjem halves of whatever their host includes.
  den.schema.user.includes = [ den.batteries.host-aspects ];
}
