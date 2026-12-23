{
  den.aspects.bluetooth.nixos = {
    hardware.bluetooth = {
      enable = true;
      settings.General = {
        ControllerMode = "dual";
        Experimental = true;
        JustWorksRepairing = "confirm";
      };
    };

    # Xbox controllers over Bluetooth.
    hardware.xpadneo.enable = true;

    services.blueman.enable = true;
  };
}
