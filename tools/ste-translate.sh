#!/usr/bin/env bash
# ste-translate: rewrite English text in ASD-STE100 style (Simplified Technical
# English), target about 80% compliance. Rules live in
# governance/prompts/ste.md (single source of truth; edit rules there, not here).
#
# Use this to shrink long prompts, specs, and CONTEXT.md files before you feed
# them to a stage agent. Shorter, simpler input text costs fewer tokens.
#
# Usage:
#   tools/ste-translate.sh "some long text"
#   echo "some long text"      | tools/ste-translate.sh
#   tools/ste-translate.sh < some-file.md
#
# Requires: the `copilot` CLI, logged in.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RULES_FILE="$SCRIPT_DIR/../governance/prompts/ste.md"

if [ ! -f "$RULES_FILE" ]; then
  echo "error: rules file not found: $RULES_FILE" >&2
  exit 1
fi

if [ "$#" -gt 0 ]; then
  INPUT="$*"
elif [ ! -t 0 ]; then
  INPUT="$(cat)"
else
  echo "error: give text as an argument, or pipe it in, or redirect a file" >&2
  exit 1
fi

if [ -z "$INPUT" ]; then
  echo "error: input text is empty" >&2
  exit 1
fi

RULES="$(cat "$RULES_FILE")"

PROMPT="$RULES

Task: rewrite the TEXT below using the rules above.
Output only the rewritten text. No preamble, no explanation, no markdown fences.

TEXT:
$INPUT"

# A cheap, fast model is enough for rewriting; this keeps the translation step
# itself low-cost. Change --model if your account does not have this one.
copilot -p "$PROMPT" -s --model claude-haiku-4.5
