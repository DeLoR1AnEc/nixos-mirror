# All users live here. Add one by adding an entry to `users`.
# Hosts still choose who logs in: `den.hosts.<system>.<host>.users.<name> = { };`
{ den, lib, ... }:
let
  users = {
    delorianec = {
      admin = true;
      classes = [
        "user"
        "hjem"
      ];

      # Login password hash comes from `passwords/delorianec` in secrets.yaml.
      secretPassword = true;

      groups = [
        "docker"
        "scanner"
      ];

      # Personal aspects (rice, dotfiles, ...) for this user only.
      includes = [ ];
    };
  };

  mkUser = name: u: {
    # Shared user settings, the same on every host that lists this user.
    users.${name} = {
      classes = u.classes or [ "user" ];
      secretPassword = u.secretPassword or false;
    };

    aspects.${name} = {
      includes = [
        den.batteries.define-user
      ]
      ++ lib.optional (u.admin or false) den.batteries.primary-user
      ++ (u.includes or [ ]);

      # `user` class = users.users.<name> on each host.
      user.extraGroups = u.groups or [ ];
    };
  };
in
{
  den = lib.mkMerge (lib.mapAttrsToList mkUser users);
}
