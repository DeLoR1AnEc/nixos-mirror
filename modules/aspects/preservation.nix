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
