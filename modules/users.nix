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
      # Fallback while secrets.yaml doesn't exist yet. Delete once the secret is in place.
      hashedPassword = "$7$GU..../....442VWlj2O0QtUH32KxX51/$W/2FfevRD35BB6bJ182ctnVfYWJiboTBGGQiNVbFxK7";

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
      user =
        { osConfig, ... }:
        {
          # Only when the sops secret isn't active (see aspects/secrets).
          initialHashedPassword =
            if u ? hashedPassword && osConfig.users.users.${name}.hashedPasswordFile == null then
              u.hashedPassword
            else
              null;
          extraGroups = u.groups or [ ];
        };
    };
  };
in
{
  den = lib.mkMerge (lib.mapAttrsToList mkUser users);
}
