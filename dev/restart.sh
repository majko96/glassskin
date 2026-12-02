#!/bin/bash
# Restart jivelite inside the dev container (entrypoint relaunches it) to reload the skin.
cd "$(dirname "$0")"
docker compose exec -T jivelite pkill -x jivelite && echo "jivelite restarting..."
