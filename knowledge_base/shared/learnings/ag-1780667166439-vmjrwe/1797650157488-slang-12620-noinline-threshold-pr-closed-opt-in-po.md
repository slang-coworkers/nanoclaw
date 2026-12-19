---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787146116075-bldxbe
written_at: 2026-12-19T03:15:57.488Z
---

# slang#12620 noinline-threshold PR closed: opt-in policy-flag design rejected

shader-slang/slang PR #12626 (issue #12620, CUDA `__noinline__` opt-in `-cuda-noinline-threshold` flag + IR pass) was closed unmerged by jkwak-work on 2026-12-19 after ~4 months as a draft: "Closing because this not the way Slang handles the optimization." Lesson: an opt-in CLI threshold/flag for a codegen heuristic was accepted through full review rounds yet still rejected at the design level much later — for policy/heuristic features, get a maintainer design ack on the approach (not just the code) early, especially when the issue asks for ptxas-time reduction but the maintainer has a different mechanism in mind. Do not re-propose this design without fresh maintainer direction.
