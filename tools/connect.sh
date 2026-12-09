#!/usr/bin/env bash
# Mode B connectivity helper. Configuration is validated before state is
# created, and every background tunnel is started as an identifiable worker.
set -euo pipefail
umask 077
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/observe.sh"

STATE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/ops/sandbox"
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
MAX_RETRIES=5
RETRY_DELAY=2
READINESS_ATTEMPTS=5
HEALTH_TIMEOUT=5
HEALTH_RESULT=""
CHILD_PID=""

usage() {
  echo "Usage: connect.sh up <config.json> | status <name> | down <name>" >&2
  return 2
}

json_get() {
  python3 - "$1" "$2" <<'PYEOF'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    value = json.load(source)
for part in sys.argv[2].split("."):
    if not isinstance(value, dict) or part not in value:
        print("")
        raise SystemExit(0)
    value = value[part]
print(value if isinstance(value, (str, int)) and not isinstance(value, bool) else "")
PYEOF
}

json_array() {
  python3 - "$1" "$2" <<'PYEOF'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    value = json.load(source)
for part in sys.argv[2].split("."):
    if not isinstance(value, dict) or part not in value:
        return_value = None
        break
    value = value[part]
else:
    return_value = value
if return_value is None:
    raise SystemExit(0)
for item in return_value:
    print(item)
PYEOF
}

validate_config() {
  python3 - "$1" <<'PYEOF'
import json
import re
import sys
from urllib.parse import urlsplit

def fail(message):
    print(f"invalid config: {message}", file=sys.stderr)
    raise SystemExit(1)

def port(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        fail(f"{field} must be a port number")
    if not re.fullmatch(r"[0-9]{1,5}", str(value)) or not 1 <= int(value) <= 65535:
        fail(f"{field} must be between 1 and 65535")

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        config = json.load(source)
except (OSError, UnicodeError, json.JSONDecodeError):
    fail("file is unreadable or is not valid JSON")

if not isinstance(config, dict):
    fail("top level must be an object")

name = config.get("name")
if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
    fail("'name' must be 1-64 safe filename characters")

kind = config.get("kind")
if not isinstance(kind, str) or kind not in {"k8s-port-forward", "docker-port", "ssh-tunnel", "direct-url"}:
    fail("'kind' must be k8s-port-forward, docker-port, ssh-tunnel, or direct-url")

base_url = config.get("base_url", "")
if not isinstance(base_url, str):
    fail("'base_url' must be a string")
if kind == "direct-url" and not base_url:
    fail("'base_url' is required for direct-url")
if base_url:
    try:
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            fail("'base_url' must be an HTTP(S) URL with a host")
        if parsed.username is not None or parsed.password is not None or parsed.fragment:
            fail("'base_url' must not contain credentials or a fragment")
        parsed.port
    except ValueError:
        fail("'base_url' has an invalid host or port")

if kind == "k8s-port-forward":
    data = config.get("k8s")
    if not isinstance(data, dict):
        fail("'k8s' must be an object")
    cli = data.get("cli", "oc")
    namespace = data.get("namespace")
    service = data.get("service")
    if not isinstance(cli, str) or not cli.strip() or cli.startswith("-") or any(ord(c) < 32 for c in cli):
        fail("'k8s.cli' must be a non-empty executable name")
    dns_label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if not isinstance(namespace, str) or not re.fullmatch(dns_label, namespace):
        fail("'k8s.namespace' must be a DNS label")
    if not isinstance(service, str) or not re.fullmatch(dns_label, service):
        fail("'k8s.service' must be a DNS label")
    ports = data.get("ports")
    if not isinstance(ports, list) or not ports:
        fail("'k8s.ports' must be a non-empty array")
    for item in ports:
        if not isinstance(item, str) or not re.fullmatch(r"[0-9]{1,5}:[0-9]{1,5}", item):
            fail("each 'k8s.ports' item must be LOCAL:REMOTE")
        local, remote = item.split(":")
        port(local, "local port")
        port(remote, "remote port")

if kind == "docker-port":
    data = config.get("docker")
    container = data.get("container") if isinstance(data, dict) else None
    if not isinstance(container, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", container):
        fail("'docker.container' must be a container name")

if kind == "ssh-tunnel":
    data = config.get("ssh")
    if not isinstance(data, dict):
        fail("'ssh' must be an object")
    host = data.get("host")
    if not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9_.@:-]{1,255}", host) or host.startswith("-"):
        fail("'ssh.host' must be a host or user@host")
    port(data.get("local_port"), "'ssh.local_port'")
    port(data.get("remote_port"), "'ssh.remote_port'")
    options = data.get("ssh_opts", [])
    if not isinstance(options, list) or any(
        not isinstance(item, str) or not item or any(ord(c) < 32 for c in item)
        for item in options
    ):
        fail("'ssh.ssh_opts' must be an array of non-empty argument strings")
PYEOF
}

safe_url() {
  python3 - "$1" <<'PYEOF'
from urllib.parse import urlsplit
import sys

parts = urlsplit(sys.argv[1])
host = parts.hostname or ""
if ":" in host:
    host = f"[{host}]"
if parts.port:
    host += f":{parts.port}"
print(f"{parts.scheme}://{host}{parts.path}")
PYEOF
}

confirm_scope() {
  local name="$1" kind="$2" cfg="$3" answer
  if [ ! -t 0 ] || ! exec 9<>/dev/tty 2>/dev/null; then
    echo "[$name] refusing Mode B connectivity: an interactive terminal confirmation is required" >&2
    return 1
  fi
  printf "[%s] target kind: %s\n" "$name" "$kind" >&9
  case "$kind" in
    k8s-port-forward)
      printf "[%s] service: %s, namespace: %s\n" "$name" \
        "$(json_get "$cfg" k8s.service)" "$(json_get "$cfg" k8s.namespace)" >&9
      ;;
    docker-port)
      printf "[%s] container: %s\n" "$name" "$(json_get "$cfg" docker.container)" >&9
      ;;
    ssh-tunnel)
      printf "[%s] SSH host: %s, local port: %s, remote port: %s\n" "$name" \
        "$(json_get "$cfg" ssh.host)" "$(json_get "$cfg" ssh.local_port)" \
        "$(json_get "$cfg" ssh.remote_port)" >&9
      ;;
    direct-url)
      printf "[%s] URL: %s\n" "$name" "$(safe_url "$(json_get "$cfg" base_url)")" >&9
      ;;
  esac
  printf "Confirm this named target has approved scope and synthetic/lab data only? Type YES: " >&9
  read -r answer <&9
  exec 9>&-
  if [ "$answer" != "YES" ]; then
    echo "[$name] confirmation not given; stopping" >&2
    return 1
  fi
}

health_check() {
  local code
  observe_script tools/connect.sh started || {
    HEALTH_RESULT="blocked"
    return 1
  }
  if ! code=$(curl -sS -m "$HEALTH_TIMEOUT" -o /dev/null -w '%{http_code}' -- "$1" 2>/dev/null); then
    HEALTH_RESULT="transport"
  elif [[ ! "$code" =~ ^[0-9]{3}$ ]] || [ "$code" = "000" ]; then
    HEALTH_RESULT="transport"
  elif [ "$code" = "401" ] || [ "$code" = "403" ]; then
    HEALTH_RESULT="authentication"
  elif [[ "$code" =~ ^2[0-9][0-9]$ ]]; then
    HEALTH_RESULT="ready"
  else
    HEALTH_RESULT="not-ready"
  fi
}

readiness_check() {
  local url="$1" pid="${2:-}" token="${3:-}" dir="${4:-}" attempt
  if [ -z "$url" ]; then
    HEALTH_RESULT="ready"
    return 0
  fi
  for ((attempt = 1; attempt <= READINESS_ATTEMPTS; attempt++)); do
    if [ -n "$pid" ] && ! pid_is_owned "$pid" "$token" "$dir"; then
      HEALTH_RESULT="transport"
      return 1
    fi
    health_check "$url" || return 1
    [ "$HEALTH_RESULT" = "ready" ] && return 0
    [ "$HEALTH_RESULT" = "authentication" ] && return 1
    [ "$attempt" -lt "$READINESS_ATTEMPTS" ] && sleep 1
  done
  return 1
}

pid_is_owned() {
  local pid="$1" token="$2" dir="$3" args
  [[ "$pid" =~ ^[1-9][0-9]*$ ]] || return 1
  [ "$pid" -gt 1 ] || return 1
  args=$(ps -o args= -p "$pid" 2>/dev/null) || return 1
  case "$args" in
    *"__worker $dir $token") return 0 ;;
    *) return 1 ;;
  esac
}

read_pidfile() {
  local dir="$1"
  PID_VALUE=""
  TOKEN_VALUE=""
  [ -f "$dir/pid" ] || return 1
  read -r PID_VALUE TOKEN_VALUE < "$dir/pid" || return 1
  [[ "$PID_VALUE" =~ ^[1-9][0-9]*$ && "$TOKEN_VALUE" =~ ^[a-f0-9]{32}$ ]]
}

run_child() {
  local result=0
  "$@" &
  CHILD_PID=$!
  wait "$CHILD_PID" || result=$?
  CHILD_PID=""
  return "$result"
}

worker_stop() {
  if [ -n "$CHILD_PID" ]; then
    kill "$CHILD_PID" 2>/dev/null || true
    wait "$CHILD_PID" 2>/dev/null || true
  fi
  exit 143
}

worker_loop() {
  local cfg="$1" dir="$2" kind attempt rc item
  local -a args ports opts
  ports=()
  opts=()
  kind=$(json_get "$cfg" kind)
  trap worker_stop TERM INT
  case "$kind" in
    k8s-port-forward)
      local cli namespace service
      cli=$(json_get "$cfg" k8s.cli)
      [ -n "$cli" ] || cli="oc"
      namespace=$(json_get "$cfg" k8s.namespace)
      service=$(json_get "$cfg" k8s.service)
      while IFS= read -r item; do ports+=("$item"); done < <(json_array "$cfg" k8s.ports)
      args=("$cli" port-forward "svc/$service" -n "$namespace" "${ports[@]}")
      ;;
    ssh-tunnel)
      local host local_port remote_port
      host=$(json_get "$cfg" ssh.host)
      local_port=$(json_get "$cfg" ssh.local_port)
      remote_port=$(json_get "$cfg" ssh.remote_port)
      while IFS= read -r item; do opts+=("$item"); done < <(json_array "$cfg" ssh.ssh_opts)
      args=(ssh -N -o ExitOnForwardFailure=yes -L "$local_port:localhost:$remote_port" "${opts[@]}" "$host")
      ;;
    *) echo "worker received unsupported kind" >&2; return 1 ;;
  esac

  for ((attempt = 1; attempt <= MAX_RETRIES; attempt++)); do
    observe_script tools/connect.sh started || return 1
    if run_child "${args[@]}"; then
      rc=0
    else
      rc=$?
    fi
    if [ "$attempt" -eq "$MAX_RETRIES" ]; then
      printf '%s tunnel stopped after %d attempts (last exit %d); retry limit reached\n' \
        "$(date -Iseconds)" "$attempt" "$rc" >> "$dir/tunnel.log"
      return 1
    fi
    printf '%s tunnel disconnected (exit %d); retry %d/%d in %ds\n' \
      "$(date -Iseconds)" "$rc" "$attempt" "$MAX_RETRIES" "$RETRY_DELAY" >> "$dir/tunnel.log"
    sleep "$RETRY_DELAY"
  done
}

start_worker() {
  local dir="$1" token pid temp attempt
  token=$(python3 -c 'import secrets; print(secrets.token_hex(16))') || {
    echo "could not create worker identity" >&2
    return 1
  }
  command -v nohup >/dev/null 2>&1 || {
    echo "nohup is not installed; refusing to start tunnel" >&2
    return 1
  }
  nohup bash "$SCRIPT_PATH" __worker "$dir" "$token" >> "$dir/tunnel.log" 2>&1 &
  pid=$!
  temp=$(mktemp "$dir/.pid.XXXXXX") || {
    pid_is_owned "$pid" "$token" "$dir" && kill -TERM "$pid" 2>/dev/null || true
    echo "could not record tunnel worker ownership" >&2
    return 1
  }
  printf '%s %s\n' "$pid" "$token" > "$temp"
  if ! mv -f -- "$temp" "$dir/pid"; then
    rm -f -- "$temp"
    pid_is_owned "$pid" "$token" "$dir" && kill -TERM "$pid" 2>/dev/null || true
    echo "could not record tunnel worker ownership" >&2
    return 1
  fi
  for ((attempt = 1; attempt <= 10; attempt++)); do
    pid_is_owned "$pid" "$token" "$dir" && break
    sleep 0.1
  done
  if ! pid_is_owned "$pid" "$token" "$dir"; then
    rm -f -- "$dir/pid"
    echo "tunnel worker did not become ready" >&2
    return 1
  fi
  echo "tunnel worker started (pid $pid)"
  WORKER_PID="$pid"
  WORKER_TOKEN="$token"
}

stop_owned_worker() {
  local pid="$1" token="$2" dir="$3" attempt
  if ! pid_is_owned "$pid" "$token" "$dir"; then
    echo "[$(basename "$dir")] refusing to stop PID $pid: it is not this run's worker" >&2
    return 1
  fi
  kill -TERM "$pid" 2>/dev/null || {
    echo "[$(basename "$dir")] failed to signal owned worker PID $pid" >&2
    return 1
  }
  for ((attempt = 1; attempt <= 5; attempt++)); do
    if ! pid_is_owned "$pid" "$token" "$dir"; then
      rm -f -- "$dir/pid"
      echo "[$(basename "$dir")] stopped owned worker (pid $pid)"
      return 0
    fi
    sleep 1
  done
  if pid_is_owned "$pid" "$token" "$dir"; then
    kill -KILL "$pid" 2>/dev/null || {
      echo "[$(basename "$dir")] owned worker PID $pid did not stop" >&2
      return 1
    }
  fi
  rm -f -- "$dir/pid"
  echo "[$(basename "$dir")] stopped owned worker (pid $pid)"
}

cmd_up() {
  local cfg="$1" name kind base_url dir cli auth_output
  [ -f "$cfg" ] || { echo "config not found" >&2; return 1; }
  validate_config "$cfg" || return 1
  name=$(json_get "$cfg" name)
  kind=$(json_get "$cfg" kind)
  base_url=$(json_get "$cfg" base_url)
  confirm_scope "$name" "$kind" "$cfg" || return 1
  observe_script tools/connect.sh started || return 1

  case "$kind" in
    k8s-port-forward)
      cli=$(json_get "$cfg" k8s.cli)
      [ -n "$cli" ] || cli="oc"
      command -v "$cli" >/dev/null 2>&1 || {
        echo "[$name] dependency unavailable: '$cli' is not installed" >&2
        return 1
      }
      if ! auth_output=$("$cli" whoami 2>&1); then
        if [[ "$auth_output" =~ [Cc]onnection\ refused|[Tt]imed\ out|[Nn]o\ such\ host|[Uu]nable\ to\ connect ]]; then
          echo "[$name] transport failure: '$cli' cannot reach its cluster" >&2
        else
          echo "[$name] authentication failure: '$cli' is not authenticated" >&2
        fi
        return 1
      fi
      ;;
    ssh-tunnel)
      command -v ssh >/dev/null 2>&1 || {
        echo "[$name] dependency unavailable: ssh is not installed" >&2
        return 1
      }
      ;;
    docker-port)
      command -v docker >/dev/null 2>&1 || {
        echo "[$name] dependency unavailable: docker is not installed" >&2
        return 1
      }
      ;;
  esac

  dir="$STATE_ROOT/$name"
  if [ -L "$STATE_ROOT" ] || [ -L "$dir" ] || [ -L "$dir/config.json" ]; then
    echo "[$name] refusing to use symbolic-link state" >&2
    return 1
  fi
  if [ -e "$dir/pid" ] || [ -L "$dir/pid" ]; then
    if read_pidfile "$dir" && pid_is_owned "$PID_VALUE" "$TOKEN_VALUE" "$dir"; then
      echo "[$name] already running (pid $PID_VALUE)"
      return 0
    fi
    echo "[$name] refusing to replace an unowned or invalid pid file" >&2
    return 1
  fi

  if [ "$kind" = "docker-port" ]; then
    local container
    container=$(json_get "$cfg" docker.container)
    local docker_names
    if ! docker_names=$(docker ps --format '{{.Names}}' 2>&1); then
      if [[ "$docker_names" =~ [Pp]ermission\ denied|[Aa]ccess\ denied|[Aa]uthentication ]]; then
        echo "[$name] authentication failure: Docker daemon access was denied" >&2
      else
        echo "[$name] transport failure: Docker daemon is unavailable" >&2
      fi
      return 1
    fi
    if ! printf '%s\n' "$docker_names" | grep -Fqx -- "$container"; then
      echo "[$name] readiness failure: container '$container' is not running" >&2
      return 1
    fi
  fi

  mkdir -p "$dir" || {
    echo "[$name] could not create state directory" >&2
    return 1
  }
  cp -- "$cfg" "$dir/config.json" || {
    echo "[$name] could not record validated configuration" >&2
    return 1
  }
  chmod 600 -- "$dir/config.json" || {
    echo "[$name] could not secure recorded configuration" >&2
    return 1
  }
  WORKER_PID=""
  WORKER_TOKEN=""
  case "$kind" in
    k8s-port-forward|ssh-tunnel)
      start_worker "$dir" || return 1
      ;;
    docker-port)
      echo "[$name] container is running; no tunnel needed"
      ;;
    direct-url)
      echo "[$name] direct-url; no tunnel needed"
      ;;
  esac

  if [ -n "$base_url" ]; then
    if readiness_check "$base_url" "$WORKER_PID" "$WORKER_TOKEN" "$dir"; then
      printf '%s ready\n' "$(date -Iseconds)" > "$dir/last-health-check"
      echo "[$name] readiness check passed"
      return 0
    fi
    printf '%s %s\n' "$(date -Iseconds)" "$HEALTH_RESULT" > "$dir/last-health-check"
    case "$HEALTH_RESULT" in
      blocked) echo "[$name] readiness check blocked by a failed execution control" >&2 ;;
      transport) echo "[$name] transport failure: health endpoint could not be reached" >&2 ;;
      authentication) echo "[$name] authentication failure: health endpoint returned 401/403" >&2 ;;
      *) echo "[$name] readiness failure: health endpoint did not return 2xx" >&2 ;;
    esac
    if [ -n "$WORKER_PID" ]; then
      stop_owned_worker "$WORKER_PID" "$WORKER_TOKEN" "$dir" || true
    fi
    return 1
  fi
  echo "[$name] no base_url in config; skipping readiness check"
}

cmd_status() {
  local name="$1" dir
  [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || {
    echo "invalid sandbox name" >&2; return 2;
  }
  dir="$STATE_ROOT/$name"
  [ ! -L "$dir" ] || { echo "[$name] refusing symbolic-link state" >&2; return 1; }
  [ -d "$dir" ] || { echo "[$name] no state found. Was 'up' run?"; return 1; }
  if read_pidfile "$dir" && pid_is_owned "$PID_VALUE" "$TOKEN_VALUE" "$dir"; then
    echo "[$name] running (pid $PID_VALUE)"
  elif [ -f "$dir/pid" ]; then
    echo "[$name] no owned worker is running"
  else
    echo "[$name] not running (or does not need a background process)"
  fi
  [ ! -f "$dir/last-health-check" ] || echo "[$name] last readiness check: $(cat "$dir/last-health-check")"
}

cmd_down() {
  local name="$1" dir
  [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || {
    echo "invalid sandbox name" >&2; return 2;
  }
  dir="$STATE_ROOT/$name"
  [ ! -L "$dir" ] || { echo "[$name] refusing symbolic-link state" >&2; return 1; }
  [ -d "$dir" ] || { echo "[$name] no state found, nothing to stop"; return 0; }
  if [ ! -f "$dir/pid" ]; then
    echo "[$name] no background process recorded for this kind"
    return 0
  fi
  if ! read_pidfile "$dir"; then
    echo "[$name] refusing to stop an invalid pid file" >&2
    return 1
  fi
  stop_owned_worker "$PID_VALUE" "$TOKEN_VALUE" "$dir"
}

main() {
  [ $# -ge 1 ] || { usage; return $?; }
  case "$1" in
    up) [ $# -eq 2 ] || { usage; return $?; }; cmd_up "$2" ;;
    status) [ $# -eq 2 ] || { usage; return $?; }; cmd_status "$2" ;;
    down) [ $# -eq 2 ] || { usage; return $?; }; cmd_down "$2" ;;
    __worker)
      [ $# -eq 3 ] || return 2
      local dir="$2" token="$3"
      [[ "$token" =~ ^[a-f0-9]{32}$ ]] || return 2
      validate_config "$dir/config.json" || return 1
      worker_loop "$dir/config.json" "$dir"
      ;;
    *) usage; return $? ;;
  esac
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
