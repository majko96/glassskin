#!/bin/bash
# Screenshot of jivelite: ./dev/shot.sh [name]  -> dev/shots/<name>.png   (SVC=jivelite-clean for the installer test instance)
cd "$(dirname "$0")"
mkdir -p shots
name="${1:-shot}"
docker compose exec -T "${SVC:-jivelite}" import -display :1 -window root png:- > "shots/$name.png" && echo "dev/shots/$name.png"
