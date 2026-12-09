#!/usr/bin/env bash
# Start the synthetic lab container for a toolbox run (internal_lab mode).
# Synthetic target only. Needs the Docker daemon, not root rights. Prints the container name.
# Usage: run_lab.sh [CONTAINER_NAME]   (default: csbc-lab-synthetic)
set -euo pipefail

name="${1:-csbc-lab-synthetic}"
if ! [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$ ]]; then
    echo "run_lab: the container name must use letters, digits, dash or underscore (63 at most)." >&2
    exit 2
fi
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
pilot="$(cd "$here/../../verification-pilot" && pwd)"
image="csbc-lab-synthetic:local"
lab_network="csbc-lab-host"

docker build --label csbc.lab=synthetic -t "$image" "$pilot" >&2

# Dedicated network for the lab. It is internal: nothing is published to the host.
if ! docker network inspect "$lab_network" >/dev/null 2>&1; then
    docker network create --internal --label csbc.lab=synthetic "$lab_network" >/dev/null
fi

docker run -d --name "$name" --network "$lab_network" --restart no \
    --read-only --user 65532:65532 --cap-drop ALL \
    --security-opt no-new-privileges --pids-limit 64 --memory 128m \
    --label csbc.lab=synthetic "$image" >/dev/null

ready=0
for _ in $(seq 1 40); do
    if docker exec "$name" python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8080/control", timeout=1).read()' >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 0.25
done
if [ "$ready" -ne 1 ]; then
    echo "run_lab: the lab did not become ready." >&2
    docker rm -f "$name" >/dev/null 2>&1 || true
    exit 1
fi
echo "$name"
