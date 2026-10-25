{ lib
, python3Packages
, fetchFromGitHub
, stdenv
, zlib
, tesseract
}:

python3Packages.buildPythonApplication rec {
  pname = "ocr-translate";
  # Set this to the latest tag on https://github.com/Crivella/ocr_translate/releases
  version = "0.3.4";
  pyproject = true;

  src = fetchFromGitHub {
    owner = "Crivella";
    repo = "ocr_translate";
    rev = "v${version}";
    hash = lib.fakeHash; # build once, then paste the hash Nix reports
  };

  build-system = [ python3Packages.flit-core ];

  dependencies = with python3Packages; [
    django
    django-cors-headers
    numpy
    opencv4        # provides cv2; upstream asks for opencv-python-headless
    pillow
    rich
    setuptools
    wheel
    pip            # the plugin manager shells out to pip
  ];

  # Upstream uses very tight ~= pins
  pythonRelaxDeps = true;
  pythonRemoveDeps = [ "opencv-python-headless" ];

  doCheck = false;

  # Upstream ships no console script (run_server.py is excluded from the wheel),
  # so provide one: migrate the DB, then start the Django server.
  postInstall = ''
    install -Dm755 /dev/stdin $out/bin/ocr-translate-server <<'EOF'
    #!/usr/bin/env python3
    import os
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ocr_translate.app.settings")
    from django.core.management import execute_from_command_line

    host = os.environ.get("OCT_HOST", "127.0.0.1")
    port = os.environ.get("OCT_DJANGO_PORT", "4000")

    execute_from_command_line(["ocr-translate-server", "migrate", "--noinput"])
    execute_from_command_line(
        ["ocr-translate-server", "runserver", "--noreload", f"{host}:{port}"]
    )
    EOF
  '';

  # Plugins pip-install manylinux wheels (torch, paddle...) that need libstdc++ etc.
  makeWrapperArgs = [
    "--prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath [ stdenv.cc.cc.lib zlib ]}"
    "--prefix PATH : ${lib.makeBinPath [ tesseract ]}"
  ];

  meta = {
    description = "Django backend for OCR + translation of images (for the OCR + Translate Firefox extension)";
    homepage = "https://github.com/Crivella/ocr_translate";
    license = lib.licenses.gpl3Only; # repo is GPL-3.0; check whether it's "or later"
    mainProgram = "ocr-translate-server";
    platforms = lib.platforms.linux;
  };
}
