#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT

mkdir -p "$TMP/bin" "$TMP/work"
cat > "$TMP/bin/curl" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
printf 'request\n' >> "$FAKE_CURL_CALLS"
if [ "${FAKE_BREAK_RECORDING:-0}" = "1" ]; then
  chmod 644 "$CSBC_RUN_DIR/events.jsonl"
fi
output=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    -o|--output) output="$2"; shift 2 ;;
    -w|--write-out) shift 2 ;;
    *) shift ;;
  esac
done
[ -z "$output" ] || : > "$output"
printf '%s' "${FAKE_HTTP_CODE:-200}"
FAKE
cat > "$TMP/bin/oc" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
if [ "$1" = "whoami" ]; then
  [ "${FAKE_OC_AUTH:-ok}" = "ok" ] || { echo "not logged in" >&2; exit 1; }
  echo test-user
  exit 0
fi
if [ "$1" = "port-forward" ]; then
  printf 'attempt\n' >> "$FAKE_OC_ATTEMPTS"
  if [ "${FAKE_BREAK_RECORDING:-0}" = "1" ]; then
    chmod 644 "$CSBC_RUN_DIR/events.jsonl"
  fi
  if [ "${FAKE_OC_STAY_UP:-0}" = "1" ]; then
    exec sleep 30
  fi
  exit 1
fi
exit 2
FAKE
chmod +x "$TMP/bin/curl" "$TMP/bin/oc"
PATH="$TMP/bin:$PATH"
FAKE_CURL_CALLS="$TMP/work/curl-calls"
export PATH FAKE_CURL_CALLS
CSBC_RUN_DIR=$(PYTHONPATH="$ROOT" python3 -c \
  'from pathlib import Path; import sys; from tools.run_record import RunRecord; print(RunRecord.create(Path(sys.argv[1]), "unit-test").directory)' "$TMP/runs")
CSBC_RUN_ID="${CSBC_RUN_DIR##*/}"
CSBC_STAGE=00_discover
CSBC_TARGET_REF=test-target
CSBC_SCOPE_REF=test-scope
export CSBC_RUN_DIR CSBC_RUN_ID CSBC_STAGE CSBC_TARGET_REF CSBC_SCOPE_REF
unset CSBC_APP_ID CSBC_ASSESSMENT_RUN_ID CSBC_ASSESSMENT_CONTEXT

source "$ROOT/tools/connect.sh"
STATE_ROOT="$TMP/state"
confirm_count=0
confirm_scope() { confirm_count=$((confirm_count + 1)); }
sleep() { :; }

fail() { echo "FAIL: $*" >&2; exit 1; }
write_config() {
  local name="$1" code="$2"
  cat > "$TMP/work/$name.json" <<JSON
{"name":"$name","kind":"direct-url","base_url":"https://target.invalid/health"}
JSON
}

write_config '../escape' 200
if cmd_up "$TMP/work/../escape.json" >/dev/null 2>&1; then
  fail "unsafe name was accepted"
fi
[ "$confirm_count" -eq 0 ] || fail "invalid config reached confirmation"
[ ! -e "$STATE_ROOT" ] || fail "invalid config created state"

printf '%s\n' '{"name":"no-url","kind":"direct-url"}' > "$TMP/work/no-url.json"
if cmd_up "$TMP/work/no-url.json" >/dev/null 2>&1; then
  fail "direct-url without a target URL was accepted"
fi
[ "$confirm_count" -eq 0 ] || fail "missing URL reached confirmation"
[ ! -e "$STATE_ROOT" ] || fail "missing URL created state"

write_config valid 200
FAKE_HTTP_CODE=200
export FAKE_HTTP_CODE
if bash "$ROOT/tools/connect.sh" up "$TMP/work/valid.json" \
    </dev/null >"$TMP/work/confirmation.out" 2>&1; then
  fail "non-interactive connectivity was accepted without confirmation"
fi
grep -q 'interactive terminal confirmation is required' "$TMP/work/confirmation.out" || \
  fail "connectivity confirmation refusal was not reported"
if (unset CSBC_RUN_DIR CSBC_RUN_ID; cmd_up "$TMP/work/valid.json") \
    >"$TMP/work/no-context.out" 2>&1; then
  fail "connectivity without a run context was accepted"
fi
[ ! -e "$FAKE_CURL_CALLS" ] || fail "missing context reached the network helper"
[ ! -e "$STATE_ROOT" ] || fail "missing context created sandbox state"
grep -q 'requires a complete run context' "$TMP/work/no-context.out" || \
  fail "missing context did not report the failed control"
cmd_up "$TMP/work/valid.json" > "$TMP/work/ready.out"
grep -q 'readiness check passed' "$TMP/work/ready.out" || fail "2xx health check was not ready"
[ -f "$STATE_ROOT/valid/config.json" ] || fail "valid configuration was not recorded"

write_config transport 200
FAKE_HTTP_CODE=000
export FAKE_HTTP_CODE
if cmd_up "$TMP/work/transport.json" >"$TMP/work/transport.out" 2>&1; then
  fail "transport failure was reported as success"
fi
grep -q 'transport failure' "$TMP/work/transport.out" || fail "transport failure was not classified"

write_config auth 200
FAKE_HTTP_CODE=401
export FAKE_HTTP_CODE
if cmd_up "$TMP/work/auth.json" >"$TMP/work/auth.out" 2>&1; then
  fail "authentication failure was reported as success"
fi
grep -q 'authentication failure' "$TMP/work/auth.out" || fail "authentication failure was not classified"

write_config notready 200
FAKE_HTTP_CODE=503
export FAKE_HTTP_CODE
if cmd_up "$TMP/work/notready.json" >"$TMP/work/notready.out" 2>&1; then
  fail "unready HTTP response was reported as success"
fi
grep -q 'readiness failure' "$TMP/work/notready.out" || fail "readiness failure was not classified"

FAKE_BREAK_RECORDING=1
export FAKE_BREAK_RECORDING
before=$(wc -l < "$FAKE_CURL_CALLS")
if readiness_check 'https://target.invalid/health' >"$TMP/work/blocked-health.out" 2>&1; then
  fail "readiness continued after a record failure"
fi
[ "$HEALTH_RESULT" = "blocked" ] || fail "control failure was not distinguished from transport failure"
[ "$(wc -l < "$FAKE_CURL_CALLS")" -eq "$((before + 1))" ] || \
  fail "readiness sent another request after recording failed"
chmod 600 "$CSBC_RUN_DIR/events.jsonl"
FAKE_BREAK_RECORDING=0
export FAKE_BREAK_RECORDING

cat > "$TMP/work/injection.json" <<JSON
{"name":"injection","kind":"k8s-port-forward","k8s":{"cli":"oc","namespace":"default","service":"sample; touch $TMP/work/owned","ports":["8080:8080"]}}
JSON
if cmd_up "$TMP/work/injection.json" >"$TMP/work/injection.out" 2>&1; then
  fail "shell metacharacters in a service name were accepted"
fi
[ ! -e "$TMP/work/owned" ] || fail "configuration text was executed"
[ ! -e "$STATE_ROOT/injection" ] || fail "invalid tunnel config created state"

cat > "$TMP/work/k8s.json" <<'JSON'
{"name":"k8s-check","kind":"k8s-port-forward","k8s":{"cli":"oc","namespace":"default","service":"sample","ports":["8080:8080"]}}
JSON
mkdir -p "$TMP/work/k8s-state"
MAX_RETRIES=3
RETRY_DELAY=0
FAKE_OC_ATTEMPTS="$TMP/work/attempts"
export FAKE_OC_ATTEMPTS
if worker_loop "$TMP/work/k8s.json" "$TMP/work/k8s-state" >/dev/null 2>&1; then
  fail "failed tunnel worker returned success"
fi
[ "$(wc -l < "$FAKE_OC_ATTEMPTS" | tr -d ' ')" -eq 3 ] || fail "tunnel retries were not bounded"

: > "$FAKE_OC_ATTEMPTS"
FAKE_BREAK_RECORDING=1
export FAKE_BREAK_RECORDING
if worker_loop "$TMP/work/k8s.json" "$TMP/work/k8s-state" >"$TMP/work/blocked-worker.out" 2>&1; then
  fail "tunnel worker ignored a record failure"
fi
[ "$(wc -l < "$FAKE_OC_ATTEMPTS")" -eq 1 ] || fail "tunnel retried after recording failed"
chmod 600 "$CSBC_RUN_DIR/events.jsonl"
FAKE_BREAK_RECORDING=0
export FAKE_BREAK_RECORDING

mkdir -p "$STATE_ROOT/unrelated"
printf '%s %s\n' "$$" "0123456789abcdef0123456789abcdef" > "$STATE_ROOT/unrelated/pid"
if cmd_down unrelated >"$TMP/work/down.out" 2>&1; then
  fail "down accepted a PID that is not this run's worker"
fi
grep -q 'refusing to stop' "$TMP/work/down.out" || fail "unowned PID refusal was not reported"
kill -0 "$$" 2>/dev/null || fail "down stopped the test process"

sleep() { command sleep "$@"; }
FAKE_OC_STAY_UP=1
export FAKE_OC_STAY_UP
WORKER_PID=""
WORKER_TOKEN=""
WORKER_DIR="$TMP/work/owned-worker"
mkdir -p "$WORKER_DIR"
cp "$TMP/work/k8s.json" "$WORKER_DIR/config.json"
cleanup_test() {
  if [ -f "$WORKER_DIR/pid" ] && read_pidfile "$WORKER_DIR" &&
      pid_is_owned "$PID_VALUE" "$TOKEN_VALUE" "$WORKER_DIR"; then
    stop_owned_worker "$PID_VALUE" "$TOKEN_VALUE" "$WORKER_DIR" >/dev/null
  fi
  rm -rf -- "$TMP"
}
trap cleanup_test EXIT
start_worker "$WORKER_DIR" >"$TMP/work/start.out"
pid_is_owned "$WORKER_PID" "$WORKER_TOKEN" "$WORKER_DIR" || fail "started worker ownership was not verified"
if pid_is_owned "$WORKER_PID" "00000000000000000000000000000000" "$WORKER_DIR"; then
  fail "worker accepted an incorrect run token"
fi
stop_owned_worker "$WORKER_PID" "$WORKER_TOKEN" "$WORKER_DIR" >"$TMP/work/stop.out"
[ ! -e "$WORKER_DIR/pid" ] || fail "owned worker PID file remained after stop"
if pid_is_owned "$WORKER_PID" "$WORKER_TOKEN" "$WORKER_DIR"; then
  fail "owned worker remained alive after stop"
fi

echo "PASS: connect config validation, readiness classification, bounded retries, and owned-process stop gate"
