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

    hardware.xpadneo.enable = true;

    services.blueman.enable = true;

  };
}
