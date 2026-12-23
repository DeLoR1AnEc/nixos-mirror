{ inputs, ... }:
{
  # Noctalia's greetd login screen: <noctalia/greeter>
  # Separate from the shell so a host can pair the shell with another greeter.
  den.aspects.noctalia._.greeter.nixos = {
    imports = [ inputs.noctalia-greeter.nixosModules.default ];

    services.displayManager.noctalia-greeter = {
      enable = true;
      # Fully declarative: /var/lib/noctalia-greeter/greeter.toml is replaced on activation.
      settings = ./greeter.toml;
    };

    # Unlock the GNOME Keyring with the password typed at the greeter.
    security.pam.services.greetd.enableGnomeKeyring = true;
  };
}
