---
type: chain-record
title: "#9177 — findEntryPoint module/link semantics: docs PR ask, parked awaiting bot-fix trigger"
description: Triage chain for shader-slang/slang#9177 (Entry points not found in imported modules) — maintainer-directed docs+tests ask with no fix_requested flag; parked awaiting explicit trigger; triager one-shot re-check 2026-12-24.
tags: [slang, triage, docs, host-api, parked]
---

# #9177 — findEntryPoint module/link semantics (docs problem)

## Status

FIX COMPLETE, PARKED on maintainer decision (2026-12-19): draft **PR #15331** (head 248cf5b2a
after the reviewer addendum precision fix — the `getTargetCode` auto-include fallback sees
imports only post-link, so the documented codegen exception is scoped to linked programs and
names the reflection/codegen split; commits e20a5e09a + 248cf5b2a; still docs-only,
3 files +196/−10, label `pr: non-breaking`) — `include/slang.h` doc comments (module-scoped
discovery, explicit `IEntryPoint` composition rule + `getTargetCode` auto-include codegen
exception, symmetric failure contracts), `docs/user-guide/08-compiling.md` Entry Points +
Composition sections, new `tools/slang-unit-test/unit-test-entry-point-scoping.cpp` pinning every
documented contract. Full `slang-test slang-unit-test-tool/` 748/748; 4 review rounds,
APPROVE_WITH_NITS (13 + 4 findings all applied); receipts verified by Main 12-19.
**PR held draft BY DESIGN until a maintainer answers the parked question** (should a linked
program discover all transitively imported entry points at reflection level — issue cmts
7819797538 + 7873044361); NOT a weekly-undraft ready-flip candidate. After the answer: flip +
review/merge. Supervisor disposition `advisory:maintainer-decision`, artifact = PR #15331.

## Origin

Webhook `github.pr_mention` 2026-12-17: jkwak-work (MEMBER) comment 7819543832 —
"@nv-slang-bot this appears to be a documentation problem. Make a PR as described by Yong"
(linking csyonghe's comment 7816726743). **No `fix_requested` flag** — the host's triggers are the
`bot-fix` label or an exact `@nv-slang-bot fix` comment, so a fixer chain cannot start from the
mention alone; routed to slang-triager as an ordinary comment.

## Triage result (triager, verified by code read of top-of-tree 3e68cd487; no runtime repro)

- Classification: documentation (API semantics) / low / docs + modules (host API) / P3. Not a dupe.
- **Claim 1 (module-side) matches by design**: `Module::findEntryPointByName`
  (source/slang/slang-module.cpp:105-114) searches only the module's own `m_entryPoints`.
- **Claim 2 (linked-program side) is NOT current behavior**: `Module::getEntryPointCount()` returns
  0 (slang-module.h:358); `CompositeComponentType` unions only children' `getEntryPointCount`
  (slang-linkable-impls.cpp:59-67); `findEntryPointByName` doesn't exist on `IComponentType` —
  linked programs expose only explicitly composed `IEntryPoint` components, so they discover NO
  module-defined entry points (not even the caller module's own).
- Solution space: (A, recommended) docs + new slang-unit-test pinning current semantics — doc
  comments slang.h:5853-5884, user-guide 08-compiling.md:946+, test modeled on
  unit-test-binary-module-dependency-path.cpp; (B) implement cross-module discovery on linked
  programs per csyonghe's claim 2 — ABI-sensitive API addition, maintainer decision; (C) docs-only
  rejected (Yong asked for pinning tests).
- Factual reply posted: comment 7819797538 (module-side matches by design; claim-2 gap flagged;
  bot-fix pointer given to jkwak-work).
- Triager memo: `/workspace/agent/../<triager-group>/memory/issues/triage-9177.md` (triager's own workspace).

## Next

- If a `github.fix_requested` webhook arrives → route to the triager's session on the canonical
  thread (fixer handoff per its [Triage handoff], approach A unless maintainer picks B).
- If the claim-2 gap is confirmed as desired behavior by maintainers, that half is a separate
  feature/API decision — do not fold into the docs PR.
