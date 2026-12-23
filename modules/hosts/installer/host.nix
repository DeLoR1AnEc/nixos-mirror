{ __findFile, ... }:
{
  # Install ISO: `just build`, then `just flash <drive>`. Boot it and run `nu /etc/install`.
  # A den host like the others, so it shares the nixpkgs pin, nix settings, shell and CLI tools.
  den.hosts.x86_64-linux.installer = { };

  den.aspects.installer = {
    # den.default parts that make no sense on live media.
    excludes = [
      <boot> # the ISO has its own bootloader
      <secrets> # no host key on a live system
      <networking/ssh> # keys-only sshd would lock you out; the ISO's own sshd is used instead
      <locales> # fonts would bloat the image
    ];

    nixos =
      {
        lib,
        pkgs,
        modulesPath,
        ...
      }:
      {
        imports = [ "${modulesPath}/installer/cd-dvd/installation-cd-minimal.nix" ];

        environment.systemPackages = with pkgs; [
          sbctl
          age
          disko
          nixos-facter
          e2fsprogs
        ];

        # All hosts are btrfs; ZFS only bloats the ISO.
        boot.supportedFilesystems.zfs = lib.mkForce false;

        # NetworkManager (from <networking>) instead of the ISO's bare wpa_supplicant; use `nmtui`.
        networking.wireless.enable = lib.mkForce false;

        services.openssh.enable = true;
        programs.ssh.startAgent = true;

        services.getty.autologinUser = lib.mkForce "root";
        environment.loginShellInit = ''
          if [ "$(tty)" = "/dev/tty1" ]; then
          echo ""
          echo " ______________________      "
          echo "< Run: nu /etc/install >     "
          echo " ----------------------      "
          echo "        \   ^__^             "
          echo "         \  (oo)\_______     "
          echo "            (__)\       )\/\ "
          echo "                ||----w |    "
          echo "                ||     ||    "
          echo ""
          fi
        '';

        environment.etc."install".source = ./install.nu;
        image.baseName = lib.mkForce "installer";
      };
  };
}
