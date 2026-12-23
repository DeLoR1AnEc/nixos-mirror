{
  lib,
  stdenv,
  fetchbzr,
  fetchFromGitHub,
  libsForQt5,
  versionNum ? "1.1.0",
}:

let
  versionInfo = {
    "0.4.15" = rec {
      release = "SR10";
      rev = "291";
      src = fetchbzr {
        # the branch name does not mach the version for some reason
        url = "https://code.launchpad.net/~arcachofo/simulide/simulide_0.4.14";
        sha256 = "sha256-BBoZr/S2pif0Jft5wrem8y00dXl08jq3kFiIUtOr3LM=";
        inherit rev;
      };
    };
    "1.0.0" = rec {
      release = "SR2";
      rev = "1449";
      src = fetchbzr {
        url = "https://code.launchpad.net/~arcachofo/simulide/1.0.0";
        sha256 = "sha256-rJWZvnjVzaKXU2ktbde1w8LSNvu0jWkDIk4dq2l7t5g=";
        inherit rev;
      };
    };
    "1.1.0" = rec {
      release = "SR2";
      rev = "28965e3bd6dd118598db1f5639ce1cf2e3c56e36";
      src = fetchFromGitHub {
        owner = "Arcachofo";
        repo = "SimuliDE_110";
        inherit rev;
        hash = "sha256-Ec72OE4xBlanFFzrrGu0lTY2BEVu7slc1+ZDFr8lUT8=";
      };
    };
    "1.2.0" = rec {
      release = "RC1";
      rev = "da3a925491fab9fa2a8633d18e45f8e1b576c9d2";
      src = fetchFromGitHub {
        owner = "Arcachofo";
        repo = "SimulIDE-dev";
        hash = "sha256-6Gh0efBizDK1rUNkyU+/ysj7QwkAs3kTA1mQZYFb/pI=";
        inherit rev;
      };
    };
    # Development branch (the 1.2.0 line was renamed to 2.x upstream).
    # Upstream has no git tags, so this is pinned to a commit.
    "2.1.0" = rec {
      release = "RC1";
      rev = "2d3e020cc5bd0be90fe4b2ba0d519f86ebcabc49";
      src = fetchFromGitHub {
        owner = "Arcachofo";
        repo = "SimulIDE-dev";
        hash = "sha256-QxUzjMXj5nzK6v81LbxdurJ/05b8oimkHuXljsXo52M=";
        inherit rev;
      };
    };
  };
in

let
  inherit (versionInfo.${versionNum} or (throw "Unsupported versionNum")) release rev src;

  iconPath =
    if lib.versionOlder versionNum "1.0.0" then
      "resources/icons/hicolor/256x256/simulide.png" # upstream had a messed up icon path in this release
    else
      "resources/icons/simulide.png";

  release' = lib.optionalString (lib.versionOlder versionNum "1.2.0") "-" + release;

  # 2.x moved its data files into the executable (Qt resources) and moved the
  # MCU support into separate plugins, so the install layout is different.
  isV2 = lib.versionAtLeast versionNum "2.0.0";
in

stdenv.mkDerivation {
  pname = "simulide";
  version = "${versionNum}-${release}";
  inherit src;

  patches = lib.optionals (versionNum == "1.0.0") [
    # a static field was declared as protected but was accessed
    # from a place where it would have had to be public
    # this is only an error when using clang, gcc is more lenient
    ./clang-fix-protected-field.patch
  ];

  postPatch = ''
    sed -i resources/simulide.desktop \
      -e "s|^Exec=.*$|Exec=simulide|" \
      -e "s|^Icon=.*$|Icon=simulide|"

    # Note: older versions don't have REV_NO
    # Note: the project file hardcodes a homebrew gcc compiler when using darwin
    #       which we don't want, so we just delete the relevant lines
    ${
      if isV2 then
        ''
          # In 2.x REV_NO and BUILD_DATE are indented (inside an if/else), and
          # QMAKE_CC/QMAKE_CXX also appear in other lines (a `contains()` scope
          # opener and QMAKE_CXXFLAGS), so only delete the plain assignments.
          sed -i SimulIDE.pr* \
            -e "s|^VERSION = .*$|VERSION = ${versionNum}|" \
            -e "s|^RELEASE = .*$|RELEASE = ${release'}|" \
            -e "s|^\([[:space:]]*\)REV_NO = .*$|\1REV_NO = ${rev}|" \
            -e "s|^\([[:space:]]*\)BUILD_DATE = .*$|\1BUILD_DATE = ??????|" \
            -e "/^[[:space:]]*QMAKE_\(CC\|CXX\|LINK\)[[:space:]]*=/d"
        ''
      else
        ''
          sed -i SimulIDE.pr* \
            -e "s|^VERSION = .*$|VERSION = ${versionNum}|" \
            -e "s|^RELEASE = .*$|RELEASE = ${release'}|" \
            -e "s|^REV_NO = .*$|REV_NO = ${rev}|" \
            -e "s|^BUILD_DATE = .*$|BUILD_DATE = ??????|" \
            -e "/QMAKE_CC/d" \
            -e "/QMAKE_CXX/d" \
            -e "/QMAKE_LINK/d"
        ''
    }

    ${lib.optionalString (lib.versionOlder versionNum "1.0.0") ''
      # GCC 13 needs the <cstdint> header explicitly included
      sed -i src/gpsim/value.h -e '1i #include <cstdint>'
      sed -i src/gpsim/modules/watchdog.h -e '1i #include <cstdint>'
    ''}
  '';

  preConfigure = ''
    cd build_XX
  '';

  nativeBuildInputs = [
    libsForQt5.qmake
    libsForQt5.wrapQtAppsHook
  ];

  buildInputs = [
    libsForQt5.qtserialport
    libsForQt5.qtmultimedia
    libsForQt5.qttools
  ]
  ++ lib.optionals (lib.versionOlder versionNum "1.1.0") [
    libsForQt5.qtscript
  ]
  ++ lib.optionals isV2 [
    libsForQt5.qtsvg
  ];

  installPhase = ''
    runHook preInstall

    ${lib.optionalString stdenv.hostPlatform.isLinux ''
      install -Dm644 ../resources/simulide.desktop $out/share/applications/simulide.desktop
      install -Dm644 ../${iconPath} $out/share/icons/hicolor/256x256/apps/simulide.png
    ''}
    ${lib.optionalString (isV2 && stdenv.hostPlatform.isLinux) ''
      install -Dm644 ../resources/simulide-mime.xml $out/share/mime/packages/simulide.xml
    ''}

    pushd executables/SimulIDE_*
    ${
      if stdenv.hostPlatform.isDarwin then
        ''
          mkdir -p $out/Applications
          cp -r simulide.app $out/Applications
        ''
      else if lib.versionOlder versionNum "1.0.0" then
        ''
          mkdir -p $out/share/simulide $out/bin
          cp -r share/simulide/* $out/share/simulide
          cp bin/simulide $out/bin/simulide
        ''
      else if isV2 then
        ''
          # data files are embedded in the executable
          install -Dm755 simulide $out/bin/simulide
        ''
      else
        ''
          mkdir -p $out/share/simulide $out/bin
          cp -r data examples $out/share/simulide
          cp simulide $out/bin/simulide
        ''
    }
    popd

    runHook postInstall
  '';

  # on darwin there are some binaries in the examples directory which
  # accidentally get wrapped by wrapQtAppsHook so we do the wrapping manually instead
  dontWrapQtApps = stdenv.hostPlatform.isDarwin;

  postFixup = lib.optionalString stdenv.hostPlatform.isDarwin ''
    mkdir -p $out/bin
    wrapQtApp $out/Applications/simulide.app/Contents/MacOs/simulide
    ln -s $out/Applications/simulide.app/Contents/MacOs/simulide $out/bin/simulide
  '';

  meta = {
    description = "Simple real time electronic circuit simulator";
    longDescription = ''
      SimulIDE is a simple real time electronic circuit simulator, intended for hobbyist or students
      to learn and experiment with analog and digital electronic circuits and microcontrollers.
      It supports PIC, AVR, Arduino and other MCUs and MPUs.
    '';
    homepage = "https://simulide.com/";
    license =
      if lib.versionAtLeast versionNum "1.1.0" then lib.licenses.agpl3Only else lib.licenses.gpl3Only;
    mainProgram = "simulide";
    maintainers = with lib.maintainers; [
      carloscraveiro
      tomasajt
    ];
    platforms = [
      "x86_64-linux"
    ];
  };
}
