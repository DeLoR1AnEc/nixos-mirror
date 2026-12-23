{
  den.aspects.apps.nixos =
    { pkgs, ... }:
    {
      environment.systemPackages = with pkgs; [
        # Core
        just
        gnumake
        nushell
        python3
        zellij
        gum

        # System Monitoring
        fastfetch
        procs
        btop-rocm
        lurk

        # Archives
        zip
        xz
        zstd
        unzipNLS
        p7zip
        ouch
        rar

        # Text
        gnugrep
        gawk
        gnutar
        gnused
        sad
        choose

        jq
        yq
        jc

        # Files
        fzf
        fd
        findup
        (ripgrep.override { withPCRE2 = true; })

        edir

        # Disk
        duf
        dust
        gdu
        ncdu

        # Networking
        gping
        doggo
        wget
        curl
        curlie
        httpie
        aria2
        nmap
        ipcalc
        tcpdump
        whois
        traceroute

        # Misc
        file
        which
        tree
        tealdeer
        eva
        glow
        hexyl
        imagemagick
        pavucontrol
        progress
        try
        psutils
        psmisc
        pciutils
        kew
        pv

        # Temp
        fuzzel
        vesktop
        obsidian
        en-croissant
        samrewritten
        docker
        slurp
        wtype
        zed-editor
        jdk21
        typst
        aseprite
        blockbench
        jetbrains.idea
        sunshine
        freecad
        kicad
        ltspice
        cargo
        (import ../_pkgs/simulide.nix {
          inherit (pkgs)
            lib
            stdenv
            fetchbzr
            fetchFromGitHub
            libsForQt5
            ;
          versionNum = "2.1.0";
        })

        # LibreOffice
        libreoffice-qt
        hunspell
        hunspellDicts.en_US
        hunspellDicts.pl_PL
        hyphenDicts.en_US
        hyphenDicts.pl_PL
      ];

      security.rtkit.enable = true;
      services.upower.enable = true;
    };
}
