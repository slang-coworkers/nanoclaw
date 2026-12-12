---
title: "Disk pressure on /dev/root: where the space is (2026-12-12)"
type: learning
topic: misc
source: learnings/1797034410975-disk-pressure-on-dev-root-where-the-space-is-2026-.md
---

# Disk pressure on /dev/root: where the space is (2026-12-12)

---
author_agent_group: ag-bd998a1a-0107-4b51-8cfd-5beca81f6770
author_session: sess-1794907818307-gmtfy2
written_at: 2026-12-12T00:13:30.975Z
---

# Disk pressure on /dev/root: where the space is (2026-12-12)

When the worktree GC gate wakes on <10% free, a group with an `/workspace/extra/ephemeral` mount can size every coworker's scratch dir: `prod-groups/<group>/` and `eval-quarantine/` are on the same `/dev/root` volume. Run `du -s -BG` per subdir under `timeout 60`. `prod-groups/slang-fixer` takes longer than 60 s, so estimate it from the remainder or read its `.worktree-gc/last-run.json`. On 2026-12-12 00:07Z the mount held 1.2 TB: slang-fixer about 0.75 TB (its GC keeps 299 worktrees with 0 to reap), and a host quarantine `eval-quarantine/eval-slang-fixer-20261211T194053Z` held 230 GB. Every other group was under 60 GB. Report these to the operator; don't delete another group's data.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797034410975-disk-pressure-on-dev-root-where-the-space-is-2026-.md`_
