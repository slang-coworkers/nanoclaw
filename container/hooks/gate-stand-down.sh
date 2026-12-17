#!/usr/bin/env bash
# PreToolUse hook (matcher: mcp__nanoclaw__send_message): when a message sends work to another
# coworker on a GitHub issue or pull request thread (gh-issue-<owner/repo>-<n> or
# gh-pr-<owner/repo>-<n>), ask the decision model what work the live thread lets the bot do:
# stand_down, limit or go_ahead (lib/stand-down.sh, workflow stand-down).
#
# Only an explicit stand-down holds the bot back. The routing text says so too, but an agent's
# memory can override skill text, and a hook runs whatever the agent remembers. The call runs
# detached and decide.sh logs the answer with the outcome "dispatched", for comparison with what
# the agents did. The hook only records: it never blocks or delays a send, in any mode.
set -u

INPUT=$(cat)
DIR=$(dirname "${BASH_SOURCE[0]}")
[ "$(bash "$DIR/lib/decide.sh" --mode stand-down)" = off ] && exit 0

TO=$(jq -r '.tool_input.to // "" | strings' <<< "$INPUT" 2>/dev/null)
THREAD=$(jq -r '.tool_input.thread_id // "" | strings' <<< "$INPUT" 2>/dev/null)
THREAD=${THREAD:-${NANOCLAW_SESSION_THREAD_ID:-}}
# A send to the parent, or with no destination, answers the current conversation: it starts no work.
[ -n "$TO" ] && [ "$TO" != parent ] || exit 0
[[ "$THREAD" =~ ^gh-(issue|pr)-([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)-([0-9]+)$ ]] || exit 0

setsid bash "$DIR/lib/stand-down.sh" "${BASH_REMATCH[2]}" "${BASH_REMATCH[3]}" dispatched \
  < /dev/null > /dev/null 2>&1 &
exit 0
