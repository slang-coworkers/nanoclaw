#!/usr/bin/env bash
# PostToolUse hook (matcher: Bash), wired for every group: after a command creates a PR, it
# warns the agent when the PR is over PR_SIZE_WARN_LINES non-test lines (lib/pr_size.py). It
# runs after the tool because the warning must never block the PR. The PR is found the way
# pr-auto-map.sh finds it (lib/created-pr.sh): its URL in the tool response, else the open PR
# on the command's head branch. It also starts the shadow scope check of the new PR's hunks.
set -uo pipefail

INPUT=$(cat)
HOOK_DIR=$(dirname "${BASH_SOURCE[0]}")
# shellcheck source=lib/created-pr.sh
. "$HOOK_DIR/lib/created-pr.sh"
[ "$(printf '%s' "$INPUT" | jq -r '.tool_name // ""' 2>/dev/null)" = "Bash" ] || exit 0
COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)
is_pr_create "$COMMAND" || exit 0
URL=$(created_pr_url "$(printf '%s' "$INPUT" | jq -r '.tool_response // empty' 2>/dev/null)" "$COMMAND" \
  "$(printf '%s' "$INPUT" | jq -r '.cwd // empty' 2>/dev/null)")
[ -n "$URL" ] || exit 0

command -v python3 >/dev/null 2>&1 || exit 0
# The shadow scope check (lib/scope_check.py) runs detached, so it never delays the agent.
if [ "$(bash "$HOOK_DIR/lib/decide.sh" --mode scope-check)" != off ]; then
  setsid python3 "$HOOK_DIR/lib/scope_check.py" "$URL" < /dev/null > /dev/null 2>&1 &
fi
python3 "$HOOK_DIR/lib/pr_size.py" "$URL"
