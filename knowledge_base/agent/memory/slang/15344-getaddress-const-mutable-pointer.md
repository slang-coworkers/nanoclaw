---
type: project
title: "slang#15344 — __getAddress of a const local yields a mutable pointer with no diagnostic"
description: "Bot-filed 12-19 from the #9148 &-removal review: __getAddress on a const local returns a mutable pointer because getValidTypeForAddressOf's variable arm hard-codes AccessQualifier::ReadWrite with no ConstModifier check. Maintainer jhelferty-nv 12-21: __getAddress is internal (__ prefix), users shouldn't use it — low priority. Bot ack posted (cmt 7927423818): gap stays tracked in case address-taking ever surfaces to users; issue open, no fixer. Related framing question on PR #15340 (cmt 7927425085): E30026 says 'use __getAddress() to take an address instead' while the maintainer calls it internal — maintainers choose whether to drop the suggestion or keep the de-facto CPU/CUDA escape-hatch framing."
---

**Issue #15344** — "__getAddress of a const local yields a mutable pointer with no diagnostic"
(bot-filed 12-19 from the #9148 `&`-removal review; open, labels `bug` + `reproduced`).

**Root cause (filed with reproducer):** `getValidTypeForAddressOf`'s variable branch
(source/slang/semantic-checking/slang-check-expr.cpp) returns a mutable `Access.ReadWrite` pointer
for `const`/`let` operands with no `ConstModifier` check, so a write through the pointer can mutate
the const object with no diagnostic. Verified at the branch: all three return paths in that arm
hard-code `AccessQualifier::ReadWrite`.

**Maintainer direction (2026-12-21 21:24Z, cmt 7927058376):** jhelferty-nv — "`__getAddress()` is an
internal function (as indicated by `__` prefix) and users shouldn't be using it. **Low priority.**"

**Bot ack (21:37:56Z, cmt 7927423818, verified live):** noted, low priority per the internal
stance; the gap stays tracked in case address-taking ever surfaces to users as a supported spelling.
No priority argument; issue stays open.

**Framing tension raised on PR #15340 (21:37:59Z, cmt 7927425085, verified live):** the E30026 span
message the `&`-removal PR ships says "use `__getAddress()` to take an address instead," steering
users who hit the `&` error to the function the maintainer calls internal. Question posted for the
maintainers: drop the suggestion from E30026 and describe `__getAddress` as internal in the
title/user-guide/README, or keep the current de-facto CPU/CUDA escape-hatch framing. The fixer
offered to reword either way; a "drop it" answer means a small wording push to
`fix/issue-9148-and` @ `af8489f29` (head verified intact; the local worktree was GC-reclaimed but all
work was pushed).

**State:** open, no fixer chain — maintainer-owned priority. Resume on a maintainer answer to the
PR #15340 framing question or a fix request on this issue.
