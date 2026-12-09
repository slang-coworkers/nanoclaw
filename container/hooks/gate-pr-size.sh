#!/usr/bin/env bash
# PostToolUse hook (matcher: Bash), wired for every group: after a command creates a PR, it
# warns the agent when the PR is over PR_SIZE_WARN_LINES non-test lines (lib/pr_size.py). It
# runs after the tool because the warning must never block the PR. The PR is found the way
# pr-auto-map.sh finds it (lib/created-pr.sh): its URL in the tool response.
set -uo pipefail

INPUT=$(cat)
HOOK_DIR=$(dirname "${BASH_SOURCE[0]}")
# shellcheck source=lib/created-pr.sh
. "$HOOK_DIR/lib/created-pr.sh"
[ "$(printf '%s' "$INPUT" | jq -r '.tool_name // ""' 2>/dev/null)" = "Bash" ] || exit 0
is_pr_create "$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)" || exit 0
URL=$(created_pr_url "$(printf '%s' "$INPUT" | jq -r '.tool_response // empty' 2>/dev/null)")
[ -n "$URL" ] || exit 0

command -v python3 >/dev/null 2>&1 || exit 0
python3 "$HOOK_DIR/lib/pr_size.py" "$URL"
