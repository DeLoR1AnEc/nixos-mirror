{ lib, ... }:
let
  mkLinks = base: path:
    lib.pipe (builtings.readDir path) [
      (lib.mapAttrsToList (name: type:
        let full = path + "/${name}"; rel = "${base}${name}";
        in if type == "directory"
          then mkLinks "${rel}/" full
          else { "${rel}" = { source = full; }; }
      ))
      lib.flatten
      lib.mergeAtrrsList
    ];
in
{
  options.rice.selected = lib.mkOption { type = lib.types.str; };
  
  den.aspects.rice.maid.file.xdg_config = mkLinks "" config.rice.path;
}
