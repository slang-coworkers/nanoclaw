#!/bin/bash
# UserPromptSubmit hook: classify user intent and recommend a workflow.
# Uses a small/fast LLM call to read the user's message and the available
# workflows, then outputs additionalContext with a routing recommendation the
# agent sees at the top of its turn.
#
# Claude groups classify with Claude Haiku via $ANTHROPIC_BASE_URL. Non-Claude
# groups (AGENT_PROVIDER=codex, opencode, ...) classify with an OpenAI model
# ($INTENT_ROUTER_OPENAI_MODEL, default the luna model) via the same
# OpenAI-compatible endpoint and gateway credential path the Codex provider
# uses, so a group that runs off Claude makes no Claude call here either.
# The default model id and the /chat/completions call assume the NVIDIA
# inference endpoint (CODEX_BASE_URL's default). Another endpoint needs
# INTENT_ROUTER_OPENAI_MODEL set to a model it serves that accepts
# reasoning_effort "none", and must accept chat completions (a Responses-only
# endpoint is not supported); otherwise routing is skipped, never broken.
#
# Falls back gracefully (no-op) if the API call fails.
set -euo pipefail

INPUT=$(cat)
PROMPT=$(echo "$INPUT" | jq -r '.prompt // empty')
[ -z "$PROMPT" ] && exit 0

# Skip slash commands (already routed) and pure-system context injections.
# Dashboard/A2A user messages are wrapped as `<context ...><message>...</message>`,
# so only skip when the payload has `<context>` but NO `<message>` — those are
# system-only injections (e.g. session restore, timezone bump) with no user text.
echo "$PROMPT" | grep -qP '^\s*/' && exit 0
if echo "$PROMPT" | grep -q '<context' && ! echo "$PROMPT" | grep -q '<message'; then
  exit 0
fi

# Strip the wrapping tags so the LLM classifies the actual user text, not the
# envelope. Multi-line safe via Perl. Falls back to raw prompt if no <message>.
UNWRAPPED=$(echo "$PROMPT" | perl -0777 -ne 'print $1 if /<message[^>]*>(.*?)<\/message>/s')
[ -n "$UNWRAPPED" ] && PROMPT="$UNWRAPPED"

# Available workflows are injected by container-runner.ts as an env var.
# Format: "plan:Any text deliverable;implement:Code/doc change;slang-implement:..."
WORKFLOWS="${OVERLAY_WORKFLOWS:-}"
[ -z "$WORKFLOWS" ] && exit 0

# The classification prompt's routing rules.
ROUTING_RULES="- If the user asks to investigate, triage, review a PR, research a topic, write a plan, or just understand something → the /plan workflow (output is text: a report, review, or plan).
- If the user asks to fix, implement, change code, update docs, or ship a PR → the implement workflow (or its project-specific variant like /slang-implement if available). Output is file changes.
- If the task requires understanding BEFORE making a change, route to /plan first — the agent will then invoke implement after the plan is approved.
- If the user asks a simple question, chats, or requests a one-liner that doesn't warrant a structured workflow → \"none\"."

# Build the classification prompt
CLASSIFY_PROMPT="You are a workflow router. Given the user's message and the available workflows, output ONLY a JSON object with two fields:
- \"workflow\": the workflow name to invoke (or \"none\" if it's a simple chat/question)
- \"reason\": one sentence explaining why

Available workflows:
$(echo "$WORKFLOWS" | tr ';' '\n' | while IFS=: read -r name desc; do
  echo "- /$name: $desc"
done)

Rules:
$ROUTING_RULES

User message:
$PROMPT

Respond with ONLY the JSON object, no markdown, no explanation."

# The decision question, asked unless decisions are off: the same workflows plus
# "none". Its instructions name each route by its role, because a typed-choice
# model reads the rules above literally: it finds no "/plan" among options named
# slang-plan or nanoclaw-pr-review and answers "none".
DECISION_INSTRUCTIONS="Pick the workflow that should handle the user's message in the state. Each option's description says what that workflow does; the names differ per project.
- A request to review a pull request → the PR review workflow if there is one, else the planning workflow.
- A request to triage an issue → the triage workflow if there is one, else the planning workflow.
- A request to investigate, research, write a plan, explain why something happens, or understand code → the planning workflow.
- A request to fix, implement, change code, add tests, update docs, or ship a PR → the implement or fix workflow if there is one; when the task needs understanding first, or there is none, the planning workflow.
- none only for a greeting, thanks, chat, or a simple question that a line or two answers."
DECIDE="$(dirname "${BASH_SOURCE[0]}")/lib/decide.sh"
DECISION_MODE=$(bash "$DECIDE" --mode router 2>/dev/null || echo off)
DECISION_REQUEST=""
[ "$DECISION_MODE" = off ] || DECISION_REQUEST=$(printf '%s' "$PROMPT" | jq -Rsc --arg wf "$WORKFLOWS" --arg instructions "$DECISION_INSTRUCTIONS" '{
  state: .[0:4000],
  questions: {route: {type: "choice",
    instructions: $instructions,
    criteria: ({none: "A simple question, chat, or one-liner that needs no structured workflow."}
      + ($wf | split(";") | map(split(":") | select(.[0] != "") | {key: .[0], value: (.[1:] | join(":"))}) | from_entries))}}}')

# With the router in NANOCLAW_DECISIONS_ACT, the group's decision model picks the
# route, a typed choice that answers in well under a second, and the
# classification call below runs only when it gives no answer. Its 2 s limit
# keeps a slow answer from eating the bridge's 8 s.
TEXT=""
if [ "$DECISION_MODE" = act ]; then
  TEXT=$(NANOCLAW_DECISION_TIMEOUT_S=2 bash "$DECIDE" router act <<< "$DECISION_REQUEST" 2>/dev/null |
    jq -c 'select(.answered) | .answers.route.choice // empty | strings
      | {workflow: ., reason: "picked by the decision model"}' 2>/dev/null || true)
fi

PROVIDER="${AGENT_PROVIDER:-claude}"

if [ -n "$TEXT" ]; then
  : # the decision model routed this message
elif [ "$PROVIDER" = "claude" ]; then
  # Use Haiku for speed — this should complete in <2s. The 5 s limit stays
  # under the bridge's 8 s (intent-router-bridge.ts) and the hook's 8 s timeout.
  # Thinking is off, as reasoning is off on the OpenAI path below: a Haiku that
  # thinks spends its 100 tokens on a thinking block, never writes the answer,
  # and nothing routes. The answer is the reply's text block, found by type.
  MODEL="${ANTHROPIC_DEFAULT_HAIKU_MODEL:-claude-haiku-5-5}"
  API_URL="${ANTHROPIC_BASE_URL:-https://api.anthropic.com}"
  API_KEY="${ANTHROPIC_API_KEY:-}"

  [ -z "$API_KEY" ] && exit 0

  RESPONSE=$(curl -sf --max-time 5 \
    "$API_URL/v1/messages" \
    -H "Content-Type: application/json" \
    -H "x-api-key: $API_KEY" \
    -H "anthropic-version: 2023-06-01" \
    -d "$(jq -n \
      --arg model "$MODEL" \
      --arg prompt "$CLASSIFY_PROMPT" \
      '{model: $model, max_tokens: 100, thinking: {type: "disabled"}, messages: [{role: "user", content: $prompt}]}')" \
    2>/dev/null) || exit 0

  TEXT=$(echo "$RESPONSE" | jq -r '[.content[]? | select(.type == "text") | .text] | first // empty' 2>/dev/null || true)
else
  # NVIDIA_API_KEY is the gateway sentinel the Codex provider also sends; the
  # OneCLI proxy swaps in the real credential on the wire.
  MODEL="${INTENT_ROUTER_OPENAI_MODEL:-openai/openai/gpt-6-luna}"
  API_URL="${CODEX_BASE_URL:-https://inference-api.nvidia.com/v1}"
  API_KEY="${NVIDIA_API_KEY:-}"

  [ -z "$API_KEY" ] && exit 0

  # Classification needs no reasoning, and reasoning only adds latency. A slow
  # gateway call can still take about 7 s; 7.5 s keeps the hook under the
  # bridge's 8 s (intent-router-bridge.ts), so it exits
  # cleanly. max_completion_tokens leaves room for a model that reasons anyway.
  RESPONSE=$(curl -sf --max-time 7.5 \
    "${API_URL%/}/chat/completions" \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $API_KEY" \
    -d "$(jq -n \
      --arg model "$MODEL" \
      --arg prompt "$CLASSIFY_PROMPT" \
      '{model: $model, max_completion_tokens: 300, reasoning_effort: "none", messages: [{role: "user", content: $prompt}]}')" \
    2>/dev/null) || exit 0

  TEXT=$(echo "$RESPONSE" | jq -r '.choices[0].message.content // empty' 2>/dev/null || true)
fi

[ -z "$TEXT" ] && exit 0

# The model sometimes wraps the JSON in ```json ... ``` markdown fences. Strip them
# (and any leading/trailing whitespace) before parsing, so jq doesn't choke.
TEXT=$(echo "$TEXT" | sed -E 's/^[[:space:]]*```(json)?[[:space:]]*//; s/```[[:space:]]*$//')

# Parse the JSON from the response. `|| true` so set -e doesn't kill us when
# the response wasn't valid JSON — we'll exit cleanly via the empty-check below.
WORKFLOW=$(echo "$TEXT" | jq -r '.workflow // "none"' 2>/dev/null || true)
REASON=$(echo "$TEXT" | jq -r '.reason // empty' 2>/dev/null || true)

# Strip a leading slash if the model returned `/plan` instead of `plan`,
# so the AUTO-ROUTE template doesn't end up with `Start with //plan`.
WORKFLOW="${WORKFLOW#/}"

# The answer comes from a model that has read the user's message, so it is
# untrusted. Only a workflow that the table names may route, and the reason goes
# in below as one short line, so a message cannot make the model write a
# directive of its own into the agent's context. "none", an empty answer and an
# unknown name all route nowhere.
KNOWN=0
if [ -n "$WORKFLOW" ] && [ "$WORKFLOW" != "none" ]; then
  while IFS=: read -r name _; do
    [ "$name" = "$WORKFLOW" ] && KNOWN=1
  done <<< "$(printf '%s' "$WORKFLOWS" | tr ';' '\n')"
fi

# Shadow decision: in mode shadow, decide.sh records the decision model's pick
# next to the route applied here, for scripts/decisions-report.ts. It runs
# detached in its own session with all output discarded, so the prompt never
# waits for it and a hook timeout cannot kill it.
APPLIED=none
[ "$KNOWN" = 1 ] && APPLIED="$WORKFLOW"
if [ "$DECISION_MODE" = shadow ]; then
  setsid bash "$DECIDE" router "$APPLIED" <<< "$DECISION_REQUEST" >/dev/null 2>&1 &
fi

[ "$KNOWN" = 1 ] || exit 0

# Output the routing recommendation as additionalContext
jq -n \
  --arg wf "$WORKFLOW" \
  --arg reason "$REASON" \
  '{
    hookSpecificOutput: {
      hookEventName: "UserPromptSubmit",
      additionalContext: ("AUTO-ROUTE: Follow the /" + $wf + " workflow (already embedded in your CLAUDE.md). Reason: " + ($reason | gsub("[[:cntrl:]]+"; " ") | .[0:200]) + ". Walk its Steps in order before using Edit/Write/Bash on source files.")
    }
  }'

exit 0
