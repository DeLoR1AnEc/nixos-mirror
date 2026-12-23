{
  den.aspects.ai.nixos =
    { pkgs, ... }:
    {
      # Claude subscription: `claude auth login`, then /connect -> Claude Agent
      environment.systemPackages = with pkgs; [
        opencode
        claude-code
        nodejs
      ];

      # System-wide OpenCode config; values here override user and project configs.
      environment.etc."opencode/opencode.json".text = builtins.toJSON {
        "$schema" = "https://opencode.ai/config.json";
        websearch.provider = "claude-agent";
        # NixOS / Home Manager / nix-darwin packages and options lookup
        mcp.nixos = {
          type = "local";
          command = [ "${pkgs.mcp-nixos}/bin/mcp-nixos" ];
          enabled = true;
        };
      };
    };
}
