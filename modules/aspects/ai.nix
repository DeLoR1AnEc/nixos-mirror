{
  den.aspects.ai.nixos =
  { pkgs, lib, ... }:
  let
    model = pkgs.fetchurl {
      url = "https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/resolve/main/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf";
      hash = lib.fakeHash; # first build prints the real one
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
    environment.systemPackages = [ pkgs.qwen-code qwen-local ];

    services.llama-cpp = {
      enable = true;
      package = pkgs.llama-cpp-vulkan;   # or llama-cpp-rocm
      model = "${model}";
      host = "127.0.0.1";
      port = 8080;
      extraFlags = [
        "-c" "32768" "-ngl" "99" "--n-cpu-moe" "30"
        "--flash-attn" "on" "-ctk" "q8_0" "-ctv" "q8_0"
        "--jinja"
        "--temp" "0.7" "--top-p" "0.8" "--top-k" "20" "--repeat-penalty" "1.05"
      ];
    };

    systemd.services.llama-cpp.serviceConfig.SupplementaryGroups = [ "render" "video" ];
  };
