{ inputs, lib, ... }:
let
  secretsFile = ./secrets.yaml;
  hasSecrets = builtins.pathExists secretsFile;
in
{
  # sops-nix: secrets live encrypted in ./secrets.yaml, recipients are listed in /.sops.yaml.
  #
  # Declare a secret in any aspect:
  #   nixos.sops.secrets."wifi/home" = { };                       # → /run/secrets/wifi/home (root)
  #   nixos.sops.secrets.github-token.owner = "delorianec";       # readable by a user
  # and reference it as `config.sops.secrets.<name>.path`.
  den.aspects.secrets = {
    nixos =
      { config, pkgs, ... }:
      {
        imports = [ inputs.sops-nix.nixosModules.default ];

        environment.systemPackages = with pkgs; [
          sops
          age
        ];

        sops = {
          # Until the first `sops modules/aspects/secrets/secrets.yaml`, there's no file and no secrets.
          defaultSopsFile = lib.mkIf hasSecrets secretsFile;
          defaultSopsFormat = "yaml";

          # This host's own key, created on first activation (or by the installer).
          # Public key for /.sops.yaml: sudo age-keygen -y /var/lib/sops-age-keys
          # With a tmpfs root, read it straight from /persistent: user passwords are decrypted
          # before preservation's bind mounts are guaranteed to exist.
          age = {
            keyFile =
              if config.preservation.enable or false then
                "/persistent/var/lib/sops-age-keys"
              else
                "/var/lib/sops-age-keys";
            generateKey = true;
            sshKeyPaths = [ ];
          };
          gnupg.sshKeyPaths = [ ];
        };
      };

    # Login passwords: users marked `secretPassword` in users.nix read their hash from
    # `passwords/<user>` in secrets.yaml (make one with `mkpasswd`).
    includes = [
      (
        { host, ... }:
        {
          nixos =
            { config, ... }:
            let
              users = lib.filter (u: u.secretPassword or false) (lib.attrValues host.users);
              key = u: "passwords/${u.userName}";
            in
            lib.mkIf hasSecrets {
              sops.secrets = lib.listToAttrs (map (u: lib.nameValuePair (key u) { neededForUsers = true; }) users);
              users.users = lib.listToAttrs (
                map (
                  u: lib.nameValuePair u.userName { hashedPasswordFile = config.sops.secrets.${key u}.path; }
                ) users
              );
            };
        }
      )
    ];
  };
}
