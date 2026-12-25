{ inputs, ... }:
{
  # Root is a tmpfs: everything not listed here (or on /nix, /home, /persistent) is wiped on boot.
  den.aspects.preservation.nixos = {
    imports = [ inputs.preservation.nixosModules.default ];

    preservation.enable = true;

    # machine-id is bind-mounted from /persistent, so systemd mustn't try to commit it.
    systemd.suppressedSystemUnits = [ "systemd-machine-id-commit.service" ];

    fileSystems."/persistent".neededForBoot = true;
    preservation.preserveAt."/persistent" = {
      directories = [
        "/config"

        "/etc/ssh"
        "/etc/secureboot"
        "/etc/NetworkManager/system-connections"
        "/etc/nix/inputs"

        "/var/log"
        "/var/lib/nixos"
        "/var/lib/systemd"
        {
          directory = "/var/lib/private";
          mode = "0700";
        }
        "/var/lib/bluetooth"
        "/var/lib/docker"
        "/var/lib/cups" # configured printers
        "/var/lib/AccountsService" # user icons / session choice (greeter)
        "/var/lib/power-profiles-daemon" # last chosen power profile
        {
          # the sky's last frame: lock and login screen wallpaper (<sky>)
          directory = "/var/lib/sky";
          group = "users";
          mode = "0775";
        }
        {
          # remembered user, appearance synced from Noctalia
          directory = "/var/lib/noctalia-greeter";
          user = "greeter";
          group = "greeter";
          mode = "0750";
        }
        {
          # display colour profile assignments
          directory = "/var/lib/colord";
          user = "colord";
          group = "colord";
        }
        "/var/NetworkManager"
        "/var/tailscale"
        "/var/lib/tailscale"
        "/var/db/sudo/lectured"
      ];
      files = [
        {
          file = "/etc/machine-id";
          inInitrd = true;
        }
        "/var/lib/sops-age-keys"
      ];
    };
  };
}
