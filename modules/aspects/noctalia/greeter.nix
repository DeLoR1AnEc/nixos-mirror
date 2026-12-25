{ inputs, ... }:
{
  # Noctalia's greetd login screen: <noctalia/greeter>
  # Separate from the shell so a host can pair the shell with another greeter.
  den.aspects.noctalia._.greeter.nixos =
    { pkgs, ... }:
    {
      imports = [ inputs.noctalia-greeter.nixosModules.default ];

      services.displayManager.noctalia-greeter = {
        enable = true;
        # Fully declarative: /var/lib/noctalia-greeter/greeter.toml is replaced on activation.
        # ./greeter.toml (defaults) + the rice's palette as [appearance.palette].
        settings = pkgs.runCommand "greeter.toml" { nativeBuildInputs = [ pkgs.python3 ]; } ''
          cat ${./greeter.toml} > $out
          python3 -B ${../palette/palette.py} greeter ${../palette/palette.toml} >> $out
        '';
      };

      # Unlock the GNOME Keyring with the password typed at the greeter.
      security.pam.services.greetd.enableGnomeKeyring = true;
    };
}
