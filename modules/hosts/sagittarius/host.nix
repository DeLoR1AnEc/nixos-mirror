{ inputs, __findFile, ... }:
{
  # Host entity: who is on it, plus facts aspects can read.
  den.hosts.x86_64-linux.sagittarius = {
    users.delorianec = { };

    # Umbriel [output.<name>] settings; `umbriel outputs` lists names and modes.
    outputs."HDMI-A-2" = {
      mode = "1920x1080@60";
      position = [ 0 0 ];
      scale = 1.0;
    };

    # City centre, for <sky>.
    location = {
      name = "Lublin";
      latitude = 51.25;
      longitude = 22.57;
    };
  };

  # Host aspect: what the machine is and does.
  den.aspects.sagittarius = {
    includes = [
      <presets/desktop>
      <gaming>
      <ai>
      <art>
      <engineering>
      <virtualisation/wolf>
      <sky>
    ];

    nixos = {
      imports = [
        inputs.disko.nixosModules.default
        ./_disko.nix
      ];

      hardware.facter.reportPath = ./facter.json;

      fileSystems."/log".neededForBoot = true;

      # Wolf's state lives on the games disk.
      fileSystems."/etc/wolf" = {
        device = "/games/wolf";
        fsType = "none";
        options = [ "bind" ];
      };
    };
  };
}
