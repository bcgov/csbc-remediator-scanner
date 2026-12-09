#!/usr/bin/env bash
# Stop and remove the synthetic lab container, its network and its image.
# Only a container with the label csbc.lab=synthetic is removed. Needs the Docker daemon.
# Usage: stop_lab.sh [CONTAINER_NAME]   (default: csbc-lab-synthetic)
set -euo pipefail

name="${1:-csbc-lab-synthetic}"
if ! [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ ]]; then
    echo "stop_lab: the container name must use letters, digits, dash or underscore (63 at most)." >&2
    exit 2
fi
lab_network="csbc-lab-host"

if docker inspect --type container "$name" >/dev/null 2>&1; then
    label="$(docker inspect --type container --format '{{index .Config.Labels "csbc.lab"}}' "$name")"
    if [ "$label" != "synthetic" ]; then
        echo "stop_lab: $name is not a synthetic lab container; nothing removed." >&2
        exit 1
    fi
    docker rm -f "$name" >/dev/null
fi
docker network rm "$lab_network" >/dev/null 2>&1 || true
docker image rm "csbc-lab-synthetic:local" >/dev/null 2>&1 || true
echo "Synthetic lab removed."
