{
  den.aspects.virtualisation.nixos = {
    virtualisation.docker = {
      enable = true;
      storageDriver = "btrfs";
    };
  };
}
