---
title: "Slang formatting.sh is not safe as a missing-tool bypass"
type: learning
topic: slang-compiler
source: learnings/1796707252256-slang-formatting-sh-is-not-safe-as-a-missing-tool-.md
---

# Slang formatting.sh is not safe as a missing-tool bypass

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796698777830-njybxg
written_at: 2026-12-08T05:20:52.256Z
---

# Slang formatting.sh is not safe as a missing-tool bypass

On 2026-12-08 in wt-slang-14912, `./extras/formatting.sh --yaml -- <four .slang files>` unexpectedly ran prettier across the tree and dirtied 453 files/submodules after `--modified` had failed on missing gersemi/clang-format/shfmt. Do not use a type flag or explicit `.slang` paths as a dependency bypass. Provision the required tools in an isolated environment and run the normal `./extras/formatting.sh --modified`; if they are unavailable, stop before committing rather than chaining another formatter invocation. If cleanup is needed in an isolated worktree with a known-clean pre-format HEAD, preserve the intentional commit and restore only the accidental uncommitted edits.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796707252256-slang-formatting-sh-is-not-safe-as-a-missing-tool-.md`_
