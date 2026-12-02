#!/bin/bash
# Click into jivelite at x y: ./dev/click.sh 400 240   (or ./dev/click.sh key Escape)  (SVC=jivelite-clean for the test instance)
cd "$(dirname "$0")"
if [ "$1" = "key" ]; then
  docker compose exec -T "${SVC:-jivelite}" xdotool key "$2"
else
  # press and release separately: a zero-length click is sometimes missed by jivelite
  docker compose exec -T "${SVC:-jivelite}" sh -c "xdotool mousemove --sync $1 $2 mousedown 1; sleep 0.08; xdotool mouseup 1"
fi
