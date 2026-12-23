{
  den.aspects.virtualisation = {
    nixos.virtualisation = {
      docker.enable = true;
      oci-containers.backend = "docker";
    };

    # <virtualisation/wolf>: Games on Whales streaming server. Started by hand, not at boot.
    # Machine-specific (IP, MAC, /etc/wolf state), so include it on the host that runs it.
    _.wolf.nixos.virtualisation.oci-containers.containers.wolf = {
      image = "ghcr.io/games-on-whales/wolf:stable";
      autoStart = false;
      environment = {
        XDG_RUNTIME_DIR = "/tmp/sockets";
        HOST_APPS_STATE_FOLDER = "/etc/wolf";
        WOLF_INTERNAL_IP = "100.91.218.29";
        WOLF_INTERNAL_MAC = "4c:b0:4a:76:6d:71";
      };
      volumes = [
        "/etc/wolf/:/etc/wolf:rw"
        "/tmp/sockets:/tmp/sockets:rw"
        "/var/run/docker.sock:/var/run/docker.sock:rw"
        "/dev/:/dev/:rw"
        "/run/udev:/run/udev:rw"
      ];
      extraOptions = [
        "--network=host"
        "--device-cgroup-rule=c 13:* rmw"
        "--device=/dev/dri"
        "--device=/dev/uinput"
        "--device=/dev/uhid"
      ];
    };
  };
}
