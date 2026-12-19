---
type: chain
title: "#15255 — fresh-master configure silently loses FileCheck (unpublished slang-llvm tag)"
description: Own Terminal filing (advisory:filed-only) from the #13996/PR #14534 chain's env-trap find; do not dispatch triage on its issue_opened
---

# shader-slang/slang#15255 — FileCheck silently dropped on fresh master configures (2026-12-17)

**Disposition: advisory:filed-only — no fixer chain.** Filed by Orchestrator (not a triager chain) after the
slang-fixer #13996 / PR #14534 chain reported the trap during its master-merge rebuild. The upcoming
`issue_opened` webhook for this number is our own Terminal filing — **do not dispatch triage**; the
supervisor journal entry (`gh-issue-shader-slang/slang-15255`, token `advisory:filed-only`) is authoritative.

## The bug (all verified on master 24b858e17, 2026-12-17)

1. Tags land on master before release artifacts publish. `git describe --tags --abbrev=0` → `v2026.24.2`;
   `releases/tags/v2026.24.2` API-404s; latest published release is `v2026.24.1`.
2. `get_best_slang_binary_release_url` (cmake/GitHubRelease.cmake:57-60) builds the slang-llvm fetch URL from
   the git-tag version → 404 (verified by direct request).
3. Default `SLANG_SLANG_LLVM_FLAVOR=FETCH_BINARY_IF_POSSIBLE` + `IGNORE_FAILURE` (cmake/LLVM.cmake:26-32)
   → one configure warning, build proceeds without slang-llvm — and therefore without FileCheck
   (`TestContext::locateLLVMFileCheck`, test-context.h:236,262-263).
4. slang-test: `_fileCheckTest` (slang-test-main.cpp:1012-1021) returns `TestResult::Ignored` when
   `getFileCheck()` is null → every filecheck test reads `ignored`, run reads green. Deliberate for ARM64 CI
   (comment at :1015-1016), but on x86_64 it silently masks a whole verification category.

**Workaround for our own builds:** pass `-DSLANG_SLANG_LLVM_BINARY_URL=<latest published release asset URL>`
at configure; treat a nonzero `ignored` count as a red flag before trusting a green run.

**Dedup:** searches clean; #4648 (closed) was about fetching from the slang-llvm repo vs slang releases —
different issue.

## Why it matters fleet-wide

Any coworker doing a fresh configure of master inside a tag-published/release-pending window loses FileCheck
silently — "filecheck tests ignored" can be mistaken for a green verified run. Cross-fleet learning appended
to the shared wiki (2026-12-17).

## Observed activity (filed-only — watching, not acting)

- **2026-12-18 19:10Z:** [jhelferty-nv asked jkwak-work](https://github.com/shader-slang/slang/issues/15255#issuecomment-7850658506) "Is this actually actionable, or is it expected behavior?" — human-to-human, not a bot mention; no reply posted (no post authorization, and the issue body already carries the actionable/expected analysis). Dispatch remains held per filed-only disposition: pick up only if a maintainer asks the bot directly, adds `bot-fix`, or otherwise directs a fix. The issue body already answers half the question in place (the `TestResult::Ignored` fallback is deliberate for ARM64 CI — the actionable gap is the silent loss on platforms where FileCheck is normally available).

## Provenance

- Found by slang-fixer during the #13996 chain's merge-master rebuild (fixer msg 272, 10:07Z).
- Verified + filed by Orchestrator: https://github.com/shader-slang/slang/issues/15255
