#!/usr/bin/env bash

_stage_observe() {
  if [ -z "${CSBC_RUN_DIR:-}" ] || [ -z "${CSBC_RUN_ID:-}" ]; then
    echo "Stage observability requires a complete run context; stopping." >&2
    return 1
  fi
  local recorder
  recorder="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/run_record.py" || return 1
  python3 "$recorder" stage "$@" || {
    echo "Stage observability failed; stopping before further actions." >&2
    return 1
  }
}

stage_enter() {
  if [ "$#" -lt 1 ] || [ "$#" -gt 9 ]; then
    echo "stage_enter requires a stage and up to eight evidence references." >&2
    return 1
  fi
  local stage="$1"
  shift
  _stage_observe "$stage" started "$@"
}

stage_exit() {
  if [ "$#" -lt 2 ] || [ "$#" -gt 10 ]; then
    echo "stage_exit requires a stage, an exit status and up to eight evidence references." >&2
    return 1
  fi
  case "$2" in
    completed|failed|blocked) ;;
    *)
      echo "stage_exit status must be completed, failed or blocked." >&2
      return 1
      ;;
  esac
  _stage_observe "$@"
}
