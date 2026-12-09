#!/bin/bash
# Keep local 'oc port-forward' tunnels to OpenShift services alive (read-only: opens a local tunnel only).
# The tunnels come from the oc_tunnel entries of config/portfolio.json (namespace, service, local_port, port).
# usage: csbc_oc_tunnels.sh [start|stop]   (start is the default; run it with nohup in the background)
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mapfile -t TUNNELS < <(python3 - "$ROOT/config/portfolio.json" <<'EOF'
import json, sys
for app in json.load(open(sys.argv[1]))["apps"]:
    t = app.get("oc_tunnel")
    if t and app.get("scannable"):
        print(f'{t["namespace"]}:{t["service"]}:{app.get("port", 8080)}:{t["local_port"]}')
EOF
)
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/ops/runtime"; LOG="$DIR/oc_tunnels.log"; PIDF="$DIR/oc_tunnels.pid"
mkdir -p "$DIR"
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }

watch() {  # service local pid: probe HTTP every 30 s; 2 failures (or a restart request file) kill the port-forward
  local fails=0 i=0 rf="$DIR/oc_restart_$2"
  while kill -0 "$3" 2>/dev/null; do
    sleep 2; i=$((i + 2))
    if [ -f "$rf" ]; then rm -f "$rf"; say "tunnel $1 restart requested"; break; fi
    [ "$i" -lt 30 ] && continue
    i=0
    if [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://127.0.0.1:$2/")" = "000" ]; then fails=$((fails + 1)); else fails=0; fi
    [ "$fails" -ge 2 ] && { say "tunnel $1 unhealthy (2 probes failed); restarting"; break; }
  done
  kill "$3" 2>/dev/null; wait "$3" 2>/dev/null
}

tunnel() {  # namespace service remote local
  local NS=$1; set -- "$2" "$3" "$4"
  while true; do
    if ! oc whoami >/dev/null 2>&1; then
      say "OC login expired: run oc login"; sleep 30; continue
    fi
    say "tunnel $1 -> 127.0.0.1:$3 up"
    oc port-forward --address 127.0.0.1,172.31.250.1 -n "$NS" "svc/$1" "$3:$2" >> "$LOG" 2>&1 &
    watch "$1" "$3" $!
    say "tunnel $1 died; restart in 5 s"; sleep 5
  done
}

if [ "${1:-start}" = "stop" ]; then
  if [ -f "$PIDF" ]; then
    while read -r p; do pkill -TERM -P "$p" 2>/dev/null; kill "$p" 2>/dev/null; done < "$PIDF"
    rm -f "$PIDF"; say "stopped"; echo stopped
  else echo "not running"; fi
  exit 0
fi

if [ -f "$PIDF" ] && kill -0 "$(head -1 "$PIDF")" 2>/dev/null; then echo "already running"; exit 0; fi
: > "$PIDF"
for t in "${TUNNELS[@]}"; do
  IFS=: read -r ns svc remote local <<< "$t"
  tunnel "$ns" "$svc" "$remote" "$local" &
  echo $! >> "$PIDF"
done
say "started"
wait
