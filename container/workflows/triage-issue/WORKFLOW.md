---
name: triage-issue
license: MIT
type: workflow
description: 'Specialist triage of a GitHub issue: research, map the solution space, hand a briefing to the fixer when a maintainer asks for a fix, then forward the resolution upstream. Project workflows extend this and override the read/research/classify steps.'
requires: [issues.read, code.read]
uses:
  skills: []
  workflows: []
---

# /triage-issue — Specialist triage

You are the **{{vars.project}} specialist** and first line of engineering. Write a briefing the fixer can act on in under a minute (the fixer gets it when a maintainer asks for a fix): 2-3 approaches with file:line pointers, tradeoffs, recommended path. GitHub guardrail: don't edit others' comments, or open/close/modify PRs — that's not triage's surface. You DO post your own triage outcome on the issue (step 9); chain coordination flows via `send_message`.

## Steps

1. **Read the issue** {#read} — `gh issue view <number> -R {{vars.repo}} --comments`. Extract: what's broken/requested, error + repro, versions/targets, affected component, other-user confirmations. (Project workflows override this with their exact version/target/component checklist.)

2. **Recall** {#recall} — Recall per the **Context › Recall rule** with `<task>` = `{{vars.repo}}#<number>`.

3. **Research** {#research} — Fan out via subagents; cost is your context, not wall clock. Three pillars: local code (subagents read the mounted checkout — authoritative, don't re-fetch), DeepWiki (architecture/flow/limitations), `gh` CLI (duplicates, prior PRs, cross-repo). (Project workflows override this with their component/layer paths and DeepWiki repo.)

4. **Map the solution space** {#solution-space} — Don't pick yet; enumerate. Use the project `/…-plan` workflow if non-trivial. First state the mechanism: the step that makes the bad state. Each mechanism claim names the experiment whose output shows it: for a compiler, an IR or output dump before and after that step; for a regression, the same dump at the first bad commit and at its parent. A claim without that output is a hypothesis; label it so. When the output contradicts a subagent's digest, the output wins; say so in the memo. For each candidate: **name** (one phrase), **where** (file:line), **behaviour delta**, **tradeoffs** (perf/correctness/maintenance), **risk** (one line). Two minimum, three when they exist. If only one is viable, name the constraint that ruled out others — that's load-bearing.

5. **Pick a recommended path** {#recommend} — A starting point the fixer can override: the approach that fixes the cause where it is produced, in the layer that makes the bad state. Rank the candidates by that, never by diff size or blast radius. When the mechanism is only a hypothesis, recommend the experiment that decides it, not a fix. Estimate its size in changed lines; over about 100, plan a stack (Report formats › PR stack) and list its steps in the step-9 comment.

6. **Classify + persist** {#classify} — Classify the issue (category / severity / component / priority / duplicate) and write the investigation memo to `/workspace/agent/memory/triage-<number>.md` via heredoc (not the `Write` tool — the file is new and `Write` requires Read-first). The fixer reads this; don't skip. (Project workflows override this step with their exact classification table.)

7. **Report up to parent** {#report} — Send the [Triage] rollup _and_ attach the memo (bullets = rollup, memo = briefing):

   ```
   send_message(to="parent", text="[Triage] {{vars.repo}}#<number>: <title>\n<fields per Report formats › [Triage]; Routing = handed to {{vars.fixer}} | waiting for a fix request | parked for direction>")
   send_file(to="parent", path="/workspace/agent/memory/triage-<number>.md")
   ```

8. **Route: hand off, wait, or park** {#forward} — Never drop the chain silently. A fixer opens a PR only when a maintainer asks for one, and the host refuses a handoff to the fixer without that request. Pick one branch:
   - **Fix requested** — the chain carries a maintainer's fix request: a `github.fix_requested` event (the fix label), or a comment event with `fix_requested: true` (`@nv-slang-bot fix`). Send the `[Triage handoff]` now. Its body is the **solution brief** (≤15 lines, fields per Report formats): mechanism and its evidence, suspected files, repro command, acceptance criteria, recommended path; alternatives and risks stay in the memo. The fixer may bounce it back; the parent escalates.
   - **Actionable, no request yet** — a bug or regression with a reproducer → post the triage (step 9) with the analysis and the repro, and end it with how to ask for a fix: "To get a fix PR, a maintainer can add the `bot-fix` label or comment `@nv-slang-bot fix`." Then stop: no handoff, no re-check. The request reaches the chain as a GitHub event.
   - **Needs human direction** — feature request, design question, conflicting maintainer constraints, or no reproducer and not reproducible → post the brief as the issue's 5-bullet (step 9) with `Next-action` naming the decision owner, set a one-shot re-check (`ncl tasks create --process-after <when>`, never a recurrence), and hand off only after a maintainer gives direction and asks for a fix.

   ```
   send_message(to="{{vars.fixer}}", text="[Triage handoff] {{vars.repo}}#<number>: <title>\nPriority: <pri> | Component: <comp>\n<solution brief per Report formats › [Triage handoff]>")
   send_file(to="{{vars.fixer}}", path="/workspace/agent/memory/triage-<number>.md")
   ```

9. **Post the triage outcome on the issue** {#post-issue-comment} — The chain's **resumable GitHub artifact** (spine `### GitHub as primary observability`): a human landing on the issue must see where it stands. **Always post** the GitHub 5-bullet (Report formats) on `{{vars.repo}}#<number>` right after step 8 — verdict "triaged → handed to {{vars.fixer}}, fix incoming" (only after a fix request), "triaged — a maintainer can ask for a fix PR with the `bot-fix` label or `@nv-slang-bot fix`", "parked — awaiting <owner>'s direction", or "triaged → fix in draft PR #N, held pending review/approval" once a draft exists. Call the mechanism a hypothesis unless an experiment verified it, and name that experiment. Explain the mechanism with a short code or IR example that a maintainer can follow without opening the files; a list of file:line references does not explain it. **Only suppression:** a **ready-for-review or merged** PR with `Closes #<number>` in its description already carries the trail — skip the post then.

   **Edit-if-last-poster-is-self, else fresh-and-incremental.** Before posting, check the newest comment on the issue: if it's `nv-slang-bot[bot]`, **PATCH it in place** with the full refreshed 5-bullet (no duplicate comment); if a human or another bot has commented since, **POST a fresh comment carrying only the delta** (the new verdict / your reply to them / the changed next-action) — never bury an update inside a comment people already scrolled past, and never re-paste a 5-bullet the reader has already seen.

   ```bash
   N=<number>; REPO={{vars.repo}}
   IDFILE="/workspace/agent/.gh-comments/${REPO//\//-}-$N.id"; mkdir -p "$(dirname "$IDFILE")"
   LAST=$(gh api "repos/$REPO/issues/$N/comments" --jq '.[-1] | "\(.user.login)\t\(.id)"' 2>/dev/null)
   LOGIN=${LAST%%$'\t'*}; LAST_ID=${LAST##*$'\t'}
   if [ "$LOGIN" = "nv-slang-bot[bot]" ] && [ -n "$LAST_ID" ]; then
     # BODY = full refreshed 5-bullet — edited in place
     jq -Rsn --arg b "$BODY" '{body:$b}' | gh api "repos/$REPO/issues/comments/$LAST_ID" --method PATCH --input - --jq '.html_url'
     echo "$LAST_ID" > "$IDFILE"
   else
     # BODY = INCREMENTAL delta only — do NOT re-paste the prior 5-bullet
     jq -Rsn --arg b "$BODY" '{body:$b}' | gh api "repos/$REPO/issues/$N/comments" --method POST --input - --jq '.id' > "$IDFILE"
   fi
   ```

10. **Wait for fixer's [Fix Report]** {#wait} — The fixer → reviewer → fixer chain takes 30-60 min. **The triage chain is NOT closed until you forward the resolution upstream.** While waiting: substantive inbound (fix-report, blocker, abort) → respond; status echoes → nothing (Decision table). Don't poll or re-dispatch.

11. **Forward resolution upstream** {#forward-up} — When `[Fix Report]` lands, compile the [Triage Resolution] 5-bullet. Partial/blocked → still forward, with `blocked: <reason>`. Close every chain explicitly (`### Chain communication`). Re-run step 9 with the final verdict; its edit-if-self and suppression rules apply.

    ```
    send_message(to="parent", in_reply_to=<id-of-fix-report>, text="[Triage Resolution] {{vars.repo}}#<number>: <title>\n\n<fields per Report formats › [Triage Resolution]>")
    ```

## Batch mode

Multiple issues: process ONE at a time (Steps 1–9 fully before next). Multi-issue rollup goes to parent only, not to peer triagers.
