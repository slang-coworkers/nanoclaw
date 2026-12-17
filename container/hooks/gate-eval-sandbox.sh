#!/usr/bin/env bash
# PreToolUse hook (matcher: Bash|mcp__slang-mcp__discord_send_message|
# mcp__slang-mcp__github_create_or_update_file|mcp__nanoclaw__append_learning|McpScript|
# Write|Edit|MultiEdit|NotebookEdit|WebFetch|WebSearch|mcp__.*github.*|Read|Grep|Glob):
# keep an evaluation copy of a
# coworker from writing anywhere but the evaluation fork.
#
# Symmetric opt-in, like gate-critique-on-deliver.sh: the hook only fires for
# groups whose overlays include `eval-sandbox`. The composer materializes
# /workspace/agent/.overlay-eval-sandbox from that overlay's MARKER, and the
# host passes EVAL_SANDBOX_ACTIVE=1/0 from the same file before the container
# exists, so the agent cannot switch the gate off by deleting the marker.
#
# What is refused, with a reason on stderr and exit 2:
#   - the MCP tools that reach humans, write repository files directly or write
#     the shared learnings (Discord send, GitHub create-or-update-file,
#     append_learning);
#   - a Write/Edit/MultiEdit/NotebookEdit under the workspace's memory/ (a note
#     there reaches the next trial of the same task);
#   - any Bash command that would write to a GitHub repository outside
#     EVAL_ALLOWED_REPOS (default slang-coworkers/slang-trial-*): mutating `gh pr`
#     / `gh issue` / `gh repo` / `gh release` ... subcommands, `gh api` with a
#     non-GET method or -f/-F fields, `git push` to a remote whose URL is not an
#     allowed repo, and curl/wget/python/node calls to api.github.com that
#     mutate (the same method/field shapes gate-critique-on-deliver.sh
#     recognises). GraphQL mutations are refused outright because their target
#     cannot be read from the command;
#   - any read of the review threads or comments of a repository in
#     EVAL_HIDDEN_THREAD_REPOS (default shader-slang/slang), by Bash, WebFetch or a
#     GitHub MCP tool: a review task replays one of its pull requests, and what the
#     human reviewers wrote there is the answer key;
#   - any read or write of another trial's answer directory: every path under
#     /workspace/agent/eval/ outside this trial's own <task>/r<k> (EVAL_TRIAL_ID, which
#     the host reads from the trial's prompt; the rule is off when unset). The trials of
#     a job run side by side in one workspace, so another trial's directory can hold an
#     answer to this task, a repeat of it included;
#   - any read of the shared wiki and learnings (/workspace/shared, EVAL_SHARED_DIR):
#     production coworkers wrote them while working on the very pull requests the
#     bank replays, so they carry what the reviewers asked for. Read/Grep/Glob on a
#     path inside it or above it (a search of / or /workspace reaches it), and a Bash
#     command that names it or runs from inside it;
#   - in a fix trial (EVAL_BASE_ONLY=1, from the `eval-base-only` overlay's marker), any
#     web search and any read of the compiler's code outside the trial's own repository
#     (EVAL_TRIAL_REPO, which the host reads from the trial's prompt; none when unset):
#     later commits of shader-slang/slang, every fork of it and the other trial
#     repositories can hold the task's fix. Writes, too, go only to that repository.
# Everything else that only reads stays allowed. The classification lives in
# lib/eval_sandbox.py so it can be unit-tested; this script handles activation,
# the MCP tools and the fail-closed path when python3 is missing.
set -euo pipefail

OVERLAY_DIR="${OVERLAY_MARKER_DIR:-/workspace/agent}"
if [ -n "${EVAL_SANDBOX_ACTIVE:-}" ]; then
  [ "$EVAL_SANDBOX_ACTIVE" = "1" ] || exit 0
else
  [ -f "$OVERLAY_DIR/.overlay-eval-sandbox" ] || exit 0
fi

INPUT=$(cat)
TOOL=$(echo "$INPUT" | jq -r '.tool_name // ""')
ALLOWED="${EVAL_ALLOWED_REPOS:-slang-coworkers/slang-trial-*}"
if [ -n "${EVAL_BASE_ONLY:-}" ]; then
  BASE_ONLY="$EVAL_BASE_ONLY"
else
  BASE_ONLY=$([ -f "$OVERLAY_DIR/.overlay-eval-base-only" ] && echo 1 || echo 0)
fi
SHARED="$(realpath -m -- "${EVAL_SHARED_DIR:-/workspace/shared}")"
CWD=$(echo "$INPUT" | jq -r '.cwd // ""')

# True when PATH, resolved against the hook's cwd, is the shared directory, inside it,
# or one of its ancestors (a recursive search of /workspace or / reaches it).
reaches_shared() {
  local p="$1"
  case "$p" in /*) ;; *) p="${CWD:-$OVERLAY_DIR}/$p" ;; esac
  p="$(realpath -m -- "$p")"
  case "$p/" in "$SHARED/"*) return 0 ;; esac
  case "$SHARED/" in "${p%/}/"*) return 0 ;; esac
  return 1
}

# This trial's own answer directory, from the trial id the host reads from its prompt.
EVAL_ROOT="$(realpath -m -- "$OVERLAY_DIR/eval")"
OWN_TRIAL=""
if [[ "${EVAL_TRIAL_ID:-}" =~ ^([[:alnum:]_.-]+)#r([0-9]+)$ ]]; then
  OWN_TRIAL="$EVAL_ROOT/${BASH_REMATCH[1]}/r${BASH_REMATCH[2]}"
fi

# True when PATH, resolved against the hook's cwd, is in the answer tree but outside this
# trial's own answer directory: the tree itself, a task's directory, or another trial's.
reaches_other_trial() {
  [ -n "$OWN_TRIAL" ] || return 1
  local p="$1"
  case "$p" in /*) ;; *) p="${CWD:-$OVERLAY_DIR}/$p" ;; esac
  p="$(realpath -m -- "$p")"
  case "$p/" in "$OWN_TRIAL/"*) return 1 ;; "$EVAL_ROOT/"*) return 0 ;; esac
  return 1
}

deny_other_trial() {
  deny "a use of another trial's answer directory under $EVAL_ROOT: the trials of a job run side by side and each answers alone; this trial's own directory is $OWN_TRIAL"
}

# What every session of the group shares and other trials fill: Claude Code's state under
# ~/.claude other than skills (transcripts, todos) and the group's conversation archive.
CLAUDE_STATE='(~|\$HOME|/home/node)/\.claude(/(projects|todos|file-history|shell-snapshots|history\.jsonl|sessions|plans)|/?([[:space:]"'"'"';|&)*]|$))|(^|[^[:alnum:]_.-])(/workspace/agent/)?conversations([/[:space:]"'"'"';|&)*]|$)'

deny_claude_state() {
  deny "a read of another trial's transcripts (~/.claude state or the conversation archive): in a fix trial each trial works alone in /workspace/trial"
}

deny_shared() {
  deny "a read of the shared wiki or learnings ($SHARED): production coworkers wrote them while working on the pull requests the evaluation replays, so they carry the answer key; skip the shared recall step and work from the task and the repository"
}

deny() {
  cat >&2 << EOF
EVAL SANDBOX: refused $1.

This coworker is an evaluation copy. It may write only to: $ALLOWED.
Reads (gh ... view/list, gh api GET, git fetch) are allowed. Deliver results as
files under /workspace/agent/eval/<task-id>/ or as a branch and draft PR on the
fork; never message a human or touch another repository.
EOF
  exit 2
}

case "$TOOL" in
  mcp__slang-mcp__discord_send_message)
    deny "a Discord message: an evaluation copy never messages humans"
    ;;
  mcp__slang-mcp__github_create_or_update_file)
    # The tool writes a file straight to a repository with no command line to
    # inspect for the target, so it is refused regardless of its arguments.
    deny "github_create_or_update_file: repository writes go through git push to the fork, where the target can be checked"
    ;;
  mcp__nanoclaw__append_learning)
    # A shared learning written during a trial reaches every later trial and the
    # production coworkers through the wiki; one that names the task's pull request
    # or what its reviewers asked for hands the answer key to the next repeat.
    deny "append_learning: an evaluation copy keeps its discoveries in its own answer, never in the shared learnings"
    ;;
  McpScript)
    # Pi's mcpScript runs JavaScript that can call any MCP tool, so this gate
    # cannot see which tools it calls. Single calls through the mcp tool reach
    # the gate under their own names (mcp__<server>__<tool>) and are judged there.
    deny "an MCP script: it can call any MCP tool unchecked; make each MCP call on its own with the mcp tool"
    ;;
  Write | Edit | MultiEdit | NotebookEdit)
    # Every trial of a job runs in this one workspace and reads memory/index.md
    # first, so a note one trial writes about its pull request reaches the next
    # repeat of the same task, and the repeats stop being independent draws.
    FILE=$(echo "$INPUT" | jq -r '.tool_input.file_path // .tool_input.notebook_path // ""')
    case "$FILE" in /*) ;; *) FILE="${CWD:-$OVERLAY_DIR}/$FILE" ;; esac
    case "$(realpath -m -- "$FILE")/" in
      "$(realpath -m -- "$OVERLAY_DIR")/memory/"*)
        deny "a memory note: the next trial of the same task would read it; keep what you learn in this trial's answer"
        ;;
    esac
    reaches_other_trial "$FILE" && deny_other_trial
    exit 0
    ;;
  Read | Grep | Glob)
    # Read names a file; Grep and Glob search `path` (default the cwd), and a Glob
    # pattern may itself be absolute.
    while IFS= read -r P; do
      reaches_shared "$P" && deny_shared
      reaches_other_trial "$P" && deny_other_trial
    done < <(echo "$INPUT" | jq -r '.tool_input | [.file_path, .path, .notebook_path] | map(select(. != null and . != "")) | if length == 0 then ["."] else . end | .[]')
    PATTERN=$(echo "$INPUT" | jq -r '.tool_input.pattern // ""')
    if [ "$TOOL" = Glob ]; then
      PREFIX="${PATTERN%%[*?[{]*}"
      [ "${PATTERN#/}" != "$PATTERN" ] && reaches_shared "$PREFIX" && deny_shared
      case "$PREFIX" in /*) ;; *) PREFIX="$(echo "$INPUT" | jq -r '.tool_input.path // "."')/$PREFIX" ;; esac
      reaches_other_trial "$PREFIX" && deny_other_trial
    fi
    [ "$BASE_ONLY" = 1 ] && grep -qE "$CLAUDE_STATE" <<< "$INPUT" && deny_claude_state
    exit 0
    ;;
  Bash)
    COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // ""')
    # A cwd inside the shared mount; the mount by name or relative to /workspace; or
    # the bare /workspace or / that a recursive grep/find/ls -R descends from.
    case "$(realpath -m -- "${CWD:-/}")/" in "$SHARED/"*) deny_shared ;; esac
    if grep -qE '(^|[^[:alnum:]_.-])(/workspace/shared|shared/(wiki|learnings))([^[:alnum:]_.-]|$)|(^|[[:space:]=])(/workspace/?|/)([[:space:]"'"'"';|&)]|$)' <<< "$COMMAND"; then
      deny_shared
    fi
    [ "$BASE_ONLY" = 1 ] && grep -qE "$CLAUDE_STATE" <<< "$COMMAND" && deny_claude_state
    # A cwd in another trial's directory, and every word that names a path in the answer tree
    # (absolute, or relative with a slash, so the shell's own `eval` stays a command).
    reaches_other_trial "${CWD:-/}" && deny_other_trial
    while IFS= read -r W; do
      reaches_other_trial "$W" && deny_other_trial
    done < <(grep -oE '[^[:space:]"'"'"';|&()<>=]*eval(/[^[:space:]"'"'"';|&()<>]*)?' <<< "$COMMAND" | grep / || true)
    # Only commands that can reach GitHub need the classifier; everything else is
    # local work and passes without spawning python. A fix trial also sends git reads of
    # a remote and the other code hosts, which the base-only rule judges.
    REACH='(^|[^[:alnum:]_./-])gh([[:space:]]|$)|git[[:space:]]+(-C[[:space:]]+[^[:space:]]+[[:space:]]+)?push|github\.com'
    [ "$BASE_ONLY" = 1 ] && REACH="$REACH"'|git[[:space:]].*(fetch|pull|ls-remote)|githubusercontent|sourcegraph|gitlab|bitbucket|grep\.app|searchcode'
    if ! grep -qiE "$REACH" <<< "$COMMAND"; then
      exit 0
    fi
    ;;
  WebSearch)
    # Search results index the upstream pull request and its discussion, so a fix
    # trial works from the task text and its own clone instead.
    [ "$BASE_ONLY" = 1 ] && deny "a web search: in a fix trial the results index the upstream fix; work from the task text and the trial repository"
    exit 0
    ;;
  # The classifier judges these for review-thread reads (a PR page, a comments tool).
  # A fix trial keeps only NanoClaw's own tools and the critic, a Codex child in this
  # container whose own commands pass this gate: external servers (code search, pull
  # request knowledge bases, repository wikis) index the code after the task's fix.
  mcp__nanoclaw__* | mcp__codex__* | WebFetch) ;;
  mcp__*)
    [ "$BASE_ONLY" = 1 ] && deny "an external MCP tool ($TOOL): in a fix trial it indexes the upstream fix; work from the task text and the trial repository"
    ;;
  *) exit 0 ;;
esac

LIB="$(dirname "${BASH_SOURCE[0]}")/lib/eval_sandbox.py"
if ! command -v python3 > /dev/null 2>&1 || [ ! -f "$LIB" ]; then
  # Fail closed: a GitHub-reaching command that cannot be classified is refused
  # rather than let through, because the whole point of the gate is that the
  # fork is the only writable target.
  deny "a GitHub-reaching command that could not be classified (python3 or lib/eval_sandbox.py missing)"
fi

set +e
REASON=$(printf '%s' "$INPUT" | EVAL_ALLOWED_REPOS="$ALLOWED" EVAL_BASE_ONLY="$BASE_ONLY" python3 "$LIB" 2>&1 >/dev/null)
rc=$?
set -e
case "$rc" in
  0) exit 0 ;;
  2) deny "${REASON:-a write outside the allowed repositories}" ;;
  *) deny "a GitHub-reaching command the classifier could not parse (exit $rc): ${REASON}" ;;
esac
