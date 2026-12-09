#!/bin/bash
# model_tunnel: local ssh tunnel to a remote model server (loopback only). Creates nothing on the remote host.
# Local 127.0.0.1:$CSBC_MODEL_TUNNEL_LPORT -> remote 127.0.0.1:$CSBC_MODEL_TUNNEL_RPORT.
# Configure through the environment (nothing is stored in the repository):
#   CSBC_MODEL_TUNNEL_HOST   user@host of the model server (required)
#   CSBC_MODEL_TUNNEL_KEY    ssh identity file (optional; the ssh default is used when unset)
#   CSBC_MODEL_TUNNEL_LPORT  local port (default 18100)
#   CSBC_MODEL_TUNNEL_RPORT  remote port (default 8000)
# usage: model_tunnel.sh [start|stop|status]   (start is the default)
HOST="${CSBC_MODEL_TUNNEL_HOST:-}"; KEY="${CSBC_MODEL_TUNNEL_KEY:-}"
LPORT="${CSBC_MODEL_TUNNEL_LPORT:-18100}"; RPORT="${CSBC_MODEL_TUNNEL_RPORT:-8000}"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/ops/runtime"
PIDF="$DIR/model_tunnel.pid"; LOG="$DIR/model_tunnel.log"
mkdir -p "$DIR"

alive() { [ -s "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

case "${1:-start}" in
  start)
    [ -n "$HOST" ] || { echo "set CSBC_MODEL_TUNNEL_HOST (user@host)"; exit 1; }
    alive && { echo "model-tunnel already up (pid $(cat "$PIDF"))"; exit 0; }
    ss -ltn | grep -q "127.0.0.1:$LPORT " && { echo "port $LPORT is busy"; exit 1; }
    KEYARGS=(); [ -n "$KEY" ] && KEYARGS=(-i "$KEY")
    nohup ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
      "${KEYARGS[@]}" -L "127.0.0.1:$LPORT:127.0.0.1:$RPORT" "$HOST" >> "$LOG" 2>&1 &
    echo $! > "$PIDF"; chmod 600 "$PIDF" "$LOG"
    sleep 3
    alive && echo "model-tunnel up (pid $(cat "$PIDF")) http://127.0.0.1:$LPORT/v1" \
      || { echo "model-tunnel failed; see $LOG"; tail -3 "$LOG"; exit 1; } ;;
  stop)
    alive && kill -TERM "$(cat "$PIDF")" && echo "model-tunnel stopped" || echo "model-tunnel not running"
    rm -f "$PIDF" ;;
  status)
    alive && echo "model-tunnel up (pid $(cat "$PIDF"))" || { echo "model-tunnel down"; exit 1; } ;;
  *) echo "usage: $0 [start|stop|status]"; exit 2 ;;
esac
