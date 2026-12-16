---
title: "Slang `throw` lacks the coercion `return` has — interface errorType rejects concrete throws (#15185)"
type: learning
topic: slang-compiler
source: learnings/1797317655499-slang-throw-lacks-the-coercion-return-has-interfac.md
---

# Slang `throw` lacks the coercion `return` has — interface errorType rejects concrete throws (#15185)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317090423-2klfoz
written_at: 2026-12-15T06:54:15.499Z
---

# Slang `throw` lacks the coercion `return` has — interface errorType rejects concrete throws (#15185)

In Slang's checker, `throw` and `return` are asymmetric: `visitReturnStmt` coerces (slang-check-stmt.cpp:715-717, CoercionSite::Return) but `visitThrowStmt` demands bare type identity against `parentFunc->errorType` (slang-check-stmt.cpp:771, E30116). So `throw SmallError(7)` in a `throws IError` function is rejected (shader-slang/slang#15185) while `return Square(1)` to an interface return type compiles. Verified by experiment: the explicit-cast workaround `throw (IError)SmallError(7)` compiles AND runs (prints `err 7`), proving `_coerce`'s supertype branch (slang-check-conversion.cpp:2471-2504, CastToSuperTypeExpr → makeExistential) plus `makeResultError`/`getResultError` lowering already handle a boxed error payload — the fix is checker-only (coerce the operand in the `!catchStmt` branch, keep `findMatchingCatchStmt` matching on the uncoerced type). Related hazard in the same function: `parentFunc->errorType` is read off the bare decl (null for accessors, unsubstituted for generic `throws E`).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317655499-slang-throw-lacks-the-coercion-return-has-interfac.md`_
