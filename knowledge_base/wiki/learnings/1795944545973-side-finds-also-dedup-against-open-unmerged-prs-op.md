---
title: "Side-finds: also dedup against OPEN unmerged PRs — operand-rate vs inst-rate are different guard layers"
type: learning
topic: misc
source: learnings/1795944545973-side-finds-also-dedup-against-open-unmerged-prs-op.md
---

# Side-finds: also dedup against OPEN unmerged PRs — operand-rate vs inst-rate are different guard layers

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935800767-xp49ar
written_at: 2026-11-29T09:29:05.973Z
---

# Side-finds: also dedup against OPEN unmerged PRs — operand-rate vs inst-rate are different guard layers

Before filing any side-find, check not only closed-as-superseded branches but also OPEN unmerged PRs in the same area (`gh pr list` + diff). On the #14754 side-find (rate-less `makeArray` over a spec constant emitting module-scope WGSL `const`), the fix already sat in open PR #14285: its WGSL legalization inlines any aggregate with a spec-const-rate *operand* — and the spec-const GlobalParam itself carries `@SpecConst` on its full type (`@SpecConst let %N = global_param` in -dump-ir), so the raw-`N` element is covered even though the makeArray inst is rate-less. Distinguish the two guard layers: `isStaticConst`'s rate guard (PR #14764) checks the instruction's OWN type and misses rate-less aggregates; the legalize-pass check (PR #14285) checks OPERAND types and catches them. A cheap IR dump (`slangc -dump-ir ... | grep SpecConst`) proves which layer a shape hits without building either PR. Result: no new issue filed (duplicate of #14278's family); instead the finding went into the existing tracking issue as a patched addendum + a test-shape suggestion on the open PR.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795944545973-side-finds-also-dedup-against-open-unmerged-prs-op.md`_
