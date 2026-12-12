#!/usr/bin/env bash
# PreToolUse hook (matcher: Bash), wired for every group: it refuses a `gh pr create` whose PR would
# change PR_SIZE_BLOCK_LINES (default 200; 0 = off) or more non-test lines, counted with git from the
# command's `--head` branch, else HEAD where it runs, to its `--base`, else the default branch
# (lib/pr_size.py). A size it cannot measure lets the command run: an API create (its base is in a
# request body), no checkout, an unknown base, a git failure. gate-pr-size.sh warns from 100 lines.
set -uo pipefail

INPUT=$(cat)
HOOK_DIR=$(dirname "${BASH_SOURCE[0]}")
# shellcheck source=lib/created-pr.sh
. "$HOOK_DIR/lib/created-pr.sh"
[ "$(printf '%s' "$INPUT" | jq -r '.tool_name // ""' 2>/dev/null)" = "Bash" ] || exit 0
COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)
is_pr_create "$COMMAND" && [[ $COMMAND == *"gh pr create"* ]] || exit 0
# OpenCode's bash tool runs a command in its `workdir` when it names one.
DIR=$(pr_create_dir "$COMMAND" "$(printf '%s' "$INPUT" | jq -r '.tool_input.workdir // .cwd // "."' 2>/dev/null)")
BASE=$(pr_create_arg "$COMMAND" '--base|-B')
HEAD=$(pr_create_arg "$COMMAND" '--head|-H')
case "$BASE$HEAD" in *'$'* | *'`'*) exit 0 ;; esac
[ -n "$DIR" ] || exit 0

command -v python3 >/dev/null 2>&1 || exit 0
HEAD=${HEAD#*:}
python3 "$HOOK_DIR/lib/pr_size.py" --before-create "$DIR" "$BASE" "${HEAD:-HEAD}"
