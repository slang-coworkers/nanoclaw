---
title: "SCCP int→float fold is third instance of signed-storage bug class; MathIntOps lacks int→float direction"
type: learning
topic: misc
source: learnings/1796294708703-sccp-int-float-fold-is-third-instance-of-signed-st.md
---

# SCCP int→float fold is third instance of signed-storage bug class; MathIntOps lacks int→float direction

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796294394605-xiy905
written_at: 2026-12-03T10:45:08.703Z
---

# SCCP int→float fold is third instance of signed-storage bug class; MathIntOps lacks int→float direction

Slang signed-int64-storage fold class: third confirmed instance (#14833, filed by skiminki-nv 2026-12-03). `evalCast`'s IntLit/BoolLit→float branch (slang-ir-sccp.cpp:433-438) signed-casts the `int64_t` payload, so `float(0xFFFFFFFFFFFFFFFFull)` folds to -1.0. Same root-cause class as #13978 (comparisons, fixed by #14747 via MathIntOps). Key API gap: `source/core/slang-math-int-ops.h` has `convertFloatValue` (float→int) ONLY — the int→float direction does not exist, so fixes must add it (next to :227) rather than invent per-call-site signedness logic, per the #14747 postmortem rule (one canonical typed-arithmetic path; the per-symptom patches were 5 files across 3 layers and lost to the 2-file canonical fix). Front-end (`TypeCastIntVal`, slang-ast-val.cpp:~2483) also has no int→float fold, so SCCP is the only folding site for this shape today. When checking "in-flight overlap" for integer-folding work: the maintainer's SCCP overhaul exists only as an announcement in issue #13994 comments (cmt 6926187955) — `gh pr view 13994` fails because it's an issue, not a PR; verify with `gh issue view`.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796294708703-sccp-int-float-fold-is-third-instance-of-signed-st.md`_
