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
  [ "$(wc -l < "$FAKE_CURL_CALLS")" -eq 1 ] || exit 7
fi
output=""
payload=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --output) output="$2"; shift 2 ;;
    --data-binary) payload="$2"; shift 2 ;;
    --write-out) shift 2 ;;
    *) shift ;;
  esac
done
if [ "${FAKE_CURL_FAIL:-0}" = "1" ]; then
  exit 7
fi
case "$payload" in @*) payload="${payload#@}" ;; esac
[ -z "$output" ] || printf '%s' "${FAKE_BODY:-}" > "$output"
[ -z "$payload" ] || cp -- "$payload" "$FAKE_CAPTURE_REQUEST"
printf '%s' "${FAKE_HTTP_CODE:-200}"
FAKE
chmod +x "$TMP/bin/curl"
PATH="$TMP/bin:$PATH"
FAKE_HTTP_CODE=200
FAKE_BODY='{"access_token":"opaque-test-token","expires_in":120}'
FAKE_CAPTURE_REQUEST="$TMP/work/request-body"
FAKE_CURL_CALLS="$TMP/work/curl-calls"
TEST_SECRET='synthetic-test-only'
export PATH FAKE_HTTP_CODE FAKE_BODY FAKE_CAPTURE_REQUEST FAKE_CURL_CALLS TEST_SECRET
CSBC_RUN_DIR=$(PYTHONPATH="$ROOT" python3 -c \
  'from pathlib import Path; import sys; from tools.run_record import RunRecord; print(RunRecord.create(Path(sys.argv[1]), "unit-test").directory)' "$TMP/runs")
CSBC_RUN_ID="${CSBC_RUN_DIR##*/}"
CSBC_STAGE=00_discover
CSBC_TARGET_REF=test-target
CSBC_SCOPE_REF=test-scope
export CSBC_RUN_DIR CSBC_RUN_ID CSBC_STAGE CSBC_TARGET_REF CSBC_SCOPE_REF
unset CSBC_APP_ID CSBC_ASSESSMENT_RUN_ID CSBC_ASSESSMENT_CONTEXT

source "$ROOT/tools/get-token.sh"
confirm_token_request() { :; }
fail() { echo "FAIL: $*" >&2; exit 1; }

OUT="$TMP/work/token"
printf 'old-token' > "$OUT"
chmod 644 "$OUT"
if bash "$ROOT/tools/get-token.sh" 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$OUT" \
    </dev/null >"$TMP/work/confirmation.out" 2>&1; then
  fail "non-interactive token request was accepted without confirmation"
fi
grep -q 'interactive terminal confirmation is required' "$TMP/work/confirmation.out" || \
  fail "token confirmation refusal was not reported"
[ ! -e "$FAKE_CAPTURE_REQUEST" ] || fail "token issuer was called before confirmation"
if (unset CSBC_RUN_DIR CSBC_RUN_ID
    main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$OUT") \
    >"$TMP/work/no-context.out" 2>&1; then
  fail "token request without a run context was accepted"
fi
[ ! -e "$FAKE_CURL_CALLS" ] || fail "missing context reached the token request"
[ "$(cat "$OUT")" = "old-token" ] || fail "missing context changed the token"
[ "$(stat -c '%a' "$OUT")" = "644" ] || fail "missing context changed output permissions"
if compgen -G "$TMP/work/.token.*" >/dev/null; then
  fail "missing context created request files"
fi
if output=$(main 'https://issuer.invalid/token?client=lab' 'test-client' TEST_SECRET "$OUT" 2>&1); then
  :
else
  fail "valid opaque token response failed: $output"
fi
[ "$(cat "$OUT")" = "opaque-test-token" ] || fail "opaque access token was not written"
[ "$(python3 -c 'import os,sys; print(oct(os.stat(sys.argv[1]).st_mode & 0o777))' "$OUT")" = "0o600" ] || \
  fail "existing token file was not owner-only"
grep -q 'client_secret=synthetic-test-only' "$FAKE_CAPTURE_REQUEST" || fail "request did not include encoded fake secret"
[[ "$output" != *"synthetic-test-only"* ]] || fail "secret appeared in command output"
[[ "$output" != *"opaque-test-token"* ]] || fail "access token appeared in command output"
if compgen -G "$TMP/work/.token.tmp.*" >/dev/null; then
  fail "atomic output temporary file was left behind"
fi

FAKE_HTTP_CODE=401
FAKE_BODY='{"error":"unauthorized","detail":"synthetic-test-only"}'
export FAKE_HTTP_CODE FAKE_BODY
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$OUT" 2>&1); then
  fail "HTTP 401 was reported as success"
fi
[[ "$output" == *"authentication failure"* ]] || fail "HTTP 401 was not classified"
[[ "$output" != *"synthetic-test-only"* ]] || fail "error body leaked the fake secret"
[ "$(cat "$OUT")" = "opaque-test-token" ] || fail "HTTP failure replaced the previous token"

FAKE_HTTP_CODE=200
FAKE_BODY='{"token_type":"Bearer"}'
export FAKE_HTTP_CODE FAKE_BODY
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/missing" 2>&1); then
  fail "response without access_token was accepted"
fi
[ ! -e "$TMP/work/missing" ] || fail "invalid response created token output"

FAKE_BODY='{"access_token":"opaque-without-lifetime"}'
export FAKE_BODY
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/one-shot" 2>&1); then
  [[ "$output" == *"lifetime unavailable"* ]] || fail "missing lifetime was not disclosed"
  [ "$(cat "$TMP/work/one-shot")" = "opaque-without-lifetime" ] || fail "one-shot opaque token was rejected"
else
  fail "one-shot token without lifetime was rejected"
fi

FAKE_BODY='{"access_token":"opaque-bad-expiry","expires_in":"soon"}'
export FAKE_BODY
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/bad-expiry" 2>&1); then
  fail "invalid expires_in was accepted"
fi
[ ! -e "$TMP/work/bad-expiry" ] || fail "invalid lifetime created token output"

FAKE_CURL_FAIL=1
export FAKE_CURL_FAIL
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/transport" 2>&1); then
  fail "curl transport failure was accepted"
fi
[[ "$output" == *"transport failure"* ]] || fail "token transport failure was not classified"
[ ! -e "$TMP/work/transport" ] || fail "transport failure created token output"
FAKE_CURL_FAIL=0
export FAKE_CURL_FAIL

FAKE_BODY='{"access_token":"opaque-without-lifetime"}'
export FAKE_BODY
(
  validate_args 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/watch-token" --watch
  prepare_runtime
  trap cleanup EXIT
  if mint_once >"$TMP/work/watch.out" 2>&1; then
    exit 1
  fi
  grep -q 'requires expires_in' "$TMP/work/watch.out"
  [ ! -e "$TMP/work/watch-token" ]
) || fail "watch mode accepted a token without usable lifetime"

FAKE_BODY=$(python3 - <<'PY'
import base64
import json
import time

payload = base64.urlsafe_b64encode(
    json.dumps({"exp": time.time() + 120}).encode()
).decode().rstrip("=")
print(json.dumps({"access_token": f"header.{payload}.signature"}))
PY
)
export FAKE_BODY
(
  validate_args 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/jwt-token" --watch
  prepare_runtime
  trap cleanup EXIT
  mint_once >"$TMP/work/jwt.out" 2>&1
  python3 - "$TOKEN_LIFETIME" "$REFRESH_DELAY" <<'PY'
import sys
assert 0 < float(sys.argv[2]) < float(sys.argv[1]) <= 120
PY
) || fail "watch mode rejected a JWT with a usable expiry"

FAKE_BODY='{"access_token":"header.eyJleHAiOjF9.signature"}'
export FAKE_BODY
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/expired" 2>&1); then
  fail "expired JWT was accepted without expires_in"
fi
[ ! -e "$TMP/work/expired" ] || fail "expired JWT created token output"

ln -s "$OUT" "$TMP/work/token-link"
if output=$(main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/token-link" 2>&1); then
  fail "symbolic-link output was accepted"
fi
[[ "$output" == *"symbolic-link"* ]] || fail "symbolic-link refusal was not reported"

(
  : > "$FAKE_CURL_CALLS"
  FAKE_BODY='{"access_token":"watch-first-token","expires_in":120}'
  FAKE_BREAK_RECORDING=1
  export FAKE_BODY FAKE_BREAK_RECORDING
  sleep() { printf 'sleep\n' >> "$TMP/work/watch-sleeps"; }
  if main 'https://issuer.invalid/token' 'test-client' TEST_SECRET "$TMP/work/blocked-watch" --watch \
      >"$TMP/work/blocked-watch.out" 2>&1; then
    fail "watch mode accepted a failed execution control"
  fi
  [ "$(wc -l < "$FAKE_CURL_CALLS")" -eq 1 ] || fail "watch issued a request after recording failed"
  [ "$(wc -l < "$TMP/work/watch-sleeps")" -eq 1 ] || fail "watch retried a failed execution control"
  [ "$(cat "$TMP/work/blocked-watch")" = "watch-first-token" ] || fail "control failure replaced the last token"
  grep -q 'execution control failed' "$TMP/work/blocked-watch.out" || fail "watch did not report control failure"
) || fail "watch did not fail closed between refreshes"

echo "PASS: token HTTP/JSON validation, opaque tokens, expiry handling, atomic output, permissions, and secret redaction"
