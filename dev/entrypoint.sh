#!/bin/bash
# Starts virtual display, VNC/noVNC, a headless squeezelite player and jivelite.
# Jivelite is restarted automatically when it exits (e.g. after `make restart`).
set -u

Xvfb "$DISPLAY" -screen 0 "${SCREEN_W}x${SCREEN_H}x24" -nolisten tcp &
sleep 1
x11vnc -display "$DISPLAY" -forever -shared -nopw -quiet -rfbport 5900 &
websockify --web /usr/share/novnc 6080 localhost:5900 >/dev/null 2>&1 &

# headless player so Now Playing has something to show. Audio goes to /dev/null, paced to
# real time by pv (16-bit stereo, everything resampled to 44.1 kHz = 176400 B/s); without the
# pacing squeezelite "plays" as fast as it decodes and pause / shuffle / repeat seem broken.
if [ -n "${LMS_HOST:-}" ]; then
    ( while true; do
        squeezelite -n "${PLAYER_NAME:-Test Player}" -m "${PLAYER_MAC:-00:11:22:33:44:55}" -s "$LMS_HOST" -o - -a 16 -r 44100 -R \
            2>/dev/null | pv -q -L 176400 -B 65536 > /dev/null
        sleep 3
      done ) &
fi

cd /opt/jivelite/bin
while true; do
    echo "[entrypoint] starting jivelite"
    ./jivelite 2>&1 | grep --line-buffered -v "^$"
    echo "[entrypoint] jivelite exited, restarting in 1s"
    sleep 1
done
