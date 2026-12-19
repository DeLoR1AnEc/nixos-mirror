{
  den.aspects.networking = {
    nixos = {
      networking = {
        networkmanager.enable = true;
        nftables.enable = true;
        wireguard.enable = true;
        firewall.trustedInterfaces = [ "tailscale0" ];
        firewall.allowedTCPPorts = [
          25565 47621
        ];
        firewall.allowedUDPPorts = [
          47621
        ];
      };
      services.tailscale.enable = true;
    };

    _.ssh.nixos = {
      environment.enableAllTerminfo = true;
      programs.ssh.extraConfig = ''
        Host *
          IdentityFile ~/.ssh/host
      '';
      services.openssh = {
        enable = true;
        settings = {
          X11Forwarding = true;
          PermitRootLogin = "prohibit-password";
          PasswordAuthentication = false;
        };
        openFirewall = true;
      };
    };

    _.dns.nixos = {
      networking.networkmanager.dns = "systemd-resolved";

      services.resolved = {
        enable = true;
        settings.Resolve = {
          DNS = [
            "9.9.9.9#dns.quad9.net"
            "149.112.112.112#dns.quad9.net"
            "2620:fe::fe#dns.quad9.net"
            "2620:fe::9#dns.quad9.net"
          ];
          Domains = [ "~." ];
          DNSOverTLS = "true";
          DNSSEC = "true";
        };
      };
    };
  };
}
