{
  den.aspects.sync.nixos = {
    services.syncthing = {
      enable = true;
      openDefaultPorts = true;
      group = "users";
      user = "delorianec";

      dataDir = "/home/delorianec/documents";
      configDir = "/home/delorianec/.config/syncthing";
    };
  };
}
