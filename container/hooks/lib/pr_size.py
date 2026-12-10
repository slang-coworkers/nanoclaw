"""PR size warning behind gate-pr-size.sh (run as `python3 pr_size.py <PR URL>`).

Maintainers asked for PRs of about 100 changed lines or less, tests apart. Given the URL of a PR
the agent just created, we read its files from GitHub (`gh api --paginate
repos/<owner>/<repo>/pulls/<n>/files`) and add up the additions and deletions of the files that
are not tests. Above PR_SIZE_WARN_LINES (default 100; 0 = off) we exit 2 with one warning line
on stderr, which Claude Code shows the model and the OpenCode bridge appends to the tool output.
We measure the PR on GitHub, not in a local checkout, because the hook's cwd need not be the
checkout and a fork's base branch can lag upstream. Any failure exits 0 with no output, because
this is a warning and not a gate.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys

DEFAULT_LIMIT = 100
GH_TIMEOUT_SEC = 8
PR_URL_RE = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)")
# A path is a test file when a directory segment is `test` or `tests` or ends with `unit-test` or
# `unit-tests`, or the basename matches one of these globs: the rule of compliance-check's PR
# volume report (compliance_check.py), so the warning and the report count the same lines.
# test_pr_size.py checks they match.
TEST_DIR_SEGMENTS = ("test", "tests")
TEST_DIR_SUFFIXES = ("unit-test", "unit-tests")
TEST_BASENAME_GLOBS = ("test_*", "*_test.*", "*.test.*", "*.spec.*")


def is_test_path(path: str) -> bool:
    """True when `path` is a test file under the rule above."""
    *dirs, base = path.split("/")
    return (any(d in TEST_DIR_SEGMENTS or d.endswith(TEST_DIR_SUFFIXES) for d in dirs)
            or any(fnmatch.fnmatchcase(base, g) for g in TEST_BASENAME_GLOBS))


def non_test_lines(repo: str, number: str) -> int | None:
    """Additions plus deletions of the PR's non-test files, or None when GitHub cannot be read."""
    cmd = ["gh", "api", "--paginate", f"repos/{repo}/pulls/{number}/files?per_page=100",
           "--jq", ".[] | [.filename, .additions, .deletions] | @json"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=GH_TIMEOUT_SEC, check=False)
        if r.returncode != 0:
            return None
        files = [json.loads(line) for line in r.stdout.splitlines() if line.strip()]
        return sum(a + d for name, a, d in files if not is_test_path(name))
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
        return None


def warning(url: str, lines: int, limit: int) -> str:
    """The warning: the count and the limit, what maintainers asked for, and how to split."""
    return (f"PR SIZE WARNING (the PR was created; nothing was blocked): {url} changes {lines:,} non-test lines, "
            f"over the limit of {limit:,}. Maintainers asked for PRs of about 100 changed lines or less, tests apart. "
            "Split a larger change into a stack: first a foundation PR with no behaviour change, then small PRs, "
            "each linking the plan.")


def main(argv: list[str]) -> int:
    raw = os.environ.get("PR_SIZE_WARN_LINES", "").strip()
    limit = int(raw) if raw.isdigit() else DEFAULT_LIMIT
    m = PR_URL_RE.fullmatch(argv[0]) if argv else None
    if limit == 0 or not m:  # 0 turns the warning off
        return 0
    lines = non_test_lines(m.group(1), m.group(2))
    if lines is None or lines <= limit:
        return 0
    print(warning(argv[0], lines, limit), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
