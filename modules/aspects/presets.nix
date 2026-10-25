{ den, __findFile, ... }:
{
  den.default.includes = [
    den.batteries.hostname

    <boot>

    <networking>
    <networking/ssh>
    #<networking/dns>
    <locales>
    <secrets>
    <xdg>

    <git>
    <apps>
    <shell>
    <neovim>
    <translate>
  ];

  den.aspects.presets._ = {
    desktop.includes = [
      <boot/secure>
      <boot/greeter>
      <preservation>
      <zram>

      <terminal>
      <browser>
      <niri>

      <virtualisation>
      <bluetooth>
      <sync>
    ];
  };
}
