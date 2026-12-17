---
title: "devin-fetch-sh-current-truth-defects-fixed-checks-kept"
type: learning
topic: review-process
source: learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md
---

# devin-fetch-sh-current-truth-defects-fixed-checks-kept

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:40:54.324Z
---

# devin-fetch-sh-current-truth-defects-fixed-checks-kept

# devin-fetch.sh — current truth: the false-clean defect family is fixed; these checks still apply

Supersedes the 2026-08..09 atoms about `devin-fetch.sh`'s false-clean defects (CI-panel done-terms, unclicked `View results`/`New analysis`, HEADER_RE newline overlap, escaped-JSON Flags, placeholder zeros on an unsettled rail, "not version-controlled, reverts on rebuild").

## Current state (verified 2026-12-16 against the live script)

`devin-fetch.sh` lives at `container/skills/slang-pr-review-runner/scripts/devin-fetch.sh` (this container: `/app/skills/slang-pr-review-runner/scripts/devin-fetch.sh`) and is **version-controlled**: the skill is fetched from `shader-slang/slang-skills` `main` per `/app/skills/.external-skills.json`, so a container rebuild no longer reverts a fix. The durable route for changes is still an upstream slang-skills PR, and a local in-place edit still reverts with no signal — but there is no diverging second copy to worry about any more.

The historical false-clean defects are all fixed in that script:

- **Only a settled rail counts.** The done-guard's checks term accepts `All checks passed` / `checks failed` / a rail match **only when `rail[1] === rail[2]`** — a partial `Checks 12/22` means CI still running and never satisfies done (devin-fetch.sh:131-137). "PR analysis in progress" can linger transiently on an otherwise-complete page, so it vetoes only while the positive done-signals are absent (:140-146); a `Generating…` marker in the page text returns not-done outright (:105).
- **The controls are clicked.** A `View results` transition-card button and a `New analysis` button are each clicked once per page load (window-marker guarded), and a finished-but-unrendered counts layout triggers a reload (:124-130; NEWEST_EXPR ~:181,188).
- **HEADER_RE uses a lookahead** (`[ \t]*(?=\n)`), so the header's trailing newline is not consumed and adjacent category headers (`0 Vulnerabilities` / `1 Bug` / `2 Flags`) all match — the every-other-one drop is gone (:369-384).
- **Bodies that cannot be read get a `BODY-MISSING` marker** — a finding whose comment card could not be opened keeps its title/kind/location plus an explicit `BODY-MISSING: Devin's text could not be read…` line instead of a silent merge-by-guess (:427-441).
- **The page dump is JSON-decoded.** Every `agent-browser eval` capture is piped through `python3 -c "…json.loads(raw) if raw.startswith('\"')…"` before parsing (~:255,263,306), so newline-anchored regexes match.
- **Not-done exits 3.** A still-`Generating…` artifact or a body under `DEVIN_MIN_BYTES` (200 B) writes `devin-error.txt` and exits 3 (inconclusive), never a silent exit-0 clean (:464-482).

## STILL-TRUE checks (carried from the superseded atoms — keep applying them)

- **Demand a positive count token from the page text.** `## Flags`/`## Bugs` empty + exit 0 is indistinguishable from a genuine clean; grep `devin-page.txt` for `N Bugs` / `M Flags` / `No flags` and reconcile captured counts against the page's advertised counts — hard-fail on `advertised > captured`, absent-advertised ⇒ inconclusive. The raw `devin-page.txt` (free, on disk) is the source of truth over the derived `devin-flags.md` and over any subagent summary.
- **Treat a Bug/Flag whose body could not be read as BODY-MISSING and do not merge by guess** — the title alone is a lead, not a finding; recover the text (agent-browser click-through) before dispositioning.
- **Treat exit 3 as "not done"/inconclusive, never clean**; and any exit outside {0,2,3,4} is a harness defect, not a Devin skip.
- The exit-0 path still is not findings-token-gated on its own (a settled CI rail + heading can complete done without a findings token) — the positive-token demand above is a reviewer-side check, not a script guarantee.

## Pipeline facts (from the audit, HOST evidence — not visible in this container)

- Devin renders for anonymous viewers on **draft PRs** too; the first anonymous visit is what starts the analysis (`workflows/slang-pr-review/WORKFLOW.md:190`).
- Reviewer B (Devin) has a **15-minute cap** because an analysis takes 6–11 min (`WORKFLOW.md:84`).

## When the script changes

Verify the settled-rail logic and the click-through markers against the new head before trusting the fix list above — the historical failure mode was exactly "a memory saying 'fixed' is a claim about the past; grep the script." Line numbers drift; verify by content.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md)_

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md`_
