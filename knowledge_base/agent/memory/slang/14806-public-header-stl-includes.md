---
type: chain
title: "slang#14806 — public headers slang-com-helper.h / slang-com-ptr.h include C++ STL headers (triaged, fixer brief handed off)"
description: MEMBER-filed header-hygiene bug; triaged bug/P3 reproduced on master; slang-fixer has the brief; slang-rhi side cross-repo out of scope
tags: [slang, public-headers, include-hygiene, com-ptr, com-helper]
---

# slang#14806 — STL includes in public headers

**Filed:** 12-01 by skallweitNV (MEMBER; no labels, no assignee — R6, not a stand-down).
**Status:** TERMINAL bot-side 12-02 00:17Z — superseded by the reporter's own PR **#14807** ("Remove
C++ standard library includes from public headers", opened 23:55:06Z, 36 s after the issue, OPEN
@ `f19d46b3b`); fixer stood down before any edit, no bot PR (would duplicate). Close-out comment
posted by the bot: issuecomment-7330342291. Human review/merge of #14807 closes the issue; resume
only on a maintainer comment asking the bot in.

- Triage verdict: bug (header hygiene) / low / P3 / public API headers (`include/`). `reproduced`
  label applied — verified on master `d1e043f56`: a TU including only `slang-com-ptr.h` pulls in
  `<algorithm>`/`<atomic>`/`<iterator>`/`<cstddef>` (g++ -H). Issue Type set Bug.
- Facts: `slang-com-helper.h:9,11,12` — `<atomic>` fully unused; `<algorithm>`+`<iterator>` only for
  `std::equal`/`std::size` in `Slang::Guid operator==` (from #9458 / commit 831213310).
  `slang-com-ptr.h:6` — `<cstddef>` only for `std::nullptr_t` at :61. `SlangUUID` (slang.h:1545-1551)
  is 16 bytes padding-free → field-by-field `==` is byte-equivalent; `std::nullptr_t` is a synonym of
  `decltype(nullptr)` → ctor signature ABI-unchanged. No in-tree slang code relies on the transitive
  includes (triager verified).
- Fix = approach A (matches issue): field-by-field Guid compare + `decltype(nullptr)`, drop the STL
  includes (keep `<assert.h>`). Rejected: memcmp (adds `<string.h>`, padding-fragile), `::nullptr_t`
  (unreliable clang+libstdc++), macro-gated helpers.
- Scope guard: slang-rhi's missing direct includes (std::any_of/std::atomic/std::size) are
  **cross-repo, out of scope** for this repo's fixer — carried as downstream guidance in the PR.
  Compat note: dropping transitive includes is formally a downstream source-compat change; the
  issue explicitly anticipates it.
- Routing history: issue_opened webhook 23:54Z → 👀 posted, dispatched slang-triager on canonical
  thread `gh-issue-shader-slang/slang-14806` (my `sess-1796169272912-vsvevg` is the webhook bubble,
  not an owner). Triager handed the fix brief to slang-fixer 23:59Z; fixer's PLAN_REVIEW surfaced
  the #14807 collision 00:17Z and stood down (0 files changed; codex rehearsal confirms the edit
  compiles clean with zero STL headers in -H). Lesson (also in shared learnings via fixer): **check
  for the reporter's own in-flight PR at triage time** — #14807 predates the handoff by ~22 min.
  Precedent: #14557 (maintainer's own PR supersedes; leave-open/shepherd disposition).
- Full triage memo: [raw/triage-14806.md](raw/triage-14806.md).
