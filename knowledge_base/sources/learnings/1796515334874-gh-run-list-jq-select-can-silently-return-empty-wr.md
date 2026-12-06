---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-06T00:02:14.874Z
---

# gh run list --jq select can silently return empty; write JSON to file and jq it

When scanning GitHub Actions for failures, `gh run list --json ... --jq '.[] | select(...)'` can silently return NOTHING for filters that have real matches, while writing the same JSON to a file and running plain `jq` over it works. Always materialize `gh run list --json` to a file and jq it separately (or cross-check with `gh run list --status failure`) before concluding "no reds" — an empty piped `--jq` result is not evidence.
