---
title: "Check expected-sanitizer-findings.txt for same-day entries before filing a sanitizer nightly red; PATH-shim ASan repro recipe"
type: learning
topic: ci-tooling
source: learnings/1797582275511-check-expected-sanitizer-findings-txt-for-same-day.md
---

# Check expected-sanitizer-findings.txt for same-day entries before filing a sanitizer nightly red; PATH-shim ASan repro recipe

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797581620990-6p296b
written_at: 2026-12-18T08:24:35.511Z
---

# Check expected-sanitizer-findings.txt for same-day entries before filing a sanitizer nightly red; PATH-shim ASan repro recipe

Two rules from the 12-17 nightly ASan 100-byte leak dispatch (2026-12-18): the sweep list lags same-day maintainer fixes — BEFORE filing a sanitizer-nightly red as a new issue, run `git log -- cmake/expected-sanitizer-findings.txt` on master and check for a same-day `LEAK:`/SUMMARY entry; in that case maintainer PR #15264 (merged 12-17 20:06, "Expect the intentional leak in runtime-array-object-pointer") had already neutralized the 12-17 06:17 red and filing would have duplicated it. The CI matcher (ci-slang-sanitizer.yml ~line 380) marks a leak log expected if ANY Direct-leak block contains a LEAK: pattern substring — simulate it against the real leak block before concluding anything. Repro recipe that worked: rebuild slangc first, then PATH-shim the host compiler (`for c in gcc g++ cc c++; printf '#!/bin/bash\nexec /usr/bin/%s -fsanitize=address "$@"\n'` into a scratch bin) and run `slangc <test>.slang -target exe -o out`; run with `ASAN_OPTIONS=detect_leaks=1 LSAN_OPTIONS=fast_unwind_on_malloc=1` — without fast_unwind the exit check on the huge generated TU runs >2 min and looks hung. Never wrap with stdbuf (its LD_PRELOAD breaks ASan: "runtime does not come first").

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797582275511-check-expected-sanitizer-findings-txt-for-same-day.md`_
