#!/bin/bash
# Click into jivelite at x y: ./dev/click.sh 400 240   (or ./dev/click.sh key Escape)  (SVC=jivelite-clean for the test instance)
cd "$(dirname "$0")"
if [ "$1" = "key" ]; then
  docker compose exec -T "${SVC:-jivelite}" xdotool key "$2"
else
  docker compose exec -T "${SVC:-jivelite}" xdotool mousemove "$1" "$2" click 1
fi
