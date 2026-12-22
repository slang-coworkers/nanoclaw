#!/usr/bin/env bash
# PreToolUse hook (matcher: Bash and the GitHub MCP tools), wired for every group: a GitHub
# write on an issue or pull request that carries the no-bot label is refused, so the bot posts
# nothing and changes nothing on an item a person held back. The host also stops the item's
# sessions and drops its deliveries; this hook holds for any session that still tries.
#
# The command parsing and the label read live in lib/bot_hold.py; this wrapper only skips tool
# calls that cannot write to an issue or pull request, so python and gh run only when needed.
#
# Stdin: hook JSON with tool_name, tool_input, cwd. Exit 0 = allow, exit 2 = deny with one line
# on stderr. BOT_HOLD_GATE=0 disables.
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
