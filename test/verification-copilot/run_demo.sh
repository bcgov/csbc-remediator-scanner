#!/usr/bin/env bash
# Exercises the real Copilot CLI against a fake local model, with no credential.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d)"
network=""
model=""
suffix="$$-$RANDOM"
agent_image="csbc-copilot-demo:$suffix"
model_image="csbc-fake-model:$suffix"
cleanup() {
    if [ -n "$model" ]; then docker rm -f "$model" >/dev/null 2>&1 || true; fi
    if [ -n "$network" ]; then docker network rm "$network" >/dev/null 2>&1 || true; fi
    docker image rm "$agent_image" "$model_image" >/dev/null 2>&1 || true
    rm -rf -- "$work"
}
trap cleanup EXIT
docker build -q -f "$repo/containers/verification/Dockerfile.copilot" -t "$agent_image" "$repo" >/dev/null
docker build -q -f "$repo/test/verification-copilot/Dockerfile.fake-model" -t "$model_image" "$repo/test/verification-copilot" >/dev/null
network="$(docker network create --internal "csbc-copilot-demo-$suffix")"
model="$(docker run -d --network "$network" --network-alias fake-model --read-only --cap-drop ALL \
    --security-opt no-new-privileges --pids-limit 64 --memory 128m "$model_image")"
mkdir "$work/input" "$work/output"
cat > "$work/input/facts.json" <<'JSON'
{"schema":"csbc.verification.facts/v1","run_id":"00000000-0000-4000-8000-000000000001","phase":"baseline","status":"confirmed","checks":[{"kind":"control","http_status":200,"outcome":"passed"},{"kind":"probe","http_status":200,"outcome":"observed"}]}
JSON
ready=0
for _ in $(seq 1 40); do
    if docker exec "$model" python3 -c 'import socket; socket.create_connection(("127.0.0.1",8080),timeout=1).close()' >/dev/null 2>&1; then ready=1; break; fi
    sleep 0.25
done
if [ "$ready" -ne 1 ]; then echo "Synthetic model did not start." >&2; exit 1; fi
if ! docker run --rm --network "$network" --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" --pids-limit 128 --memory 1g --cpus 1 --tmpfs /tmp:rw,noexec,nosuid,size=64m \
    -e CSBC_SYNTHETIC_PROVIDER=1 --mount "type=bind,src=$work/input,dst=/input,readonly" \
    --mount "type=bind,src=$work/output,dst=/output" "$agent_image" --facts /input/facts.json --output-dir /output; then
    python3 -c 'import json,sys; print("Synthetic Copilot test blocked:",json.load(open(sys.argv[1])).get("reason","unknown"),file=sys.stderr)' "$work/output/advisory.json"
    exit 1
fi
python3 - "$work/output/advisory.json" <<'PY'
import json, sys
result = json.load(open(sys.argv[1]))
assert result["status"] == "completed" and result["provider"] == "copilot-cli"
assert "human" in result["text"].lower()
PY
echo "PASS real Copilot CLI against an isolated synthetic model; no tools or secrets were supplied"
