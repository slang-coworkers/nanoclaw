---
type: chain-record
title: "PR #15210 review chain — Share builtin module data across global sessions"
description: "Human PR (pdeayton-nv) reviewed round 1 at head 006ec28; REQUEST_CHANGES posted; awaiting author response"
tags: [slang, pr-review, chain]
---

# PR #15210 — Share builtin module data across global sessions

Human PR by pdeayton-nv (opened 12-15), NOT a bot PR — review-only chain, no fixer dispatch.
Thread: `gh-pr-shader-slang/slang-15210`. slang-reviewer owns the review session.

## Round 1 (2026-12-16)

- Routed on `pr_ready_for_review` (reason=synchronize) after live verification (open,
  non-draft, no prior nv-slang-bot review; the only session on the thread was my own
  webhook bubble, #14707 pattern).
- Reviewed head: `006ec2887d4c05bc9720f2525aee4068b70659f0`. diff_hash
  `7de5f812fb9ce0ecc57399e9b2f50507c4a30a879dc97d9323b83962672c380c`.
- Verdict: **REQUEST_CHANGES** — 1 bug, 9 gaps, 52+29 clarity (A: 0/9/52; B/Devin: 1 confirmed
  bug; C: 29 clarity, 28 deduped into A's set). Posted to GitHub as review 6372401425
  (61 line comments + 2 in summary) at 006ec28.
- **Double-post accident:** gateway 502 after GitHub had already created the review; the
  reviewer's retry created an identical duplicate (6372446626). COMMENT reviews can't be
  dismissed (422) — both stay, both gate nothing. Do not read "two bot reviews" later as
  two deliberate passes.
- Confirmed bug (Devin, adjudicated by direct code read): `ensurePrivateIRModule`'s
  `privateIR->setName(getNameObj())` (slang-compiler-tu.cpp:71) substitutes the import name
  (`slang/numerics`) for the IR's declared name (`numerics`) on shared standard modules —
  observable via module metadata after re-serialization. Reviewer A's clarity item at
  slang-compiler-tu.cpp:56 wrongly assumed the texts match (documented in adjudication).
- Gap themes: missing concurrent-serialization regression test, precompile-COW never
  exercised through `precompileForTarget`, per-type extension watermark untested, GLSL
  privacy carve-out unasserted, `sharedStandardModuleIdentity` silently skips on
  Linux/macOS (lib vs bin path), vacuous association-lookup assertion, stale docs
  (README + user guide), stale `setIRModule` contract comment.

- **Maintainer slop-flag (12-16, tangent-vector) — resolved:** he challenged the 19852 gap
  comment's terms. "watermark" was the review's own coinage (reviewer confirmed by grep;
  code names are `processedModuleCount` / deleted `m_candidateExtensionListsBuiltForModuleCount`);
  "ad hoc" and "reflection" were precedented (PR-deleted comments / the PR's own new comment).
  Review comment rewritten in place (id 4946830686), thread answered (discussion_r4953149526),
  finding survives restatement (no test drives the `!m_module` per-type incremental path via
  reflection APIs). Reviewer appended a learning: use the code's own vocabulary in review
  comments, never coined concept names.

## Debounce data for future `synchronize` re-fires

Last reviewed head: 006ec28 (REQUEST_CHANGES). On a new `pr_ready_for_review`, compare
`006ec28...<newHead>` for substance before re-routing to slang-reviewer. If the author
mentions the bot (`pr_mention`), route to the reviewer's session on the thread.
