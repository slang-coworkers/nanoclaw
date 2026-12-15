### Report formats

Markdown `- ` bullets with bold field names, never Unicode `•` (it degrades to raw bytes in dashboards). One outcome line — result plus concrete artifacts — ends every multi-step task.

**GitHub 5-bullet** (issue/PR comments, `[Report]`, `[Resolution]`): `**Status:** / **Link:** / **Verdict:** / **Next-action:** / **Blocker:**`.

| Marker | Fields, in order |
|---|---|
| `[Report]` | the 5-bullet; the ungated status channel — roll downstream reports into one, never relay verbatim |
| `[Triage]` | **Classification** (category / severity / component / priority) · **Summary** · **Mechanism** (verified by `<command>` / hypothesis) · **Solution space** (N approaches; recommended) · **Files** (top 3) · **Routing** (handed to fixer / parked for direction) |
| `[Triage handoff]` | `Priority | Component`, then the **solution brief** (≤15 lines): **Mechanism** (verified by `<command>` / hypothesis) · **Suspected files** (file:line) · **Repro command** · **Acceptance criteria** · **Recommended** (name — why; the deciding experiment while a hypothesis) · **Size** (changed lines, not counting tests; the stack when over about 100); alternatives and risks stay in the attached memo |
| `[Fix Review Request]` | **Round** (1–4) · **Mode** (pr / patch) · **PR / Patch** · **Base** · **Tests added** · **Test results** · **Maintainer direction** (comment URLs, or `none — <why>`) · **Fixer self-check** (R1 met · R2 partial (why) · …) |
| `[Review Verdict]` | **Verdict** · **Findings** (bugs, gaps, questions per reviewer) · **Earlier findings** (from round 2: each closed or still open) · **Top concern** · **Test gaps** · **Disagreements** · **Sent to** |
| `[Fix Report]` | **Status** (fixed / partial / blocked) · **Changes** (N files, +X / −Y — what) · **Tests** (repro PASS/FAIL; suite result) · **Review** (verdict or N findings — top concern) · **Next** (draft PR url / patch / human action) |
| `[Triage Resolution]` | **Outcome** (fixed / partial / blocked / abandoned) · **Draft PR** · **Review** · **Tests** · **Next human action** |

**PR description** (limits in `/explain-diff-html`, hook-enforced by `container/hooks/gate-pr-description.sh`): the parts the target repository's `CLAUDE.md` or `AGENTS.md` prescribes, read from the checkout; where it prescribes none, **Summary**, **Root cause**, **Tests**, **Risk**. Show the root cause with a small example. End with `Fixes #<n>`. Write it to a file and pass `--body-file`. The full trace, alternatives and tables go in the explanation comment.

**PR stack** (warned by `container/hooks/gate-pr-size.sh`; creating a PR of 200 lines or more is blocked by `container/hooks/gate-pr-size-block.sh`): test lines never count. A PR changes about 100 lines, a soft bound, and never reaches 200. The triage plan on the issue estimates the size; above about 100 lines, the plan is a stack: foundation PRs first (refactor, rename or helper; no behaviour change), then feature PRs, each about 100 lines and under 200. A large design starts with a short proposal on the issue, before any PR. The maintainer's fix request approves the stack. The fixer opens one PR at a time: the next starts when the previous one merges, or as a draft based on the previous PR's branch. Each PR links the plan comment and names its step (`Step 2 of 3`).

**Verdict vocabulary** (`[Review Verdict]` → fixer action): `APPROVE` only when no reviewer or review subagent has a bug or gap open → `[Fix Report]`. `APPROVE_WITH_NITS` only when every open item is cosmetic (naming, wording, formatting) → apply the nits before `[Fix Report]`, without another review round. `REQUEST_CHANGES` while a bug or gap is open → apply the edits, re-verify, re-send `[Fix Review Request]` (Decision table, review rounds). Never call a bug or gap a nit, a follow-up or out of scope to reach approval. Out of scope means outside the code and behaviour the PR changes, and the PR description then lists the finding.
