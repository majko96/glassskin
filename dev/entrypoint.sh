#!/bin/bash
# Starts virtual display, VNC/noVNC, a headless squeezelite player and jivelite.
# Jivelite is restarted automatically when it exits (e.g. after `make restart`).
set -u

Xvfb "$DISPLAY" -screen 0 "${SCREEN_W}x${SCREEN_H}x24" -nolisten tcp &
sleep 1
x11vnc -display "$DISPLAY" -forever -shared -nopw -quiet -rfbport 5900 &
websockify --web /usr/share/novnc 6080 localhost:5900 >/dev/null 2>&1 &

# headless player so Now Playing has something to show (audio goes to /dev/null)
if [ -n "${LMS_HOST:-}" ]; then
    ( while true; do
        squeezelite -n "Test Player" -m 00:11:22:33:44:55 -s "$LMS_HOST" -o - > /dev/null 2>&1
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
