#!/usr/bin/env bash
# Mint/refresh an OIDC client_credentials token without logging credentials.
set -euo pipefail
umask 077
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/observe.sh"

TOKEN_ENDPOINT=""
CLIENT_ID=""
SECRET_VAR=""
OUT_FILE=""
WATCH=""
SECRET=""
OUT_DIR=""
OUT_NAME=""
TOKEN_PAYLOAD_FILE=""
TOKEN_RESPONSE_FILE=""
TOKEN_OUTPUT_TEMP=""
TOKEN_VALUE=""
TOKEN_LIFETIME=""
REFRESH_DELAY=""
MAX_WATCH_FAILURES=5

usage() {
  echo "Usage: get-token.sh <token-endpoint> <client-id> <secret-env-var> <output-file> [--watch]" >&2
  return 2
}

validate_args() {
  [ "$#" -ge 4 ] && [ "$#" -le 5 ] || { usage; return $?; }
  TOKEN_ENDPOINT="$1"
  CLIENT_ID="$2"
  SECRET_VAR="$3"
  OUT_FILE="$4"
  WATCH="${5:-}"
  [ -z "$WATCH" ] || [ "$WATCH" = "--watch" ] || { usage; return $?; }
  [[ "$SECRET_VAR" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || {
    echo "secret environment variable name is invalid" >&2
    return 1
  }
  [ -n "${!SECRET_VAR:-}" ] || {
    echo "secret environment variable '$SECRET_VAR' is empty or not set" >&2
    return 1
  }
  SECRET="${!SECRET_VAR}"
  [ -n "$CLIENT_ID" ] || { echo "client ID is empty" >&2; return 1; }
  python3 - "$TOKEN_ENDPOINT" <<'PYEOF'
from urllib.parse import urlsplit
import sys

try:
    parts = urlsplit(sys.argv[1])
    valid = (
        parts.scheme in {"http", "https"}
        and bool(parts.hostname)
        and parts.username is None
        and parts.password is None
        and not parts.fragment
    )
    parts.port
except ValueError:
    valid = False
if not valid:
    print("token endpoint must be an HTTP(S) URL without embedded credentials or fragment", file=sys.stderr)
    raise SystemExit(1)
PYEOF
  local endpoint_status=$?
  [ "$endpoint_status" -eq 0 ] || return "$endpoint_status"
  OUT_DIR=$(dirname "$OUT_FILE")
  OUT_NAME=$(basename "$OUT_FILE")
  [ -n "$OUT_NAME" ] && [ "$OUT_NAME" != "." ] && [ "$OUT_NAME" != "/" ] || {
    echo "output file path is invalid" >&2
    return 1
  }
  [ -d "$OUT_DIR" ] || {
    echo "output directory does not exist" >&2
    return 1
  }
  [ ! -L "$OUT_FILE" ] || {
    echo "refusing to write through a symbolic-link output file" >&2
    return 1
  }
  if [ -e "$OUT_FILE" ]; then
    [ -f "$OUT_FILE" ] || {
      echo "output path exists and is not a regular file" >&2
      return 1
    }
  fi
}

safe_endpoint() {
  python3 - "$TOKEN_ENDPOINT" <<'PYEOF'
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

confirm_token_request() {
  local answer endpoint
  if [ ! -t 0 ] || ! exec 9<>/dev/tty 2>/dev/null; then
    echo "refusing token request: an interactive terminal confirmation is required" >&2
    return 1
  fi
  endpoint=$(safe_endpoint)
  printf "Token endpoint: %s\nClient ID: %s\n" "$endpoint" "$CLIENT_ID" >&9
  if [ "$WATCH" = "--watch" ]; then
    printf "This will keep refreshing the token in the background.\n" >&9
  fi
  printf "Confirm this token is for the approved synthetic/lab sandbox? Type YES: " >&9
  read -r answer <&9
  exec 9>&-
  if [ "$answer" != "YES" ]; then
    echo "token request not confirmed; stopping" >&2
    return 1
  fi
}

prepare_runtime() {
  if [ -e "$OUT_FILE" ]; then
    chmod 600 -- "$OUT_FILE" || {
      echo "could not secure permissions on existing output file" >&2
      return 1
    }
  fi
  TOKEN_PAYLOAD_FILE=$(mktemp "$OUT_DIR/.${OUT_NAME}.payload.XXXXXX") || {
    echo "could not create private request file" >&2
    return 1
  }
  TOKEN_RESPONSE_FILE=$(mktemp "$OUT_DIR/.${OUT_NAME}.response.XXXXXX") || {
    cleanup
    echo "could not create private response file" >&2
    return 1
  }
  chmod 600 -- "$TOKEN_PAYLOAD_FILE" "$TOKEN_RESPONSE_FILE" || {
    cleanup
    echo "could not secure private request files" >&2
    return 1
  }
}

cleanup() {
  [ -z "$TOKEN_PAYLOAD_FILE" ] || rm -f -- "$TOKEN_PAYLOAD_FILE"
  [ -z "$TOKEN_RESPONSE_FILE" ] || rm -f -- "$TOKEN_RESPONSE_FILE"
  [ -z "$TOKEN_OUTPUT_TEMP" ] || rm -f -- "$TOKEN_OUTPUT_TEMP"
}

create_request_body() {
  TOKEN_CLIENT_ID="$CLIENT_ID" TOKEN_CLIENT_SECRET="$SECRET" \
    python3 - "$TOKEN_PAYLOAD_FILE" <<'PYEOF'
import os
import sys
from urllib.parse import urlencode

body = urlencode({
    "grant_type": "client_credentials",
    "client_id": os.environ["TOKEN_CLIENT_ID"],
    "client_secret": os.environ["TOKEN_CLIENT_SECRET"],
})
with open(sys.argv[1], "w", encoding="ascii") as output:
    output.write(body)
PYEOF
  local result=$?
  [ "$result" -eq 0 ] || return "$result"
  chmod 600 -- "$TOKEN_PAYLOAD_FILE" || return 1
}

parse_token_response() {
  python3 - "$TOKEN_RESPONSE_FILE" <<'PYEOF'
import base64
import binascii
import json
import math
import sys
import time

try:
    with open(sys.argv[1], encoding="utf-8") as source:
        response = json.load(source)
    token = response.get("access_token") if isinstance(response, dict) else None
    if not isinstance(token, str) or not token or token.strip() != token:
        raise ValueError()
    if any(ord(char) < 33 or ord(char) > 126 for char in token):
        raise ValueError()
    if "expires_in" in response:
        lifetime = response["expires_in"]
        if isinstance(lifetime, bool) or not isinstance(lifetime, (int, float)):
            raise ValueError()
        lifetime = float(lifetime)
        if not math.isfinite(lifetime) or lifetime <= 0:
            raise ValueError()
    else:
        lifetime = None
        parts = token.split(".")
        if len(parts) == 3:
            claims = None
            try:
                payload = parts[1] + "=" * (-len(parts[1]) % 4)
                claims = json.loads(base64.urlsafe_b64decode(payload))
            except (ValueError, TypeError, json.JSONDecodeError, binascii.Error):
                pass
            if isinstance(claims, dict) and "exp" in claims:
                exp = claims["exp"]
                if not isinstance(exp, (int, float)) or isinstance(exp, bool):
                    raise ValueError()
                remaining = float(exp) - time.time()
                if not math.isfinite(remaining) or remaining <= 0:
                    raise ValueError()
                lifetime = remaining
    print(token)
    print("unknown" if lifetime is None else format(lifetime, ".6f"))
except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError):
    raise SystemExit(1)
PYEOF
}

write_token_atomically() {
  local token="$1"
  TOKEN_OUTPUT_TEMP=$(mktemp "$OUT_DIR/.${OUT_NAME}.tmp.XXXXXX") || {
    echo "could not create private output file" >&2
    return 1
  }
  chmod 600 -- "$TOKEN_OUTPUT_TEMP" || {
    echo "could not secure token output permissions" >&2
    return 1
  }
  printf '%s' "$token" > "$TOKEN_OUTPUT_TEMP" || {
    echo "could not write token output" >&2
    return 1
  }
  chmod 600 -- "$TOKEN_OUTPUT_TEMP" || {
    echo "could not secure token output permissions" >&2
    return 1
  }
  if [ -e "$OUT_FILE" ]; then
    [ -f "$OUT_FILE" ] && [ ! -L "$OUT_FILE" ] || {
      echo "output path changed to a non-regular file" >&2
      return 1
    }
    chmod 600 -- "$OUT_FILE" || {
      echo "could not secure permissions on existing output file" >&2
      return 1
    }
  fi
  mv -f -- "$TOKEN_OUTPUT_TEMP" "$OUT_FILE" || {
    echo "could not atomically replace token output" >&2
    return 1
  }
  TOKEN_OUTPUT_TEMP=""
}

mint_once() {
  local http_code curl_rc parsed
  # Control failures must not enter the request retry policy.
  observe_script tools/get-token.sh started || return 125
  create_request_body || return 1
  : > "$TOKEN_RESPONSE_FILE" || {
    echo "could not prepare private token response file" >&2
    return 1
  }
  if http_code=$(curl --silent --max-time 15 --output "$TOKEN_RESPONSE_FILE" \
    --write-out '%{http_code}' --request POST \
    --header 'Content-Type: application/x-www-form-urlencoded' \
    --data-binary "@$TOKEN_PAYLOAD_FILE" -- "$TOKEN_ENDPOINT" 2>/dev/null); then
    curl_rc=0
  else
    curl_rc=$?
  fi
  if [ "$curl_rc" -ne 0 ]; then
    echo "token request transport failure (curl exit $curl_rc)" >&2
    return 1
  fi
  if [[ ! "$http_code" =~ ^2[0-9][0-9]$ ]]; then
    case "$http_code" in
      401|403) echo "token request authentication failure (HTTP $http_code)" >&2 ;;
      *) echo "token request failed (HTTP status $http_code)" >&2 ;;
    esac
    return 1
  fi
  if ! parsed=$(parse_token_response 2>/dev/null); then
    echo "token response is invalid: access_token or lifetime data is malformed" >&2
    return 1
  fi
  TOKEN_VALUE=${parsed%%$'\n'*}
  TOKEN_LIFETIME=${parsed#*$'\n'}
  if [ "$TOKEN_VALUE" = "$parsed" ]; then
    echo "token response is invalid: access_token is missing" >&2
    return 1
  fi
  [ "$TOKEN_LIFETIME" != "unknown" ] || TOKEN_LIFETIME=""
  if [ "$WATCH" = "--watch" ] && [ -z "$TOKEN_LIFETIME" ]; then
    echo "watch mode requires expires_in or a usable JWT exp claim; token was not written" >&2
    return 1
  fi
  if [ -n "$TOKEN_LIFETIME" ]; then
    REFRESH_DELAY=$(python3 - "$TOKEN_LIFETIME" <<'PYEOF'
import sys
print(format(max(0.1, float(sys.argv[1]) * 0.8), ".6f"))
PYEOF
)
  fi
  write_token_atomically "$TOKEN_VALUE" || return 1
  if [ -n "$TOKEN_LIFETIME" ]; then
    echo "token written to $OUT_FILE (usable lifetime ${TOKEN_LIFETIME}s)"
  else
    echo "token written to $OUT_FILE (lifetime unavailable; watch mode is not usable)"
  fi
}

watch_tokens() {
  local failures=0 result
  echo "watch mode: refreshing at 80% of the reported usable lifetime"
  while true; do
    if mint_once; then
      failures=0
      sleep "$REFRESH_DELAY"
    else
      result=$?
      if [ "$result" -eq 125 ]; then
        echo "watch mode stopped: an execution control failed" >&2
        return 1
      fi
      failures=$((failures + 1))
      [ "$failures" -lt "$MAX_WATCH_FAILURES" ] || {
        echo "watch mode stopped after $failures consecutive mint failures" >&2
        return 1
      }
      sleep 10
    fi
  done
}

main() {
  validate_args "$@" || return 1
  confirm_token_request || return 1
  observe_script tools/get-token.sh started || return 1
  prepare_runtime || return 1
  trap cleanup EXIT
  trap 'cleanup; exit 130' INT
  trap 'cleanup; exit 143' TERM
  if [ "$WATCH" = "--watch" ]; then
    watch_tokens
  else
    mint_once
  fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
