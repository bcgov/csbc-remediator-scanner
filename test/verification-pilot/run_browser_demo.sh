#!/usr/bin/env bash
# Disposable synthetic browser fixture; no production data or credentials.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
output_root="${1:-$(mktemp -d)}"
mkdir -p "$output_root"
output_root="$(cd "$output_root" && pwd)"
work="$(mktemp -d)"
suffix="$$-$RANDOM"
network=""
lab=""
image="csbc-browser-demo:$suffix"
cleanup() {
    [ -z "$lab" ] || docker rm -f "$lab" >/dev/null 2>&1 || true
    [ -z "$network" ] || docker network rm "$network" >/dev/null 2>&1 || true
    docker image rm "$image" >/dev/null 2>&1 || true
    rm -rf -- "$work"
}
trap cleanup EXIT
docker build -f "$repo/containers/verification/Dockerfile.verifier-browser" -t "$image" "$repo"
network="$(docker network create --internal "csbc-browser-$suffix")"
for scenario in baseline candidate offscope bad-control redirect; do
    phase=baseline
    [ "$scenario" != candidate ] || phase=candidate
    input="$work/$scenario"
    mkdir -p "$output_root/$scenario"
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$repo" python3 "$repo/test/verification-pilot/make_browser_records.py" "$phase" "$input"
    lab="$(docker run -d --network "$network" --network-alias lab --read-only --cap-drop ALL \
      --security-opt no-new-privileges --pids-limit 64 --memory 128m -e "LAB_MODE=$scenario" \
      --mount "type=bind,src=$repo/test/verification-pilot/browser_lab.py,dst=/lab.py,readonly" \
      python:3.12-slim python /lab.py)"
    ready=0
    for _ in $(seq 1 40); do
        if docker exec "$lab" python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8080/control", timeout=1).read()' >/dev/null 2>&1; then ready=1; break; fi
        sleep 0.25
    done
    [ "$ready" -eq 1 ] || { echo 'Browser lab did not start.' >&2; exit 1; }
    set +e
    summary="$(docker run --rm --network "$network" --read-only --cap-drop ALL \
      --security-opt no-new-privileges --security-opt "seccomp=$repo/test/verification-pilot/browser-seccomp.json" --pids-limit 256 --memory 1g --cpus 2 --shm-size 256m \
      --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,nosuid,size=256m \
      --mount "type=bind,src=$input,dst=/input,readonly" --mount "type=bind,src=$output_root/$scenario,dst=/output" \
      "$image" verify --request /input/request.json --approval /input/approval.json \
      --target /input/target.json --recipe /input/recipe.json --output-dir /output)"
    code=$?
    set -e
    printf '%s: %s\n' "$scenario" "$summary"
    python3 -c 'import json,sys; expected={"baseline":("confirmed",0),"candidate":("not_reproduced",0),"offscope":("inconclusive",2),"bad-control":("inconclusive",2),"redirect":("inconclusive",2)}[sys.argv[2]]; assert (json.loads(sys.argv[1])["status"],int(sys.argv[3])) == expected' "$summary" "$scenario" "$code"
    if [ "$scenario" = redirect ] && docker logs "$lab" 2>&1 | grep -q OUTSIDE_REACHED; then
        echo "Redirect reached an unapproved route" >&2
        exit 1
    fi
    docker rm -f "$lab" >/dev/null
    lab=""
done
echo "Synthetic results saved under $output_root"
echo 'These demo approvals and revisions are placeholders, not real authorization or attestations.'
