{
  # Syncthing runs as a system service owned by one user. Included on a host, it's
  # evaluated per user on that host, so it only makes sense on single-user hosts.
  den.aspects.sync.includes = [
    (
      { user, ... }:
      {
        nixos =
          { config, ... }:
          let
            home = config.users.users.${user.userName}.home;
          in
          {
            services.syncthing = {
              enable = true;
              openDefaultPorts = true;
              user = user.userName;
              group = "users";
              dataDir = "${home}/documents";
              configDir = "${home}/.config/syncthing";
            };
          };
      }
    )
  ];
}
