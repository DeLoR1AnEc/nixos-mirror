{ inputs, lib, ... }:
{
  den.aspects.boot = {
    nixos = {
      boot.loader.systemd-boot = {
        enable = true;
        configurationLimit = 5;
        consoleMode = "max";
      };

      boot.loader.timeout = lib.mkDefault 8;
      boot.loader.efi.canTouchEfiVariables = true;
      boot.supportedFilesystems = [ "ntfs" ];

      boot.kernelModules = [
        "uinput"
        "uhid"
      ];

      services.udev.extraRules = ''
        KERNEL=="uinput", SUBSYSTEM=="misc", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput", TAG+="uaccess"
        KERNEL=="uhid", GROUP="input", MODE="0660", TAG+="uaccess"
      '';
    };

    _ = {
      secure.nixos = {
        imports = [ inputs.lanzaboote.nixosModules.lanzaboote ];

        boot = {
          loader.systemd-boot.enable = lib.mkForce false;

          lanzaboote.enable = true;
          lanzaboote.pkiBundle = "/etc/secureboot";
        };
      };

      # <boot/menu>: tools for other boot managers and signing (dual boot, manual EFI work).
      menu.nixos =
        { pkgs, ... }:
        {
          environment.systemPackages = with pkgs; [
            refind
            efibootmgr
            sbsigntool
          ];
        };
    };
  };
}
