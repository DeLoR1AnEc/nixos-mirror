{ __findFile, ... }:
{
  # <presets/desktop>: a graphical machine you sit in front of.
  den.aspects.presets._.desktop.includes = [
    <boot/secure>
    <preservation>
    <zram>

    <wayland>
    <palette>
    <icons>
    <ascii>
    <music>
    <umbriel>
    <noctalia>
    <noctalia/greeter>
    <luciole>
    <terminal>
    <browser>
    <bitwarden>
    <apps>
    <office>

    <virtualisation>
    <bluetooth>
    <sync>
    <printing>
  ];
}
