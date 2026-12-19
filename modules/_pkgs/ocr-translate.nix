{ lib
, python313
, fetchFromGitHub
, writeShellScriptBin
, stdenv
, zlib
, tesseract
, libGL
, glib
}:

let
  py = python313;

  # pip + build backends in ONE environment, so `--no-build-isolation` installs work
  pipEnv = py.withPackages (ps: with ps; [ pip setuptools wheel ]);
  pipShim = writeShellScriptBin "pip" ''
    exec ${pipEnv}/bin/python -m pip "$@"
  '';
in
py.pkgs.buildPythonApplication rec {
  pname = "ocr-translate";
  version = "0.7.4";
  pyproject = true;

  src = fetchFromGitHub {
    owner = "Crivella";
    repo = "ocr_translate";
    rev = "v${version}";
    hash = "sha256-M4PTcltruIi5E4Gtq07UkFvZXvxv8oZoZgghKcH8BM0=";
  };

  build-system = [ py.pkgs.flit-core ];

  dependencies = with py.pkgs; [
    django
    django-cors-headers
    numpy
    opencv4
    pillow
    rich
    setuptools
    wheel
    # no `pip` here, the shim below provides it
  ];

  pythonRelaxDeps = true;
  pythonRemoveDeps = [ "opencv-python-headless" ];

  doCheck = false;

  postInstall = ''
    install -Dm755 /dev/stdin $out/bin/ocr-translate-server <<'EOF'
    #!/usr/bin/env python3
    import os

    # keep everything out of $HOME unless the caller says otherwise
    state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    base = os.environ.setdefault("OCT_BASE_DIR", os.path.join(state, "ocr-translate"))
    os.environ.setdefault("HF_HOME", os.path.join(base, "models", "huggingface"))
    os.environ.setdefault("TRANSFORMERS_CACHE", os.environ["HF_HOME"])
    os.environ.setdefault("PIP_CACHE_DIR", os.path.join(base, "pip-cache"))

    from ocr_translate.scripts.run import main
    main()
    EOF
  '';

  makeWrapperArgs = [
    "--prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath [ stdenv.cc.cc.lib zlib libGL glib ]}"
    "--prefix PATH : ${lib.makeBinPath [ pipShim tesseract ]}"
  ];

  meta = {
    description = "Django backend for OCR + translation of images (for the OCR + Translate Firefox extension)";
    homepage = "https://github.com/Crivella/ocr_translate";
    license = lib.licenses.gpl3Only;
    mainProgram = "ocr-translate-server";
    platforms = lib.platforms.linux;
  };
}
