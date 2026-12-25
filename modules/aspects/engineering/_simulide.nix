# SimulIDE 2.1.0 RC1, the dev line (not in nixpkgs at this version). Adapted from nixpkgs' simulide.
{
  lib,
  stdenv,
  fetchFromGitHub,
  libsForQt5,
}:

let
  version = "2.1.0";
  release = "RC1";
  # Upstream has no git tags, so this is pinned to a commit.
  rev = "2d3e020cc5bd0be90fe4b2ba0d519f86ebcabc49";
in

stdenv.mkDerivation {
  pname = "simulide";
  version = "${version}-${release}";

  src = fetchFromGitHub {
    owner = "Arcachofo";
    repo = "SimulIDE-dev";
    inherit rev;
    hash = "sha256-QxUzjMXj5nzK6v81LbxdurJ/05b8oimkHuXljsXo52M=";
  };

  # REV_NO and BUILD_DATE are indented (inside an if/else), and QMAKE_CC/QMAKE_CXX also appear in
  # other lines (a `contains()` scope opener and QMAKE_CXXFLAGS), so only the plain assignments go.
  postPatch = ''
    sed -i resources/simulide.desktop \
      -e "s|^Exec=.*$|Exec=simulide|" \
      -e "s|^Icon=.*$|Icon=simulide|"

    sed -i SimulIDE.pr* \
      -e "s|^VERSION = .*$|VERSION = ${version}|" \
      -e "s|^RELEASE = .*$|RELEASE = ${release}|" \
      -e "s|^\([[:space:]]*\)REV_NO = .*$|\1REV_NO = ${rev}|" \
      -e "s|^\([[:space:]]*\)BUILD_DATE = .*$|\1BUILD_DATE = ??????|" \
      -e "/^[[:space:]]*QMAKE_\(CC\|CXX\|LINK\)[[:space:]]*=/d"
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
    libsForQt5.qtsvg
  ];

  # Data files are embedded in the executable (Qt resources).
  installPhase = ''
    runHook preInstall

    install -Dm644 ../resources/simulide.desktop $out/share/applications/simulide.desktop
    install -Dm644 ../resources/icons/simulide.png $out/share/icons/hicolor/256x256/apps/simulide.png
    install -Dm644 ../resources/simulide-mime.xml $out/share/mime/packages/simulide.xml
    install -Dm755 executables/SimulIDE_*/simulide $out/bin/simulide

    runHook postInstall
  '';

  meta = {
    description = "Simple real time electronic circuit simulator";
    homepage = "https://simulide.com/";
    license = lib.licenses.agpl3Only;
    mainProgram = "simulide";
    platforms = [ "x86_64-linux" ];
  };
}
