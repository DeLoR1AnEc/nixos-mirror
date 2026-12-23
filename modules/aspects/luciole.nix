{ inputs, ... }:
{
  # Luciole, Noctalia's file manager. Also the Open/Save file picker for other apps:
  # Umbriel's portal config already prefers it (FileChooser=luciole;gtk) once it's registered.
  den.aspects.luciole.nixos =
    { pkgs, ... }:
    let
      luciole = inputs.luciole.packages.${pkgs.stdenv.hostPlatform.system}.default;
    in
    {
      imports = [ inputs.luciole.nixosModules.default ];

      programs.luciole = {
        enable = true;
        package = luciole;
      };

      xdg.portal.extraPortals = [ luciole ];

      # Trash, network locations (sftp://, smb://) and removable drives.
      services.gvfs.enable = true;
      services.udisks2.enable = true;

      xdg.mime.defaultApplications."inode/directory" = "dev.noctalia.luciole.desktop";
    };
}
