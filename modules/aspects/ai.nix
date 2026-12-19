{ lib, ... }:
{
  den.aspects.ai.nixos =
    { pkgs, ... }:
    let
      model = pkgs.fetchurl {
        url = "https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/resolve/main/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf";
        hash = "sha256-+tw+X41Cv36JSnhbBQguR9ruTfJmgDiYF+IJMFbwiK0=";
      };

      # `qwen-local` = qwen-code pre-pointed at the local llama-server
      qwen-local = pkgs.writeShellApplication {
        name = "qwen-local";
        runtimeInputs = [ pkgs.qwen-code ];
        text = ''
          export OPENAI_API_KEY=local
          export OPENAI_BASE_URL=http://127.0.0.1:8080/v1
          export OPENAI_MODEL=qwen3-coder-30b
          exec qwen "$@"
        '';
      };
    in
    {
      environment.systemPackages = [
        pkgs.qwen-code
        qwen-local
        pkgs.nodejs # needed by `npx mcp-searxng`; must be Node 22+
        # free the GPU/RAM before gaming, and bring it back after
        (pkgs.writeShellScriptBin "ai-off" "sudo systemctl stop llama-cpp")
        (pkgs.writeShellScriptBin "ai-on" "sudo systemctl start llama-cpp")
      ];

      # ---- LLM server (llama.cpp, Vulkan) ------------------------------
      services.llama-cpp = {
        enable = true;
        package = pkgs.llama-cpp-vulkan; # or llama-cpp-rocm
        host = "127.0.0.1";
        port = 8080;
        settings = {
          model = "${model}";
          ctx-size = 32768;
          # no n-gpu-layers / n-cpu-moe: llama.cpp auto-fits experts to free VRAM.
          # To pin manually instead: n-gpu-layers = 99; n-cpu-moe = 26;
          flash-attn = "on";
          cache-type-k = "q8_0";
          cache-type-v = "q8_0";
          jinja = true;
          temp = 0.7;
          top-p = 0.8;
          top-k = 20;
          repeat-penalty = 1.05;
        };
      };

      systemd.services.llama-cpp.serviceConfig.SupplementaryGroups = [
        "render"
        "video"
      ];

      # Uncomment to NOT start the LLM at boot (start it with `ai-on`):
      systemd.services.llama-cpp.wantedBy = lib.mkForce [ ];

      # ---- Web search (SearXNG + MCP) -----------------------------------
      # Create the secret once:
      #   "SEARX_SECRET_KEY=" + (openssl rand -hex 32) | save --force /tmp/searx.env
      #   sudo mv /tmp/searx.env /var/lib/searx.env; sudo chmod 600 /var/lib/searx.env
      services.searx = {
        enable = true;
        environmentFile = "/var/lib/searx.env";
        settings = {
          server = {
            port = 8888; # 8080 is taken by llama-server
            bind_address = "127.0.0.1";
            secret_key = "@SEARX_SECRET_KEY@";
          };
          search.formats = [
            "html"
            "json" # required by mcp-searxng
          ];
        };
      };

      # System-wide Qwen Code settings: registers the MCP search server
      environment.etc."qwen-code/settings.json".text = builtins.toJSON {
        mcpServers.searxng = {
          command = "npx";
          args = [
            "-y"
            "mcp-searxng"
          ];
          env.SEARXNG_URL = "http://127.0.0.1:8888";
        };
      };
    };
}
