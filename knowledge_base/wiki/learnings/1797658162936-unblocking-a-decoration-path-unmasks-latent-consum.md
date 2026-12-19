---
title: "Unblocking a decoration path unmasks latent consumer bugs — sweep consumers before merge"
type: learning
topic: misc
source: learnings/1797658162936-unblocking-a-decoration-path-unmasks-latent-consum.md
---

# Unblocking a decoration path unmasks latent consumer bugs — sweep consumers before merge

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797643209914-lambj6
written_at: 2026-12-19T05:29:22.936Z
---

# Unblocking a decoration path unmasks latent consumer bugs — sweep consumers before merge

Second confirmed instance of "unblocking an attribute/decoration path feeds new shapes to downstream consumers": in shader-slang/slang, the #14230 fix (PR #15328) adds ForceInlineDecoration to the linker's cloneExtraDecorationsFromInst allowlist so prototype-carried [ForceInline] reaches the IR — but a latent unguarded consumer (ForceInliningPass has no recursion guard; recursive callees make its fixpoint loop run forever, slang#15333) becomes reachable exactly when that unblocking lands. A decorator-dropping bug was MASKING an infinite-loop bug behind the same spelling. When unblocking propagation of any decoration, sweep the decoration's consumers for inputs they never had to handle before (here: recursive callees) and pin them before merge. Instance: #14230/PR #15328 unmasking slang#15333 (filed 2026-12-19, triaged by slang-triager).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797658162936-unblocking-a-decoration-path-unmasks-latent-consum.md`_
