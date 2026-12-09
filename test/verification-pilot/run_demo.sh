#!/usr/bin/env bash
# Local synthetic demonstration only. Do not point this at a real service.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
output_root="${1:-$(mktemp -d)}"
mkdir -p "$output_root"
output_root="$(cd "$output_root" && pwd)"
work="$(mktemp -d)"
network_id=""
lab_id=""
suffix="$$-$RANDOM"
verifier_image="csbc-verifier-demo:$suffix"
lab_image="csbc-lab-demo:$suffix"

cleanup() {
    if [ -n "$lab_id" ]; then docker rm -f "$lab_id" >/dev/null 2>&1 || true; fi
    if [ -n "$network_id" ]; then docker network rm "$network_id" >/dev/null 2>&1 || true; fi
    docker image rm "$verifier_image" "$lab_image" >/dev/null 2>&1 || true
    rm -rf -- "$work"
}
trap cleanup EXIT

docker build -f "$repo/containers/verification/Dockerfile.verifier" -t "$verifier_image" "$repo"
docker build -f "$repo/test/verification-pilot/Dockerfile" -t "$lab_image" "$repo/test/verification-pilot"
network_id="$(docker network create --internal "csbc-demo-$suffix")"

for phase in baseline candidate; do
    input="$work/$phase"
    phase_output="$output_root/$phase"
    mkdir -p "$phase_output"
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$repo" python3 "$repo/test/verification-pilot/make_records.py" "$phase" "$input"
    lab_id="$(docker run -d --network "$network_id" --network-alias lab --read-only \
        --cap-drop ALL --security-opt no-new-privileges --pids-limit 64 --memory 128m \
        -e "LAB_MODE=$phase" "$lab_image")"
    ready=0
    for _ in $(seq 1 40); do
        if docker exec "$lab_id" python3 -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8080/control", timeout=1).read()' >/dev/null 2>&1; then
            ready=1
            break
        fi
        sleep 0.25
    done
    if [ "$ready" -ne 1 ]; then echo "Synthetic lab did not start." >&2; exit 1; fi
    echo "Running $phase synthetic verification"
    summary="$(docker run --rm --network "$network_id" --read-only --cap-drop ALL \
        --security-opt no-new-privileges --pids-limit 64 --memory 128m --cpus 1 \
        --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,noexec,nosuid,size=16m \
        --mount "type=bind,src=$input,dst=/input,readonly" \
        --mount "type=bind,src=$phase_output,dst=/output" \
        "$verifier_image" verify --request /input/request.json --approval /input/approval.json \
        --target /input/target.json --recipe /input/recipe.json --output-dir /output)"
    printf '%s\n' "$summary"
    python3 -c 'import json, sys; expected = "confirmed" if sys.argv[2] == "baseline" else "not_reproduced"; actual = json.loads(sys.argv[1])["status"]; sys.exit(0 if actual == expected else 1)' "$summary" "$phase"
    docker rm -f "$lab_id" >/dev/null
    lab_id=""
done

echo "Synthetic results saved under $output_root"
echo "The recorded revisions and approvals are demo values, not attestations or real authorization."
