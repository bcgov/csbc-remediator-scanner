#!/usr/bin/env bash
# Fixed metadata only. Never pass script arguments, output, or credentials.
observe_script() {
  if [ "${1:-}" = "tools/recon.sh" ] &&
      [ -z "${CSBC_RUN_DIR:-}" ] && [ -z "${CSBC_RUN_ID:-}" ]; then
    return 0
  fi
  if [ -z "${CSBC_RUN_DIR:-}" ] || [ -z "${CSBC_RUN_ID:-}" ]; then
    echo "Observability requires a complete run context; stopping before further actions." >&2
    return 1
  fi
  local recorder
  recorder="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/run_record.py" || return 1
  python3 "$recorder" script "$1" "$2" || {
    echo "Observability failed; stopping before further actions." >&2
    return 1
  }
}

# Stdin must be reviewed structured metadata, never raw traffic or tool output.
observe_http() {
  if [ -z "${CSBC_RUN_DIR:-}" ] || [ -z "${CSBC_RUN_ID:-}" ]; then
    echo "HTTP observability requires a complete run context; stopping." >&2
    return 1
  fi
  local recorder
  recorder="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/run_record.py" || return 1
  python3 "$recorder" http --run-dir "$CSBC_RUN_DIR" --run-id "$CSBC_RUN_ID" || {
    echo "HTTP observability failed; stopping before further actions." >&2
    return 1
  }
}
