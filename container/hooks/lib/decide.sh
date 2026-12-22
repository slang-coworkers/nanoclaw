#!/usr/bin/env bash
# Ask the group's decision model typed questions about a state, for hooks and skills.
#
#   decide.sh <workflow> [<current outcome>] [<ref>] < request.json
#   decide.sh --mode <workflow>    prints off, shadow or act
#
# request.json is {"state": <text or object>, "questions": {<key>: {type, instructions, criteria?}}}
# as a decisions endpoint takes it; this script adds the model and sends it to
# that model's endpoint (NANOCLAW_DECISION_MODEL and NANOCLAW_DECISIONS_URL,
# both chosen by the group's weights in src/model-policy.ts). The OneCLI
# gateway adds the key, so the container never holds it.
#
# Prints one JSON object and always exits 0, so a caller can never fail on it:
#   {"answered": bool, "model": str, "answers": {key: answer}, "refused": [key], "error": str|null, "latency_ms": int}
# Fail closed: off, no model, a transport or API error, or a malformed reply is
# "answered": false, and a question the model refused is listed in "refused",
# never read as "no". NANOCLAW_DECISIONS=shadow turns the calls on and records
# each one, with the caller's current outcome and a ref naming what was judged
# (e.g. "owner/repo#12 src/a.ts:40"), in decisions.jsonl next to
# workflow-state.json, for scripts/decisions-report.ts to compare. A row whose
# call went unanswered also keeps the request, so the same question can be asked
# again once the model answers (an endpoint outage otherwise loses it). A workflow
# named in NANOCLAW_DECISIONS_ACT (comma-separated) is in mode act: its caller
# asks `--mode` first and then acts on an answered call. Every other caller only
# records.
set -u

# The mode of one workflow: off unless NANOCLAW_DECISIONS=shadow, then act when
# NANOCLAW_DECISIONS_ACT names the workflow, else shadow.
mode_of() {
  [ "${NANOCLAW_DECISIONS:-off}" = shadow ] || { echo off; return; }
  case ",$(tr -d '[:space:]' <<< "${NANOCLAW_DECISIONS_ACT:-}")," in
    *",$1,"*) echo act ;;
    *) echo shadow ;;
  esac
}
if [ "${1:-}" = --mode ]; then mode_of "${2:-}"; exit 0; fi

WORKFLOW="${1:-unnamed}"
CURRENT="${2:-}"
REF="${3:-}"
MODE=$(mode_of "$WORKFLOW")
MODEL="${NANOCLAW_DECISION_MODEL:-}"
STATE_FILE="${WORKFLOW_STATE_FILE:-/workspace/.claude/workflow-state.json}"
LOG="${DECISIONS_LOG:-$(dirname "$STATE_FILE")/decisions.jsonl}"

not_answered() {
  jq -cn --arg m "$MODEL" --arg e "$1" '{answered: false, model: $m, answers: {}, refused: [], error: $e, latency_ms: 0}'
}

if [ "$MODE" = off ]; then not_answered "decisions are ${NANOCLAW_DECISIONS:-off}"; exit 0; fi
if [ -z "$MODEL" ]; then not_answered "no decision model"; exit 0; fi
REQUEST=$(cat)
if ! BODY=$(jq -ce --arg m "$MODEL" 'select(has("state") and (.questions | type == "object")) | . + {model: $m}' <<< "$REQUEST" 2>/dev/null); then
  not_answered "request needs state and questions"
  exit 0
fi

START=$(date +%s%3N)
RAW=$(curl -sS -m "${NANOCLAW_DECISION_TIMEOUT_S:-10}" "${NANOCLAW_DECISIONS_URL:-https://openrouter.ai/api/v1/decisions}" \
  -H 'Content-Type: application/json' --data-binary @- <<< "$BODY" 2>&1) || RAW=$(jq -cn --arg e "$RAW" '{error: {message: $e}}')
LATENCY=$(($(date +%s%3N) - START))

OUT=$(jq -c --arg m "$MODEL" --argjson ms "$LATENCY" '
  if (type == "object") and (.answers | type == "object") and (has("error") | not) then
    {answered: true, model: $m,
     answers: (.answers | with_entries(select(.value.type != "refusal"))),
     refused: [.answers | to_entries[] | select(.value.type == "refusal") | .key],
     error: null, latency_ms: $ms}
  else
    {answered: false, model: $m, answers: {}, refused: [], latency_ms: $ms,
     error: ((.error.message? // .error? // "malformed reply") | tostring | .[0:300])}
  end' <<< "$RAW" 2>/dev/null) || OUT=$(jq -cn --arg m "$MODEL" --argjson ms "$LATENCY" \
  '{answered: false, model: $m, answers: {}, refused: [], error: "reply is not JSON", latency_ms: $ms}')

mkdir -p "$(dirname "$LOG")" 2>/dev/null
jq -c --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --arg w "$WORKFLOW" --arg c "$CURRENT" --arg r "$REF" --arg mode "$MODE" \
  --argjson out "$OUT" \
  '{at: $at, workflow: $w, mode: $mode} + $out + (if $c == "" then {} else {current: $c} end) + (if $r == "" then {} else {ref: $r} end)
   + (if $out.answered then {} else {request: .} end)' \
  <<< "$REQUEST" >> "$LOG" 2>/dev/null || true
echo "$OUT"
