#!/usr/bin/env bash
# PreToolUse hook (matcher: mcp__nanoclaw__send_message): when a triager reports a triaged issue,
# "[Triage] <owner/repo>#<n>: <title>" with a Classification line such as
# "bug / medium / IR / P2", ask the decision model how severe the issue is (lib/issue-severity.sh,
# workflow issue-severity). decide.sh logs the answer with the triager's own severity and priority
# ("medium P2") as the current outcome, for comparison. A later [Triage] note on the same issue has
# no Classification line, so it is not asked again. The call runs detached: the hook only records
# and never blocks or delays a send, in any mode.
set -u

INPUT=$(cat)
DIR=$(dirname "${BASH_SOURCE[0]}")
[ "$(bash "$DIR/lib/decide.sh" --mode issue-severity)" = off ] && exit 0

TEXT=$(jq -r '.tool_input.text // "" | strings' <<< "$INPUT" 2>/dev/null)
[[ "$TEXT" =~ ^\[Triage\]\ +([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#([0-9]+) ]] || exit 0
REPO=${BASH_REMATCH[1]} NUMBER=${BASH_REMATCH[2]}
CLASS=$(grep -m1 -i 'classification' <<< "$TEXT") || exit 0
SEVERITY=$(grep -oiwE 'critical|high|medium|low' <<< "$CLASS" | head -1 | tr '[:upper:]' '[:lower:]')
PRIORITY=$(grep -owE 'P[0-3]' <<< "$CLASS" | head -1)
CURRENT=$(echo $SEVERITY $PRIORITY)

setsid bash "$DIR/lib/issue-severity.sh" "$REPO" "$NUMBER" "$CURRENT" < /dev/null > /dev/null 2>&1 &
exit 0
