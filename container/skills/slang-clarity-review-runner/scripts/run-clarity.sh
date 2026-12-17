#!/usr/bin/env bash
# Reviewer C — clarity review.
#
# Top-level entry for the slang-clarity-review skill. Wraps shader-slang/slang's
# repo-local clarity-review pipeline (the seven `.claude/skills/slang-review-*`
# skills added in shader-slang/slang#11340, entry point
# `slang-review-clarity-workflow`) the same byte-equivalent way the sibling
# `slang-pr-review-runner` skill wraps `REVIEW.md` for Reviewer A.
#
# Selects the input mode (pr/branch/patch), prepares the slang/ checkout
# accordingly, then invokes the inner `claude` CLI to run the clarity pipeline
# and emit the canonical candidate file as `clarity-review.md`. It deliberately
# does NOT run `slang-review-post-github` — posting (if any) is owned by the
# wrapping /slang-pr-review workflow + slang-pr-review-runner's post-review.sh,
# COMMENT-state only.
#
# Usage:
#   run-clarity.sh --mode pr     --pr <N>        --repo <owner/repo> [--since <sha>] [--max-budget-usd $]
#   run-clarity.sh --mode branch --branch <ref>  --repo <owner/repo>
#   run-clarity.sh --mode patch  --patch <path>  [--base <ref>]
#   run-clarity.sh ... --detach
#
# Patch mode applies the patch on top of --base (default origin/master), so a
# caller can review a change at the commit it was written against.
#
# With --detach the run starts in its own session through the sibling
# slang-pr-review-runner's scripts/detach.sh and this script prints the run
# directory and returns at once; that skill's scripts/wait-run.sh <run-dir>
# blocks until <run-dir>/exit-status appears and exits with the run's code.
#
# Output: <run_dir>/clarity-review.md  (the canonical clarity candidates file,
#         verbatim — same lower-bar clarity feedback upstream would post).
#
# Divergences from upstream's slang-review-clarity-workflow (intentional):
#   - `gh` not `gh.exe` (we are Linux, not WSL/Windows).
#   - Skips step 11 (`slang-review-post-github`); we never post from here.
#
# Inner CLI: the sibling skill's scripts/review-engine.sh chooses it, the same
# way it does for Reviewer A. In an open-weights group (NANOCLAW_MODEL_WEIGHTS=
# open) the same prompt and allowlist go to the sibling's
# scripts/opencode-review.py, which runs them on OpenCode with the group's
# model (OPENCODE_MODEL) and writes the same clarity-review.md and
# tool-uses.jsonl; --model may only name that model there. Every other group
# runs `claude`.

set -euo pipefail
# ~/.local/bin is the fallback slang-pr-review-runner's install.sh uses when the
# environment ships no claude CLI; it goes last so the NanoClaw image's
# /pnpm/claude is the one run (same order as compose-and-run.sh).
export PATH="$PATH:$HOME/.local/bin"

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="${REPO_ROOT:-/workspace/agent/slang}"

MODE=""
PR_NUMBER=""
BRANCH_REF=""
BRANCH_BASE="origin/master"
PATCH_FILE=""
SINCE=""
REPO=""
MAX_BUDGET_USD="${CLARITY_MAX_BUDGET_USD:-30}"
MAX_TURNS="${CLARITY_MAX_TURNS:-500}"
MODEL="${CLARITY_MODEL:-${ANTHROPIC_DEFAULT_OPUS_MODEL:-opus}}"
MODEL_GIVEN=0
DETACH=0
# Every flag except --detach is kept so the detached re-exec sees the same
# request this invocation validated.
RUN_ARGS=()

while (($#)); do
  case "$1" in
    --detach) DETACH=1; shift; continue ;;
    -h|--help) sed -n '2,41p' "$0"; exit 0 ;;
    --mode|--pr|--branch|--base|--patch|--since|--repo|--max-budget-usd|--max-turns|--model)
      [ $# -ge 2 ] || { echo "error: $1 needs a value" >&2; exit 1; }
      RUN_ARGS+=("$1" "$2") ;;
  esac
  case "$1" in
    --mode) MODE="$2"; shift 2 ;;
    --pr) PR_NUMBER="$2"; shift 2 ;;
    --branch) BRANCH_REF="$2"; shift 2 ;;
    --base) BRANCH_BASE="$2"; shift 2 ;;
    --patch) PATCH_FILE="$2"; shift 2 ;;
    --since) SINCE="$2"; shift 2 ;;
    --repo) REPO="$2"; shift 2 ;;
    --max-budget-usd) MAX_BUDGET_USD="$2"; shift 2 ;;
    --max-turns) MAX_TURNS="$2"; shift 2 ;;
    --model) MODEL="$2"; MODEL_GIVEN=1; shift 2 ;;
    *) echo "error: unknown flag $1" >&2; exit 1 ;;
  esac
done

# --- Validate inputs -------------------------------------------------------

[ -n "$MODE" ] || { echo "error: --mode pr|branch|patch required" >&2; exit 1; }
[ -z "$SINCE" ] || [ "$MODE" = pr ] || { echo "error: --since is for pr mode only" >&2; exit 1; }

case "$MODE" in
  pr)
    [ -n "$PR_NUMBER" ] || { echo "error: --pr <N> required for pr mode" >&2; exit 1; }
    [ -n "$REPO" ] || { echo "error: --repo <owner/repo> required for pr mode" >&2; exit 1; }
    ;;
  branch)
    [ -n "$BRANCH_REF" ] || { echo "error: --branch <ref> required for branch mode" >&2; exit 1; }
    [ -n "$REPO" ] || { echo "error: --repo <owner/repo> required for branch mode" >&2; exit 1; }
    ;;
  patch)
    [ -n "$PATCH_FILE" ] || { echo "error: --patch <path> required for patch mode" >&2; exit 1; }
    [ -f "$PATCH_FILE" ] || { echo "error: patch file not found: $PATCH_FILE" >&2; exit 1; }
    ;;
  *)
    echo "error: --mode must be pr | branch | patch (got: $MODE)" >&2
    exit 1
    ;;
esac

# Reviewer A's skill is installed beside this one; Reviewer C borrows its
# engine choice, its dry-run MCP config and its detach.sh / wait-run.sh pair so
# both reviewers run on the same CLI and are started and awaited the same way.
RUNNER_SKILL_DIR="$(cd "$SKILL_DIR/.." && pwd)/slang-pr-review-runner"
[ -d "$RUNNER_SKILL_DIR/scripts" ] \
  || { echo "error: sibling skill not found at $RUNNER_SKILL_DIR (is slang-pr-review-runner installed?)" >&2; exit 1; }
[ -f "$RUNNER_SKILL_DIR/scripts/review-engine.sh" ] \
  || { echo "error: $RUNNER_SKILL_DIR/scripts/review-engine.sh not found; update slang-pr-review-runner." >&2; exit 1; }

# Tooling sanity
# shellcheck source=/dev/null
. "$RUNNER_SKILL_DIR/scripts/review-engine.sh"
ENGINE="$(review_engine)"
require_review_engine "slang-pr-review-runner's install.sh"
if [ "$ENGINE" = "opencode" ] && [ "$MODEL_GIVEN" -eq 1 ] && ! is_group_open_model "$MODEL"; then
  echo "error: --model $MODEL is not the group's model; an open-weights review runs on OPENCODE_MODEL=${OPENCODE_MODEL:-}. Leave --model out." >&2
  exit 1
fi
command -v gh     >/dev/null || { echo "error: gh CLI missing." >&2; exit 1; }

[ -f "$REPO_ROOT/REVIEW.md" ] \
  || { echo "error: $REPO_ROOT/REVIEW.md not found. Run slang-pr-review-runner's install.sh." >&2; exit 1; }
# Reviewer C wraps the checkout's clarity skills (shader-slang/slang#11340).
# If the checkout predates that PR, fail loud rather than silently degrade.
[ -d "$REPO_ROOT/.claude/skills/slang-review-clarity-workflow" ] \
  || { echo "error: $REPO_ROOT/.claude/skills/slang-review-clarity-workflow missing — checkout predates shader-slang/slang#11340. Re-run install.sh to refresh." >&2; exit 1; }

# --- Reviewer C isolation (own git worktree) -------------------------------
# Reviewer A (slang-pr-review-runner/compose-and-run.sh) and Reviewer C both
# default REPO_ROOT=/workspace/agent/slang and each does `git checkout
# origin/master` at startup; run concurrently they race on the shared
# checkout's `.git/index.lock`. Give C its own git worktree derived from the
# shared object store: isolated index + working tree, but REVIEW.md and the
# clarity skills come along at origin/master. Removed on exit.
# See knowledge_base learnings 1782586901771 / 1782876940783.
SHARED_REPO="$REPO_ROOT"
git -C "$SHARED_REPO" rev-parse --git-dir >/dev/null 2>&1 \
  || { echo "error: $SHARED_REPO is not a git checkout — cannot isolate Reviewer C." >&2; exit 1; }

# Run key = (mode, repo, pr/branch id, head sha, bundle hash, pid). Keying on
# BOTH the head sha and a hash of the reviewed bundle (the actual diff/patch)
# means artifacts can never be cross-attributed between concurrent runs, and a
# re-review of the same PR at a different base is a distinct key. bundle_hash is
# best-effort (a failed fetch → "nobundle") and never blocks the run.
KEY_REPO="$REPO"
case "$MODE" in
  pr)
    RUN_HEAD="$(gh pr view "$PR_NUMBER" -R "$REPO" --json headRefOid -q .headRefOid 2>/dev/null || true)"
    RUN_ID="pr${PR_NUMBER}"
    BUNDLE_HASH="$(gh pr diff "$PR_NUMBER" -R "$REPO" 2>/dev/null | sha256sum 2>/dev/null | cut -c1-12 || true)"
    ;;
  branch)
    RUN_HEAD="$BRANCH_REF"
    RUN_ID="branch-${BRANCH_REF}"
    BUNDLE_HASH=""
    ;;
  patch)
    RUN_HEAD="$(basename "$PATCH_FILE")"
    RUN_ID="patch-$(basename "$PATCH_FILE")"
    BUNDLE_HASH="$(sha256sum "$PATCH_FILE" 2>/dev/null | cut -c1-12 || true)"
    ;;
esac
[ -n "${RUN_HEAD:-}" ]   || RUN_HEAD="nohead"
[ -n "${BUNDLE_HASH:-}" ] || BUNDLE_HASH="nobundle"
# A detached child inherits the key and run directory its parent fixed
# (CLARITY_RUN_KEY / CLARITY_RUN_DIR below) so the directory wait-run.sh polls
# is the one the run writes to; callers never set these themselves.
RUN_KEY="${CLARITY_RUN_KEY:-$(printf '%s' "${MODE}-${RUN_ID}-${RUN_HEAD}-${BUNDLE_HASH}-$$" | tr -c 'A-Za-z0-9._-' '_')}"

TS="$(date -u +%Y%m%dT%H%M%SZ)"
# The run dir is keyed on the full RUN_KEY (mode, repo, pr/branch, head sha,
# bundle hash, pid) so artifacts can never be cross-attributed between
# concurrent runs.
RUN_DIR="${CLARITY_RUN_DIR:-$SKILL_DIR/transcripts/${RUN_KEY}-${TS}}"
mkdir -p "$RUN_DIR"

# --- Detach ----------------------------------------------------------------
# The inputs are validated and the run key is fixed, so the detached child
# re-runs this script in the foreground mode with the same flags. The worktree,
# repo prep and the inner CLI all happen in the child; this process only prints
# the run directory for wait-run.sh.
if [ "$DETACH" -eq 1 ]; then
  CLARITY_RUN_KEY="$RUN_KEY" CLARITY_RUN_DIR="$RUN_DIR" \
    exec bash "$RUNNER_SKILL_DIR/scripts/detach.sh" "$RUN_DIR" -- bash "$0" "${RUN_ARGS[@]}"
fi

# `wt-` prefix so the supervisor's worktree GC (supervise-issues §8) discovers and
# reaps this on the uniform convention; RUN_KEY still keys the isolation per run.
WORKTREE="${CLARITY_WORKTREE_ROOT:-/workspace/agent}/wt-clarity-${RUN_KEY}"
WORKTREE_BASE=origin/master
if [ "$MODE" = patch ]; then WORKTREE_BASE="$BRANCH_BASE"; fi
rm -rf "$WORKTREE"
git -C "$SHARED_REPO" worktree prune >/dev/null 2>&1 || true
git -C "$SHARED_REPO" worktree add --detach "$WORKTREE" "$WORKTREE_BASE" >/dev/null 2>&1 \
  || { echo "error: failed to create isolated worktree at $WORKTREE (is $WORKTREE_BASE in $SHARED_REPO?)" >&2; exit 1; }

cleanup_worktree() {
  git -C "$SHARED_REPO" worktree remove --force "$WORKTREE" >/dev/null 2>&1 || rm -rf "$WORKTREE"
  git -C "$SHARED_REPO" worktree prune >/dev/null 2>&1 || true
}
# EXIT alone misses a SIGTERM/SIGINT (graceful container stop) — trap those too so a
# stopped review doesn't orphan its worktree. (SIGKILL still can't be trapped; the
# supervisor GC is the backstop for those, which is why the `wt-` name above matters.)
trap cleanup_worktree EXIT INT TERM

# From here on, Reviewer C operates entirely inside its private worktree.
REPO_ROOT="$WORKTREE"
[ -f "$REPO_ROOT/REVIEW.md" ] && [ -d "$REPO_ROOT/.claude/skills/slang-review-clarity-workflow" ] \
  || { echo "error: isolated worktree $REPO_ROOT is missing REVIEW.md or the clarity skills at $WORKTREE_BASE." >&2; exit 1; }

# --- Mode-specific repo prep (mirrors slang-pr-review-runner's compose-and-run.sh) ---

cd "$REPO_ROOT"

# The prompt's note on where the change is; patch mode replaces it.
CHANGE_NOTE="  - The PR branch is NOT checked out — read the diff via \`gh pr diff\`. Local
    files reflect BASE (master), not the PR's changes."
case "$MODE" in
  pr)
    # BASE branch (master) checked out locally; the model reads the PR's
    # actual changes via `gh pr diff`.
    git fetch --depth 50 origin master >/dev/null 2>&1 || true
    git checkout -q origin/master 2>/dev/null || true
    # --since <sha>: an incremental round reviews only the commits after the
    # last reviewed head, so their diff is staged for the model to read.
    if [ -n "$SINCE" ]; then
      mkdir -p tmp
      gh api -H "Accept: application/vnd.github.diff" \
        "repos/$REPO/compare/$SINCE...$RUN_HEAD" > tmp/range-diff.patch
      [ -s tmp/range-diff.patch ] || { echo "error: no diff between $SINCE and $RUN_HEAD" >&2; exit 1; }
      SINCE_NOTE="
  - Review ONLY the commits after $SINCE: their diff is \`tmp/range-diff.patch\`.
    Use \`gh pr diff\` only for context; the rest of the PR was reviewed before."
    fi
    ;;
  branch)
    BRANCH_OWNER="${REPO%%/*}"
    git remote get-url "$BRANCH_OWNER" >/dev/null 2>&1 \
      || git remote add "$BRANCH_OWNER" "https://github.com/$REPO.git"
    git fetch --depth 50 "$BRANCH_OWNER" "$BRANCH_REF" >/dev/null 2>&1
    git fetch --depth 50 origin master >/dev/null 2>&1 || true
    git checkout -q "$BRANCH_OWNER/$BRANCH_REF"
    ;;
  patch)
    # Only the default base needs a fresh origin/master; any other base is
    # reviewed as given.
    if [ "$BRANCH_BASE" = origin/master ]; then
      git fetch --depth 50 origin master >/dev/null 2>&1 || true
    fi
    TEMP_BRANCH="clarity-review-$(date -u +%s)"
    git checkout -q -b "$TEMP_BRANCH" "$BRANCH_BASE"
    git apply --whitespace=nowarn "$PATCH_FILE" || {
      echo "error: patch did not apply cleanly to $BRANCH_BASE" >&2
      git checkout -q "$BRANCH_BASE"
      git branch -D "$TEMP_BRANCH" >/dev/null 2>&1
      exit 1
    }
    # `commit -a` stages only tracked files; a patch that adds a file leaves it
    # untracked and the commit would miss it, so stage everything explicitly.
    git add -A
    git -c user.email=skill@nanoclaw -c user.name=skill commit -q -m "patch under clarity review (temporary)"
    # The clarity skills read the change from tmp/pr-diff.patch; a diff against
    # origin/master would also show the commits of a non-default base.
    mkdir -p tmp
    cp "$PATCH_FILE" tmp/pr-diff.patch
    CHANGE_NOTE="  - The change is committed at HEAD on top of $BRANCH_BASE; its diff is
    \`tmp/pr-diff.patch\` (\`git diff HEAD~1\`). Local files reflect the change."
    REPO="(local)"
    BRANCH_REF="$TEMP_BRANCH"
    ;;
esac

# --- Prompt label per mode -------------------------------------------------

case "$MODE" in
  pr)     PROMPT_REPO="$REPO";          PROMPT_PR="$PR_NUMBER" ;;
  branch) PROMPT_REPO="$REPO";          PROMPT_PR="(branch:$BRANCH_REF)" ;;
  patch)  PROMPT_REPO="(local-patch)";  PROMPT_PR="(patch:$(basename "$PATCH_FILE"))" ;;
esac

# --- Run -------------------------------------------------------------------

# Durable run-key marker. The reliability lab's telemetry survives past the
# dashboard's 7-day hook_events prune because it also lives here in the run dir
# (not only in hook_events), tying every artifact to (repo, pr/branch, head sha,
# bundle hash) so a run can never be silently cross-attributed after the fact.
cat > "$RUN_DIR/run-key.json" <<JSON
{"mode":"${MODE}","repo":"${KEY_REPO}","pr":"${PR_NUMBER}","branch":"${BRANCH_REF}","head_sha":"${RUN_HEAD}","bundle_hash":"${BUNDLE_HASH}","run_key":"${RUN_KEY}","pid":$$,"created_utc":"${TS}"}
JSON

# The inner CLI applies the checkout's clarity-review pipeline. We pin the
# steps explicitly (generation → coverage audit → consolidate → scope-filter →
# resolve-judgment-calls) and forbid the posting step, so the only output is
# the canonical candidate file's content as the final assistant message.
PROMPT_FILE="$RUN_DIR/prompt.txt"
cat > "$PROMPT_FILE" <<EOF
You are running the Slang CLARITY review pipeline — NOT the correctness
bug-review in REVIEW.md. Do NOT read or follow REVIEW.md.

FIRST: Read \`.claude/skills/slang-review-clarity-workflow/SKILL.md\` and apply it
end-to-end against the change below. Use the Linux \`gh\` CLI (NOT \`gh.exe\`).

REPO: ${PROMPT_REPO}
PR NUMBER: ${PROMPT_PR}

Run the full clarity pipeline by reading and applying each repo-local skill in
order:
  1. slang-review-clarity                 (high-level clarity candidates)
  2. slang-review-fine-grained-clarity    (line-by-line candidates)
  3. (generation coverage audit per the workflow)
  4. slang-review-consolidate-candidates  (merge/dedupe into the canonical file)
  5. slang-review-scope-filter            (filter to PR-author-addressable)
  6. slang-review-resolve-judgment-calls  (resolve uncertain candidates)
  7. write the canonical file's ## Review Body section

The canonical candidate file is \`tmp/review-candidates/pr-${PROMPT_PR}-clarity-workflow.md\`
(for branch/patch modes, use a stable name like tmp/review-candidates/clarity-workflow.md).

IMPORTANT — posting is owned by the wrapping workflow, NOT you:
  - DO NOT run \`slang-review-post-github\`.
  - DO NOT call any GitHub-write tool (no \`gh api ... --method POST/PUT\`, no
    review/comment creation). You may use \`gh pr diff\`, \`gh pr view\`,
    \`gh api repos/*/pulls/*\` for READS only.
${CHANGE_NOTE}${SINCE_NOTE:-}

When the pipeline is complete, output the COMPLETE contents of the canonical
clarity-workflow candidate file as plain markdown in your final assistant
message, then end the session. The harness writes that markdown to
\`clarity-review.md\` and the calling workflow returns it to the requester.
EOF

# Tool allowlist — reads + gh reads + deepwiki, plus Write/Edit (the clarity
# skills write candidate files under tmp/). NO GitHub-write: the wrapping
# workflow owns posting. Mirrors slang-pr-review-runner/scripts/repro.sh minus
# the post path.
read -r -d '' ALLOWED <<'EOF' || true
Read,View,Glob,GlobTool,Grep,GrepTool,Agent,BatchTool,Write,Edit,
Bash(git diff*),Bash(git log*),Bash(git show*),Bash(git status*),
Bash(grep *),Bash(grep -*),
Bash(cat *),Bash(head *),Bash(tail *),
Bash(ls *),Bash(find *),Bash(wc *),Bash(mkdir *),
Bash(gh pr diff*),Bash(gh pr view*),Bash(gh pr list*),Bash(gh pr checks*),
Bash(gh api repos/*/pulls/*),Bash(gh api repos/*/issues/*),
Bash(gh api graphql*),
mcp__deepwiki__ask_question
EOF
ALLOWED="$(echo "$ALLOWED" | tr -d '\n' | tr -s ' ' | sed 's/, /,/g')"

# Reuse the sibling skill's dry-run MCP config (deepwiki only, no
# mcp-server-github) so Reviewer C sees the same MCP surface as Reviewer A.
MCP_CONFIG="$RUNNER_SKILL_DIR/prompt-templates/mcp.dryrun.json"
[ -f "$MCP_CONFIG" ] || { echo "error: dry-run MCP config not found at $MCP_CONFIG (is slang-pr-review-runner installed?)" >&2; exit 1; }

# --- Instruction-file parity ----------------------------------------------
# Upstream runs the clarity pipeline in a bare checkout, so the inner CLI sees
# only the checkout's own CLAUDE.md (plus imports) and .claude/skills. Here the
# worktree lives under the coworker's group directory, and Claude Code also
# loads CLAUDE.md from every parent directory of the cwd — which would hand the
# inner reviewer and every subagent it spawns the coworker document at
# /workspace/agent/CLAUDE.md. Exclude everything above the worktree, nothing
# inside it. Same computation as slang-pr-review-runner/scripts/
# claude-md-excludes.sh (Reviewer A); kept inline so this runner does not
# depend on the sibling skill's version.
claude_md_excludes() {
  local dir items=""
  dir="$(cd "$1" && pwd -P)"
  dir="$(dirname "$dir")"
  while :; do
    for f in CLAUDE.md CLAUDE.local.md .claude/CLAUDE.md; do
      items="$items,\"${dir%/}/$f\""
    done
    [ "$dir" = "/" ] && break
    dir="$(dirname "$dir")"
  done
  printf '{"claudeMdExcludes":[%s]}' "${items#,}"
}
INNER_SETTINGS="${INNER_CLAUDE_SETTINGS:-$(claude_md_excludes "$REPO_ROOT")}"

echo ">>> run-clarity.sh: engine=${ENGINE} pr=${PROMPT_PR} repo=${PROMPT_REPO} mode=${MODE}"
echo ">>> REPO_ROOT=$REPO_ROOT"
echo ">>> mcp-config=$MCP_CONFIG"
echo ">>> settings=$INNER_SETTINGS"
echo ">>> output → $RUN_DIR"

cd "$REPO_ROOT"

# The clarity skills dispatch subagents. In print mode the CLI waits for a
# backgrounded subagent only up to an idle ceiling
# (CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS, ten minutes by default) and then ends
# the session with whatever text exists, which is how a quiet subagent once
# turned a run into a 113-byte review. Foreground subagents block the main
# agent until each returns, so the session cannot end before the pipeline does.
# Same setting as Reviewer A's repro.sh.
export CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1

if [ "$ENGINE" = "opencode" ]; then
  # OpenCode writes stream.jsonl, clarity-review.md and tool-uses.jsonl itself.
  echo ">>> max-budget-usd=${MAX_BUDGET_USD:-30} has no OpenCode equivalent; the run is bounded by max-turns=${MAX_TURNS:-500}"
  set +e
  python3 "$RUNNER_SKILL_DIR/scripts/opencode-review.py" \
    --repo-root "$REPO_ROOT" \
    --run-dir "$RUN_DIR" \
    --prompt-file "$PROMPT_FILE" \
    --allowed "$ALLOWED" \
    --mcp-config "$MCP_CONFIG" \
    --max-turns "${MAX_TURNS:-500}" \
    --output clarity-review.md \
    --title "slang-clarity-review ${MODE} ${PROMPT_PR}"
  RC=$?
  set -e
else
# The Claude path. Its extraction heredocs need their terminators in column 0,
# so the block keeps its original indentation.
set +e
claude \
  --print \
  --model "${MODEL:-${ANTHROPIC_DEFAULT_OPUS_MODEL:-opus}}" \
  --max-turns "${MAX_TURNS:-500}" \
  --max-budget-usd "${MAX_BUDGET_USD:-30}" \
  --setting-sources project \
  --settings "$INNER_SETTINGS" \
  --mcp-config "$MCP_CONFIG" \
  --allowed-tools "$ALLOWED" \
  --output-format stream-json \
  --verbose \
  --no-session-persistence \
  "$(cat "$PROMPT_FILE")" \
  | tee "$RUN_DIR/stream.jsonl"
RC=${PIPESTATUS[0]}
set -e

# --- Post-run extraction ---------------------------------------------------

# Final assistant text → clarity-review.md (the canonical candidate markdown).
python3 - <<PY > "$RUN_DIR/clarity-review.md"
import json
last=""
with open("$RUN_DIR/stream.jsonl") as f:
    for line in f:
        line=line.strip()
        if not line.startswith("{"): continue
        try: rec=json.loads(line)
        except: continue
        if rec.get("type")=="assistant":
            for b in rec.get("message",{}).get("content",[]):
                if b.get("type")=="text": last=b.get("text") or last
print(last)
PY

# Tool-uses flat list → tool-uses.jsonl (lets the workflow/summarizer assert
# no GitHub-write tool was attempted).
python3 - <<PY > "$RUN_DIR/tool-uses.jsonl"
import json
with open("$RUN_DIR/stream.jsonl") as f:
    for line in f:
        line=line.strip()
        if not line.startswith("{"): continue
        try: rec=json.loads(line)
        except: continue
        if rec.get("type")!="assistant": continue
        for b in rec.get("message",{}).get("content",[]):
            if b.get("type")=="tool_use":
                print(json.dumps({"name": b.get("name"), "input": b.get("input")}))
PY
fi

# Patch-mode cleanup: roll back the temp branch.
if [ "$MODE" = "patch" ] && [ -n "${TEMP_BRANCH:-}" ]; then
  cd "$REPO_ROOT"
  git checkout -q "$BRANCH_BASE" >/dev/null 2>&1 || true
  git branch -D "$TEMP_BRANCH" >/dev/null 2>&1 || true
fi

# --- Post-run integrity guard ----------------------------------------------
# A healthy clarity pass is multi-KB. A run killed by a transient API/socket
# error still writes a ~135-byte clarity-review.md whose whole body is the
# error string — and the inner CLI can exit 0. Fail LOUD (nonzero) on a
# sub-floor or crash-signature output so the workflow retries C rather than
# shipping empty/garbage clarity as a clean pass. See learnings
# 1780603736166 / 1781213312260.
REVIEW_BYTES=$(wc -c < "$RUN_DIR/clarity-review.md" 2>/dev/null | tr -d ' ')
: "${REVIEW_BYTES:=0}"
MIN_REVIEW_BYTES="${CLARITY_MIN_REVIEW_BYTES:-500}"
if [ "$REVIEW_BYTES" -lt "$MIN_REVIEW_BYTES" ] \
   || grep -qiE 'API Error|socket connection( was)? closed' "$RUN_DIR/clarity-review.md" 2>/dev/null; then
  echo "!!! CLARITY-INCOMPLETE: clarity-review.md is ${REVIEW_BYTES}B (floor ${MIN_REVIEW_BYTES}B) or matches a crash signature — Reviewer C did NOT complete; treat as failed/inconclusive and re-run." >&2
  [ "$RC" -eq 0 ] && RC=1
fi

echo
echo ">>> run-clarity.sh: done (rc=$RC)"
echo ">>> stream:         $RUN_DIR/stream.jsonl"
echo ">>> clarity review: $RUN_DIR/clarity-review.md"
echo ">>> tool calls:     $RUN_DIR/tool-uses.jsonl"

exit "$RC"
