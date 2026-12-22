#!/usr/bin/env bash
# PreToolUse hook (Bash and the GitHub MCP tools), wired for every group: a GitHub write on an
# issue or pull request that has the no-bot label is refused (lib/bot_hold.py). This wrapper skips
# calls that cannot write to one, so python and gh run only when needed. BOT_HOLD_GATE=0 disables.
set -uo pipefail

[ "${BOT_HOLD_GATE:-1}" = "0" ] && exit 0

INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // ""' 2>/dev/null || true)

case "$TOOL" in
  Bash)
    CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null || true)
    grep -qE '(^|[^[:alnum:]_.-])gh[[:space:]]+(issue|pr|api)([[:space:]]|$)' <<< "$CMD" || exit 0
    ;;
  mcp__github__*) ;;
  *) exit 0 ;;
esac

printf '%s' "$INPUT" | python3 "$(dirname "${BASH_SOURCE[0]}")/lib/bot_hold.py"
