#!/usr/bin/env bash
# Tests for the inner-CLI choice of run-clarity.sh (Reviewer C).
#
# Usage: bash scripts/run-clarity.test.sh [path/to/slang-pr-review-runner]
#
# run-clarity.sh takes its engine choice, OpenCode runner and MCP config from
# the sibling skill slang-pr-review-runner (fetched from shader-slang/slang-skills,
# not tracked here). The test finds it beside this skill, or at the path given
# as the first argument, and copies both skills into a throwaway skills
# directory. Each case runs run-clarity.sh in patch mode (pr mode for --since) against a throwaway
# checkout with stub `claude`, `opencode` and `gh` commands, so no model, no
# network and no GitHub access is involved. Exit 0 = all passed.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "$HERE/.." && pwd)"
RUNNER="${1:-$(cd "$SKILL_DIR/.." && pwd)/slang-pr-review-runner}"
if [ ! -f "$RUNNER/scripts/review-engine.sh" ]; then
  echo "error: slang-pr-review-runner with scripts/review-engine.sh not found at $RUNNER (pass its path as the first argument)" >&2
  exit 2
fi

PASS=0
FAIL=0
ok() { PASS=$((PASS + 1)); echo "  ok   $1"; }
bad() { FAIL=$((FAIL + 1)); echo "  FAIL $1"; }
# check <description> <command...>: passes when the command succeeds.
check() { local name="$1"; shift; if "$@"; then ok "$name"; else bad "$name"; fi; }
absent() { [ ! -e "$1" ]; }
has() { grep -q -- "$1" "$2"; }
is() { [ "$1" = "$2" ]; }

T="$(mktemp -d "${TMPDIR:-/tmp}/run-clarity-test.XXXXXX")"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/skills" "$T/stub" "$T/home" "$T/wt"
cp -R "$SKILL_DIR" "$T/skills/slang-clarity-review-runner"
cp -R "$RUNNER" "$T/skills/slang-pr-review-runner"
SCRIPT="$T/skills/slang-clarity-review-runner/scripts/run-clarity.sh"

git init -q --bare "$T/origin.git"
git init -q "$T/slang"
(
  cd "$T/slang"
  mkdir -p .claude/skills/slang-review-clarity-workflow
  printf '# Review protocol\n' > REVIEW.md
  printf -- '---\nname: slang-review-clarity-workflow\ndescription: clarity\n---\nRun the pipeline.\n' \
    > .claude/skills/slang-review-clarity-workflow/SKILL.md
  printf '# Rules\n- @AGENTS.md\n' > CLAUDE.md
  printf 'agents\n' > AGENTS.md
  printf 'one\n' > file.txt
  git add -A
  git -c user.email=t@t -c user.name=t commit -q -m init
  git branch -M master
  git remote add origin "$T/origin.git"
  git push -q origin master
  git fetch -q origin
  # A commit that is not on master, for --base: side.patch applies only there.
  git checkout -q -b side
  printf 'side\n' > side.txt
  git add side.txt
  git -c user.email=t@t -c user.name=t commit -q -m side
  git checkout -q master
)
printf -- '--- a/file.txt\n+++ b/file.txt\n@@ -1 +1,2 @@\n one\n+two\n' > "$T/change.patch"
printf -- '--- a/side.txt\n+++ b/side.txt\n@@ -1 +1,2 @@\n side\n+more\n' > "$T/side.patch"

cat > "$T/stub/gh" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
# The git wrapper logs every command, so a case can tell whether origin/master was fetched.
cat > "$T/stub/git" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "\$STUB_LOG/git.log"
exec $(command -v git) "\$@"
EOF
cat > "$T/stub/claude" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$STUB_LOG/claude.args"
git rev-parse HEAD~1 > "$STUB_LOG/claude.base" 2>/dev/null
cp tmp/pr-diff.patch "$STUB_LOG/staged.patch" 2>/dev/null
body="$(printf 'x%.0s' $(seq 1 600))"
echo "{\"type\":\"assistant\",\"message\":{\"content\":[{\"type\":\"text\",\"text\":\"## Claude clarity\\n$body\"}]}}"
EOF
cat > "$T/stub/opencode" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$STUB_LOG/opencode.args"
printf '%s' "$OPENCODE_CONFIG_CONTENT" > "$STUB_LOG/opencode.config.json"
body="$(printf 'y%.0s' $(seq 1 600))"
echo '{"type":"tool_use","part":{"type":"tool","tool":"bash","callID":"c1","state":{"status":"completed","input":{"command":"gh pr diff 1"},"output":""}}}'
echo "{\"type\":\"text\",\"part\":{\"type\":\"text\",\"text\":\"## OpenCode clarity\\n$body\"}}"
EOF
chmod +x "$T/stub"/*

# run_case <name> [VAR=value ...] -- [run-clarity flags ...]
run_case() {
  local name="$1"; shift
  local dir="$T/$name"
  mkdir -p "$dir"
  local vars=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do vars+=("$1"); shift; done
  [ "${1:-}" = "--" ] && shift
  env -i HOME="$T/home" PATH="${CASE_PATH:-$T/stub:/usr/bin:/bin}" STUB_LOG="$dir" \
    REPO_ROOT="$T/slang" CLARITY_RUN_DIR="$dir/run" CLARITY_WORKTREE_ROOT="$T/wt" \
    ${vars[@]+"${vars[@]}"} \
    bash "$SCRIPT" --mode patch --patch "$T/change.patch" "$@" > "$dir/out.log" 2>&1
  echo $? > "$dir/rc"
}
rc_is() { [ "$(cat "$T/$1/rc")" = "$2" ]; }
cfg() {
  python3 - "$T/$1/opencode.config.json" "$2" <<'PY'
import json, sys
c = json.load(open(sys.argv[1]))
sys.exit(0 if eval(sys.argv[2]) else 1)
PY
}
arg_after() { grep -A1 -x -- "$2" "$T/$1/opencode.args" | tail -1; }

OPEN_ENV="NANOCLAW_MODEL_WEIGHTS=open OPENCODE_PROVIDER=openai OPENCODE_MODEL=openai/nvidia/zai-org/glm-5.3 OPENCODE_BASE_URL=https://inference.example/v1"

echo "closed group:"
run_case closed ANTHROPIC_DEFAULT_OPUS_MODEL=claude-test-opus --
check "exit 0" rc_is closed 0
check "claude ran" test -f "$T/closed/claude.args"
check "opencode did not run" absent "$T/closed/opencode.args"
check "claude got the Opus model" grep -qx claude-test-opus "$T/closed/claude.args"
check "clarity-review.md is the claude text" has "Claude clarity" "$T/closed/run/clarity-review.md"

check "default base: the change sits on origin/master" is "$(cat "$T/closed/claude.base")" "$(git -C "$T/slang" rev-parse origin/master)"
check "default base: origin/master is fetched" has "fetch --depth 50 origin master" "$T/closed/git.log"
check "the patch is staged as tmp/pr-diff.patch" cmp -s "$T/change.patch" "$T/closed/staged.patch"
check "the prompt names the staged diff" has "tmp/pr-diff.patch" "$T/closed/run/prompt.txt"

echo "patch mode, --base:"
run_case base -- --patch "$T/side.patch" --base side
check "exit 0" rc_is base 0
check "the change sits on --base" is "$(cat "$T/base/claude.base")" "$(git -C "$T/slang" rev-parse side)"
check "origin/master is not fetched" bash -c '! grep -q "fetch" "$0"' "$T/base/git.log"
check "the --base patch is staged" cmp -s "$T/side.patch" "$T/base/staged.patch"
check "the prompt names the base" has "on top of side" "$T/base/run/prompt.txt"
run_case base-missing -- --base no-such-ref
check "an unknown --base fails" rc_is base-missing 1
check "an unknown --base: no CLI ran" absent "$T/base-missing/claude.args"

echo "open-weights group:"
# shellcheck disable=SC2086
run_case open $OPEN_ENV ANTHROPIC_DEFAULT_OPUS_MODEL=claude-test-opus --
check "exit 0" rc_is open 0
check "opencode ran" test -f "$T/open/opencode.args"
check "claude did not run" absent "$T/open/claude.args"
check "model is OPENCODE_MODEL" is "$(arg_after open --model)" openai/nvidia/zai-org/glm-5.3
check "runs in the private worktree" has "$T/wt/wt-clarity-" "$T/open/opencode.args"
check "no Claude model in the config" cfg open "'claude-test-opus' not in json.dumps(c)"
check "Write/Edit allowed anywhere, as on the Claude path" cfg open "c['permission']['edit'] == 'allow'"
check "bash: mkdir allowed, other commands denied" cfg open "c['permission']['bash']['mkdir *'] == 'allow' and c['permission']['bash']['*'] == 'deny'"
check "instructions: CLAUDE.md, AGENTS.md, engine notes" cfg open "[p.split('/')[-1] for p in c['instructions']] == ['CLAUDE.md', 'AGENTS.md', 'opencode-engine-notes.md']"
check "skills: the checkout's .claude/skills" cfg open "c['skills']['paths'][0].endswith('/.claude/skills')"
check "clarity-review.md is the opencode text" has "OpenCode clarity" "$T/open/run/clarity-review.md"
check "tool-uses.jsonl lists the bash call" has '"command": "gh pr diff 1"' "$T/open/run/tool-uses.jsonl"
check "the private worktree is removed" is "$(ls "$T/wt")" ""

echo "open-weights group, refused inputs:"
# shellcheck disable=SC2086
run_case model-flag $OPEN_ENV -- --model opus
check "--model opus is refused" rc_is model-flag 1
check "--model opus: no CLI ran" absent "$T/model-flag/opencode.args"
# shellcheck disable=SC2086
run_case model-group $OPEN_ENV -- --model nvidia/zai-org/glm-5.3
check "--model naming the group's model is accepted" rc_is model-group 0
check "--model group model: opencode runs on OPENCODE_MODEL" is "$(arg_after model-group --model)" openai/nvidia/zai-org/glm-5.3
check "--model group model: claude did not run" absent "$T/model-group/claude.args"
if [ -z "$(PATH=/usr/bin:/bin command -v opencode)" ]; then
  mkdir -p "$T/stub-noopencode"
  cp "$T/stub/gh" "$T/stub/claude" "$T/stub-noopencode/"
  # shellcheck disable=SC2086
  CASE_PATH="$T/stub-noopencode:/usr/bin:/bin" run_case no-opencode $OPEN_ENV --
  check "missing opencode fails" rc_is no-opencode 1
  check "missing opencode: claude is not used instead" absent "$T/no-opencode/claude.args"
fi

echo "pr mode, --since:"
mkdir -p "$T/stub-pr"
cp "$T/stub/claude" "$T/stub-pr/"
cat > "$T/stub-pr/gh" <<'EOF2'
#!/usr/bin/env bash
case "$*" in
  "pr view"*) echo newhead ;;
  "pr diff"*) printf 'full pr diff\n' ;;
  *"compare/oldhead...newhead"*) printf 'range diff\n' ;;
esac
EOF2
chmod +x "$T/stub-pr/gh"
CASE_PATH="$T/stub-pr:/usr/bin:/bin" run_case since -- --mode pr --pr 7 --repo o/r --since oldhead
check "exit 0" rc_is since 0
check "the prompt scopes the review to the commits after --since" has "Review ONLY the commits after oldhead" "$T/since/run/prompt.txt"
check "the prompt names the staged range diff" has "tmp/range-diff.patch" "$T/since/run/prompt.txt"
check "without --since the prompt has no range note" bash -c '! grep -q "Review ONLY" "$0"' "$T/closed/run/prompt.txt"
run_case since-patch -- --since oldhead
check "--since outside pr mode is refused" rc_is since-patch 1

echo
echo "run-clarity.test.sh: $PASS passed, $FAIL failed"
if [ "$FAIL" -ne 0 ]; then
  for f in "$T"/*/out.log; do echo "--- $f"; tail -15 "$f"; done
  exit 1
fi
