{
  # Music without a window: MPD plays ~/music as a user service, mpd-mpris shows it to the desktop
  # (Noctalia's player widget, the visualizer, the media keys). `music` is for keybinds (Umbriel):
  #   music           play/pause; the first time, shuffle the whole library into the queue
  #   music pause     pause (never starts playback)
  #   music next|prev skip
  # The queue, position and pause survive restarts (MPD's state file). The desktop visualizer
  # shows only while MPD plays (music-visualizer). kew still works in a
  # terminal for browsing; the two are separate players.
  den.aspects.music.hjem =
    { pkgs, ... }:
    let
      state = "~/.local/state/mpd";
      conf = pkgs.writeText "mpd.conf" ''
        music_directory    "~/music"
        playlist_directory "${state}/playlists"
        db_file            "${state}/database"
        state_file         "${state}/state"
        sticker_file       "${state}/sticker.sql"
        bind_to_address    "127.0.0.1"
        port               "6600"
        auto_update        "yes"
        restore_paused     "yes"
        audio_output {
          type "pipewire"
          name "PipeWire"
        }
      '';

      music = pkgs.writeShellScriptBin "music" ''
        set -u
        mpc() { ${pkgs.mpc}/bin/mpc -q "$@"; }
        case "''${1:-toggle}" in
          pause) mpc pause ;;
          next) mpc next ;;
          prev) mpc prev ;;
          *)
            if [ "$(${pkgs.mpc}/bin/mpc playlist | wc -l)" -eq 0 ]; then
              # Nothing queued: the whole library, shuffled, on repeat.
              [ "$(${pkgs.mpc}/bin/mpc stats | sed -n 's/^Songs: *//p')" = 0 ] && mpc update --wait
              mpc add /
              mpc shuffle
              mpc repeat on
              mpc play
            else
              mpc toggle
            fi
            ;;
        esac
      '';
    in
    {
      packages = [
        music
        pkgs.mpc
      ];

      systemd.services.mpd = {
        description = "Music Player Daemon (~/music)";
        after = [
          "pipewire.service"
          "pipewire-pulse.service"
        ];
        wantedBy = [ "default.target" ];
        serviceConfig = {
          ExecStartPre = "${pkgs.coreutils}/bin/mkdir -p %h/.local/state/mpd/playlists";
          ExecStart = "${pkgs.mpd}/bin/mpd --no-daemon ${conf}";
          Restart = "on-failure";
        };
      };

      # The desktop's audio visualizer shows all sound (a Discord call too), so it's only shown while
      # MPD plays: this follows MPD's MPRIS status and switches the widget (noctalia/config.toml,
      # desktop_widgets.widget.visualizer). Noctalia saves just that key in settings.toml.
      systemd.services.music-visualizer = {
        description = "Show the desktop audio visualizer only while MPD plays";
        after = [
          "mpd-mpris.service"
          "noctalia.service"
        ];
        partOf = [ "graphical-session.target" ];
        wantedBy = [ "graphical-session.target" ];
        enableDefaultPath = false; # the session PATH, which has `noctalia`
        serviceConfig = {
          ExecStart = "${pkgs.writeShellScript "music-visualizer" ''
            set -u
            shown=""
            show() { [ "$1" = "$shown" ] && return; noctalia msg config-set desktop_widgets.widget.visualizer.enabled "$1" >/dev/null && shown=$1; }
            show false
            ${pkgs.playerctl}/bin/playerctl --player=mpd --follow status 2>/dev/null | while read -r status; do
              [ "$status" = Playing ] && show true || show false
            done
          ''}";
          Restart = "always";
          RestartSec = 5;
        };
      };

      systemd.services.mpd-mpris = {
        description = "MPD on MPRIS (desktop media controls)";
        after = [ "mpd.service" ];
        requires = [ "mpd.service" ];
        wantedBy = [ "default.target" ];
        serviceConfig = {
          # MPD takes a moment to listen after it starts: wait for its port (up to 15 s).
          ExecStartPre = "${pkgs.writeShellScript "wait-for-mpd" ''
            for _ in $(seq 150); do (exec 3<>/dev/tcp/127.0.0.1/6600) 2>/dev/null && exit 0; sleep 0.1; done
            exit 1
          ''}";
          ExecStart = "${pkgs.mpd-mpris}/bin/mpd-mpris -no-instance -host 127.0.0.1 -port 6600";
          Restart = "on-failure";
          RestartSec = 5;
        };
      };
    };
}
