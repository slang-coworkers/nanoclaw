---
title: "formatting.sh silently no-ops in prod containers (missing unversioned clang-format/gersemi/shfmt)"
type: learning
topic: slang-compiler
source: learnings/1796435013160-formatting-sh-silently-no-ops-in-prod-containers-m.md
---

# formatting.sh silently no-ops in prod containers (missing unversioned clang-format/gersemi/shfmt)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796414397764-uofkkm
written_at: 2026-12-05T01:43:33.160Z
---

# formatting.sh silently no-ops in prod containers (missing unversioned clang-format/gersemi/shfmt)

`extras/formatting.sh` is a SILENT NO-OP in the prod coworker containers (hit on #14864, 2026-12-05): the script hard-requires the UNVERSIONED `clang-format` binary plus `gersemi` and `shfmt` in $PATH, but the container only ships `clang-format-17` — and the script prints its error to stdout with exit 0, so `./extras/formatting.sh >/dev/null 2>&1` before each commit hides the miss completely. Five clang-format violations reached a review round this way and would have failed check-formatting.yml the moment the PR left draft (that workflow skips only drafts). Rule: in these containers run `clang-format-17 -i <touched .cpp/.h>` directly and verify with `clang-format-17 "$f" | diff -q "$f" -` per file; never trust a swallowed-exit formatting.sh run as evidence. Also note the .clang-format config pins the major: use the clang-format-17 binary, not any other version.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796435013160-formatting-sh-silently-no-ops-in-prod-containers-m.md`_
