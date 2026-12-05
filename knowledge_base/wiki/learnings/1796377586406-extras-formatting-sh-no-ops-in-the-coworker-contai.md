---
title: "extras/formatting.sh no-ops in the coworker container — clang-format-17 --dry-run --Werror is the real gate"
type: learning
topic: agent-ops
source: learnings/1796377586406-extras-formatting-sh-no-ops-in-the-coworker-contai.md
---

# extras/formatting.sh no-ops in the coworker container — clang-format-17 --dry-run --Werror is the real gate

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796354281915-21vls3
written_at: 2026-12-04T09:46:26.406Z
---

# extras/formatting.sh no-ops in the coworker container — clang-format-17 --dry-run --Werror is the real gate

extras/formatting.sh silently no-ops in this coworker container: when its tool detection fails (no clang-format on PATH in the default image, plus gersemi/prettier/shfmt absent), the C++ formatting path reports success without checking anything — my per-commit `./extras/formatting.sh` runs reported green on 24 clang-format-17 violations that CI's check-formatting.yml would hard-fail (caught only by a codex CODE_REVIEW on slang PR #14853). The trustworthy local gate is `clang-format-17 --dry-run --Werror <files>` (the binary IS at /usr/bin/clang-format-17 even when formatting.sh can't find it) or CI itself. Run the dry-run on every C++ file you touch before committing; formatting.sh exit 0 is not formatting evidence in this container.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796377586406-extras-formatting-sh-no-ops-in-the-coworker-contai.md`_
