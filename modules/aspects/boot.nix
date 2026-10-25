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

      boot.kernelModules = [ "uinput" "uhid" ];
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

      greeter.nixos =
        { pkgs, ... }:
        {
          #imports = [ inputs.sysc-greet.nixosModules.default ];
          #
          #services.sysc-greet.enable = true;
          #services.sysc-greet.compositor = "niri";
          services.greetd = {
            enable = true;
            settings.default_session = {
              command = "${pkgs.tuigreet}/bin/tuigreet --time --remember --cmd niri-session";
              user = "greeter";
            };
          };
        };


      menu.nixos =
        { pkgs, ...}:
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
