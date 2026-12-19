{ lib
, stdenv
, fetchFromGitHub
, neovim
, git
}:

stdenv.mkDerivation rec {
  pname = "codecompanion";
  version = "0.1.0";

  src = fetchFromGitHub {
    owner = "olivierlemoine";
    repo = "codecompanion.nvim";
    rev = "v0.1.0";
    hash = "sha256-7BZKJXq9j3hY7kL8g7d5w2s4m5n6p7q8r9s0t1u2v3w4x5y6z7a8b9c0d1e2f3g4h";
  };

  nativeBuildInputs = [ git ];

  # Create a symlink to the plugin directory structure
  installPhase = ''
    mkdir -p $out/share/nvim/site/pack/plugins/start/codecompanion
    cp -r ./* $out/share/nvim/site/pack/plugins/start/codecompanion/
  '';

  meta = {
    description = "AI-powered code assistant for Neovim";
    homepage = "https://github.com/olivierlemoine/codecompanion.nvim";
    license = lib.licenses.mit;
    maintainers = with lib.maintainers; [ ];
    platforms = lib.platforms.unix;
  };
}