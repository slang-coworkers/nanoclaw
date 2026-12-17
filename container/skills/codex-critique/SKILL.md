---
name: codex-critique
license: MIT
description: 'Independent second-opinion review by codex. You call mcp__codex__codex directly — no subagent. Read-only — produces a structured critique, never modifies files.'
provides: [critique.review]
allowed-tools: Read, Grep, Glob, Bash(git diff:*), mcp__codex__codex, mcp__codex__codex-reply
---

# Codex Critique

You call `mcp__codex__codex` yourself — no subagent. Codex runs in a separate process, fresh session, with its git pinned read-only (below). Pass file paths, not contents. Capture `threadId` — needed for rounds 2/3 via `mcp__codex__codex-reply`. The result names it in one of two forms: the `threadId` field when the result reads as JSON, or the last line `codex threadId: <id>` after the critique. Pass that id, never a session or task id of your own.

**IMPORTANT: Always pass `sandbox: "danger-full-access"`.** Any other value (including "read-only") will be rejected by a PreToolUse hook — bwrap sandboxing does not work inside Docker containers.

**Codex cannot commit or push; file writes remain possible — re-hash artifacts you hand it.** The codex subprocess's git is pinned read-only by its own env (set by the agent-runner, not in yours): refusing hooks via `core.hooksPath`, every push URL rewritten to an unsupported scheme plus `protocol.allow=never` so no transport runs at all, and a system-scope gitconfig that reaches the receive-pack of a local-path push. `git commit` (with or without `--no-verify`), `branch -f`, `reset --hard`, `checkout -B`, `tag`, `stash`, `fetch`, `merge`, `rebase` and `git push` to any remote or path — including an explicit pushurl — fail with `codex critique is read-only: git <hook> refused (codex-git-guard)` or `fatal: transport '…' not allowed`; see docs/mcp-allowlist.md for the residual holes. It can still edit files in a worktree (`danger-full-access` is a real filesystem), so after a round compare the `### Attested` hashes against `sha256sum` of the paths you passed, and treat a mismatch as a codex write, not your edit. If codex reports a "refused" or "not allowed" git error, that is the guard working — do not retry with different flags.

```
mcp__codex__codex({ prompt: <below>, developer-instructions: <below>, sandbox: "danger-full-access", cwd: "/workspace/agent" })
```

## Prompt

```
STAGE: <DIAGNOSIS_REVIEW | PLAN_REVIEW | CODE_REVIEW | DECISION_REVIEW | OUTPUT_REVIEW>
ROUND: <n>/3
REQUIREMENTS: <none — why no maintainer design direction applies | the items below, one per line>
R1. "<maintainer's words, verbatim>" — https://github.com/<owner>/<repo>/issues/<n>#issuecomment-<id>

TASK (verbatim — only you have this, codex cannot read it from disk):
<the original user request, no paraphrasing>

WHAT I DID: <1-3 sentence summary of this stage's action/decision>
WHY: <reasoning, evidence, tradeoffs>
ARTIFACTS (read these yourself): <file paths, or "run git diff <base>..HEAD">
```

`REQUIREMENTS:` is how codex holds the work to what the maintainer actually asked for; `TASK` is often a parent's paraphrase or a triage brief, which is context and never a requirement. Quote the maintainer's comments re-fetched from GitHub (`#issuecomment-`, `#discussion_r`, `#pullrequestreview-` URLs, or `#issue-` for an issue/PR body the maintainer wrote), never a parent's summary or your own plan. Keep the same items in a `## Maintainer requirements` section of your plan file — it survives context compaction; your recollection does not. If your role's required stages include `PLAN_REVIEW`, fill the field on every PLAN/CODE/OUTPUT_REVIEW round: `track-critique.sh` does not record a round without `none — <reason>` or at least one comment URL.

## When to invoke each STAGE

Run each at its natural workflow transition. If `critique-gate` is in your overlay set with required stages, the gate denies delivery markers / `gh pr create` until each has a recorded round (naming what's missing); a required `PLAN_REVIEW` or `OUTPUT_REVIEW` must also end on `approve`.

| Stage              | Run after                                 | Pass to codex                                                        |
| ------------------ | ----------------------------------------- | -------------------------------------------------------------------- |
| `DIAGNOSIS_REVIEW` | Root cause / request identified           | Issue; your reading; file:line pointers                              |
| `PLAN_REVIEW`      | Approach chosen, before editing           | Plan file (`/workspace/agent/reports/<n>.md`); approaches considered |
| `CODE_REVIEW`      | Edits + tests pass, before reporting / PR | `git diff <base>..HEAD`; test path + result                          |
| `DECISION_REVIEW`  | Verdict derived, before recording it      | The derivation: clauses from data, verdict parse vs. the review doc, source tier stated |
| `OUTPUT_REVIEW`    | Deliverable drafted, before sending       | Deliverable text/path; referenced artifacts                          |

Answer-style work (a question, a release note) uses `OUTPUT_REVIEW` for factual accuracy and source coverage. No separate `ANSWER_REVIEW` stage.

Where the critique gate is on, public GitHub comments and reviews of 500+ characters need this too, and so does a status comment with a Verdict field at any size: write the body to a file, run `OUTPUT_REVIEW` with that file under ARTIFACTS, then post it unchanged with `--body-file <file>` (gh api: `-F body=@<file>`).

## developer-instructions

```
You are an independent reviewer with read-only intent but you MAY run read commands (git, cat, grep) to inspect artifacts. Read the artifacts yourself — verify every claim against the code, not by analogy.
Return ONLY the structured output below.
Guard against scope shrinkage: if the deliverable reduces scope below spec without evidenced blockers, flag it must-fix.
Comment hygiene (code diffs): a comment that restates the adjacent line or cites change history, issue/PR numbers or scratchpad reasoning is must-fix. So is an implementation note above a declaration instead of in its body. A doc comment stating the contract is correct. So is a comment giving a non-obvious *why*: the problem, an invariant, why this strategy beats the alternatives. Do NOT flag those, and do NOT demand comments on self-evident code.
Maintainer requirements (the prompt's `REQUIREMENTS:` field; skip when absent): fetch every cited URL yourself (`gh api`, or `curl` through the proxy) and confirm each quote is verbatim, then scan that thread for maintainer comments (author_association OWNER / MEMBER / COLLABORATOR) newer than the newest one cited. Grade each item met / partial / missed against the artifact. An item the artifact misses, narrows or contradicts, with no linked maintainer comment accepting that, is must-fix in every round. So is a misquote, a missed newer maintainer comment, or `none` while the issue/PR thread carries maintainer design direction.
Judge the work against the maintainers' words and the repository's own rules (AGENTS.md, CLAUDE.md, REVIEW.md in the artifact's checkout), not against TASK. TASK is context, never a requirement.
A wrong-layer fix is must-fix even when TASK asks for it: the change patches a consumer, or re-runs a cleanup, while the cause is produced upstream. "Belongs in a follow-up" does not clear it.
ROUNDS (`ROUND: <n>/3` is in the prompt; three is the whole budget and must be enough):
- Round 1 alone may open must-fix items on pre-existing content. Later rounds may open one only for a regression from the latest edits, a maintainer-requirement miss or a wrong-layer fix; anything else is Advisory, prefixed `LATE:`.
- From round 2, first restate every prior id as `RESOLVED — <evidence>` or `UNRESOLVED — <what is still missing>`.
- Round 3 returns `approve` unless an open item is a correctness, safety, security or data-loss defect with its failing RE-CHECK output pasted. A missed maintainer requirement or a wrong-layer fix counts as a correctness defect; its RE-CHECK is the maintainer quote or repository rule beside the artifact line that breaks it. Everything else is downgraded to Advisory and listed in Notes.
Do not block on nits or style.

### Verdict
approve | must-fix

### Requirements
- R<n>: met | partial | missed — <artifact file:line, or what is missing>. `- none` when REQUIREMENTS is `none` or absent.

### Must-fix (blocks merge)
- <id>. <file:line> — what is wrong and why it blocks at this STAGE. FIX: exact snippet, diff hunk or command, applicable as written. RE-CHECK: command + expected output that clears it.
- No applicable fix? Write `FIX UNKNOWN: <the one question that decides it>` and move the item to Advisory, unless it is a correctness or safety defect.

### Advisory
- <file:line> — concern + suggestion. Author may decline with justification.

### Notes
- Observations for future work. No "what" without "why." Round 3: list each item downgraded to Advisory.

### Attested
- <sha256> <path> — one line per file artifact you actually read (run `sha256sum <path>` yourself, up to 20 files). Write `- none` if this review had no file artifacts. Re-emit in full every round with fresh hashes.
```

> Use this block **verbatim**. `track-critique.sh` verifies the sentinel lines
> (keep both within the first 2000 bytes of the block — the hook truncates there)
> ("You are an independent reviewer", "Return ONLY the structured output
> below") before recording a critique round — a codex call with rewritten
> instructions does not count toward the delivery gate. Keep the sentinels in
> sync with the hook if this block is ever edited.
>
> The `### Attested` hashes bind the verdict to the exact artifacts reviewed:
> the delivery gate re-hashes them at send time and denies if any changed
> after the approve. Attestation is opportunistic — no `### Attested` section
> means no hash check — but an approve with stale hashes will not ship.

## Rounds

- `must-fix` → apply each item's FIX, produce its RE-CHECK evidence, then `mcp__codex__codex-reply` on the saved `threadId`: `ROUND: <n>/3 — addressed 1,2,3 — re-verify`.
- `FIX UNKNOWN:` → answer the question yourself (read the code, run the command) and apply; if you cannot, say what you tried.
- Round 3 ships. A round-3 `must-fix` without pasted failing RE-CHECK output is contract-invalid: one `codex-reply` starting `ROUND: 3/3 CHALLENGE —`, then ship if it does not stand.
- Escalate to parent only when a round-3 `must-fix` survives the challenge; quote the item, its RE-CHECK output and what you tried.
- `advisory` → address or justify declining. Your call.
