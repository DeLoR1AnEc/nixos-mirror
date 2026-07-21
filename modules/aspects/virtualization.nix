{
  den.aspects.virtualization.nixos = {
    virtualization.docker = {
      enable = true;
      storageDriver = "btrfs";
    };
  };
}
