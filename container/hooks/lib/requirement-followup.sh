#!/usr/bin/env bash
# Shadow check of maintainer requirements after a critique round. track-critique.sh runs it
# detached for each recorded round when NANOCLAW_DECISIONS=shadow:
#
#   requirement-followup.sh <codex thread id> < hook-input.json
#
# The critic grades each maintainer requirement in its "### Requirements" section
# (`- R<n>: met | partial | missed — <evidence>`, see the codex-critique skill). For each graded
# item (up to ten a round), the script asks the decision model (lib/decide.sh, workflow
# `review-followup`) whether the new code fully addresses it, and passes the critic's grade as the
# current outcome: met is `addressed`, partial or missed is `open`. The model sees the item and the diff the critic was
# told to read: the `git diff <range>` named in the prompt's ARTIFACTS, run again now in the first
# git checkout named there, so a re-verify reply sees the new head. When the critic cites changed
# files, only their part of the diff is sent. The answers are only recorded; nothing here changes
# the round. A round with no graded item or no such diff asks nothing.
#
# A codex-reply carries no REQUIREMENTS or ARTIFACTS, so the thread's first call saves both under
# its thread id, next to workflow-state.json, and the thread's replies read them from there.
set -u
TID=$(tr -cd 'A-Za-z0-9_-' <<< "${1:-}")
INPUT=$(cat)
STATE="${WORKFLOW_STATE_FILE:-/workspace/.claude/workflow-state.json}"
SAVED="$(dirname "$STATE")/requirement-threads/$TID.json"
PROMPT=$(jq -r '.tool_input.prompt // ""' <<< "$INPUT" 2>/dev/null)

# field NAME: print prompt field NAME (`NAME:` or `NAME (…):`): the rest of its line and the lines
# after it, up to the next field line, as track-critique.sh reads REQUIREMENTS. The container awk
# is mawk, so no interval expressions.
field() {
  awk -v name="$1" '
    on && /^[ \t]*[A-Z][A-Z _]*(\([^)]*\))?[ \t]*:/ { exit }
    on { print; next }
    { t = $0; sub(/^[ \t]+/, "", t) }
    index(t, name) == 1 && t ~ /^[A-Z]+[ \t]*(\([^)]*\))?[ \t]*:/ { on = 1; sub(/^[^:]*:/, "", t); print t }
  ' <<< "$PROMPT"
}

if [ "$(jq -r '.tool_name // ""' <<< "$INPUT")" = mcp__codex__codex ]; then
  REQS=$(field REQUIREMENTS)
  ARTS=$(field ARTIFACTS)
  CWD=$(jq -r '.tool_input.cwd // ""' <<< "$INPUT")
  [ -n "$TID" ] && mkdir -p "$(dirname "$SAVED")" &&
    jq -n --arg r "$REQS" --arg a "$ARTS" --arg c "$CWD" '{requirements: $r, artifacts: $a, cwd: $c}' > "$SAVED"
elif [ -n "$TID" ] && [ -f "$SAVED" ]; then
  REQS=$(jq -r '.requirements' "$SAVED")
  ARTS=$(jq -r '.artifacts' "$SAVED")
  CWD=$(jq -r '.cwd' "$SAVED")
else
  exit 0
fi

RANGE=$(grep -oE 'git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+diff([[:space:]]+-[^[:space:]]+)*[[:space:]]+[A-Za-z0-9._/@^~][A-Za-z0-9._/@^~-]*' <<< "$ARTS" |
  head -n 1 | awk '{ print $NF }' | sed -E 's/[.,]+$//')
[ -n "$RANGE" ] || exit 0
DIR=""
for p in $(grep -oE '/[A-Za-z0-9._/-]+' <<< "$ARTS") "$CWD"; do
  [ -e "$p" ] || continue
  [ -d "$p" ] || p=$(dirname "$p")
  DIR=$(git -C "$p" rev-parse --show-toplevel 2>/dev/null) && break
done
[ -n "$DIR" ] || exit 0
mapfile -t CHANGED < <(git -C "$DIR" diff --name-only "$RANGE" -- 2>/dev/null)
[ "${#CHANGED[@]}" -gt 0 ] || exit 0

CONTENT=$(jq -r '.tool_response as $r
  | (if ($r | type) == "string" then ($r | (try fromjson catch {content: $r})) else ($r // {}) end)
  | if type == "object" then (.content // "") else "" end' <<< "$INPUT" 2>/dev/null)
GRADES=$(awk 'on && /^#/ { exit } on { print } tolower($0) ~ /^###[ \t]*requirements/ { on = 1 }' <<< "$CONTENT" | head -n 10)

while IFS= read -r line; do
  low=$(tr '[:upper:]' '[:lower:]' <<< "$line")
  [[ $low =~ ^[[:space:]*-]*r([0-9]+)[^a-z0-9]+(met|partial|missed) ]] || continue
  N=${BASH_REMATCH[1]}
  CURRENT=open
  [ "${BASH_REMATCH[2]}" = met ] && CURRENT=addressed
  ITEM=$(grep -m1 -E "^[[:space:]*-]*R${N}([^0-9]|$)" <<< "$REQS" | head -c 1000)
  [ -n "$ITEM" ] || continue
  mapfile -t CITED < <(printf '%s\n' "${CHANGED[@]}" | grep -Fx -f <(grep -oE '[A-Za-z0-9_./-]+' <<< "$line"))
  DIFF=$(git -C "$DIR" diff --no-ext-diff --no-textconv --no-color "$RANGE" -- "${CITED[@]}" 2>/dev/null | head -c 4000)
  printf 'Maintainer requirement:\n%s\n\nThe new code (git diff %s):\n%s\n' "$ITEM" "$RANGE" "$DIFF" |
    jq -Rs '{state: ., questions: {addressed: {type: "noul", instructions: "The new code fully addresses this item."}}}' |
    bash "$(dirname "${BASH_SOURCE[0]}")/decide.sh" review-followup "$CURRENT" > /dev/null
done <<< "$GRADES"
exit 0
