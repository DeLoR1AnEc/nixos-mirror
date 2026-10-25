{ ... }:
{
  # The aspect: one concern, expressed in the nixos class.
  den.aspects.translate.nixos = { pkgs, ... }: {
    nixpkgs.overlays = [
      (final: _prev: {
        ocr-translate = final.callPackage ./_pkgs/ocr_translate.nix { };
      })
    ];

    systemd.services.ocr-translate = {
      wantedBy = [ "multi-user.target" ];
      environment = {
        HOME = "/var/lib/ocr-translate";
        OCT_BASE_DIR = "/var/lib/ocr-translate";
        OCT_DJANGO_PORT = "4000";
        HF_HOME = "/var/lib/ocr-translate/models/huggingface";
        TRANSFORMERS_CACHE = "/var/lib/ocr-translate/models/huggingface";
      };
      serviceConfig = {
        ExecStart = "${pkgs.ocr-translate}/bin/ocr-translate-server";
        DynamicUser = true;
        StateDirectory = "ocr-translate";
      };
    };
  };
}
