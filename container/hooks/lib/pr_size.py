"""PR size checks behind gate-pr-size.sh (a warning) and gate-pr-size-block.sh (a refusal).

Maintainers asked for PRs of about 100 changed lines or less, tests apart. Given the URL of a PR
the agent just created, we read its files from GitHub (`gh api --paginate
repos/<owner>/<repo>/pulls/<n>/files`) and add up the additions and deletions of the files that
are not tests. Above PR_SIZE_WARN_LINES (default 100; 0 = off) we exit 2 with one warning line
on stderr, which Claude Code shows the model and the OpenCode bridge appends to the tool output.
We measure the PR on GitHub, not in a local checkout, because the hook's cwd need not be the
checkout and a fork's base branch can lag upstream. Any failure exits 0 with no output, because
a PR is never held up by a size we cannot measure.

`python3 pr_size.py --before-create DIR BASE HEAD` refuses a PR before it exists. There is no PR to
read yet, so we count the same lines with git in DIR (local_non_test_lines). At PR_SIZE_BLOCK_LINES
(default 200; 0 = off) or more we exit 2 with the refusal on stderr, which blocks the command.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys

DEFAULT_WARN_LIMIT = 100
DEFAULT_BLOCK_LIMIT = 200
GH_TIMEOUT_SEC = 8
GIT_TIMEOUT_SEC = 2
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


def local_non_test_lines(repo_dir: str, base: str, head: str) -> int | None:
    """Non-test additions plus deletions of a PR from `head` into the branch `base` (empty: origin/HEAD,
    as for `gh pr create`), counted with git in `repo_dir` as GitHub counts them: from the merge base,
    with renames detected. The smallest count over the local copies of `base` (the branch and each
    remote's) wins, so a stale copy cannot inflate it. None when git cannot measure."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", repo_dir, *args], capture_output=True, text=True,
                              timeout=GIT_TIMEOUT_SEC, check=True).stdout
    try:
        base = base or git("symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip().removeprefix("origin/")
        counts = []
        for ref in git("for-each-ref", "--format=%(refname)", f"refs/heads/{base}", f"refs/remotes/*/{base}").split():
            entries, total = iter(git("diff", "--numstat", "-z", "-M", f"{ref}...{head}").split("\0")), 0
            for entry in filter(None, entries):
                added, deleted, path = entry.split("\t")
                if not path:  # a rename: the old path, then the new one GitHub lists the file under
                    next(entries)
                    path = next(entries)
                if added != "-" and not is_test_path(path):  # "-" marks a binary file
                    total += int(added) + int(deleted)
            counts.append(total)
        return min(counts, default=None)
    except (OSError, subprocess.SubprocessError, ValueError, StopIteration):
        return None


def warning(url: str, lines: int, limit: int) -> str:
    """The warning: the count and the limit, what maintainers asked for, and how to split."""
    return (f"PR SIZE WARNING (the PR was created; nothing was blocked): {url} changes {lines:,} non-test lines, "
            f"over the limit of {limit:,}. Maintainers asked for PRs of about 100 changed lines or less, tests apart. "
            "Split a larger change into a stack: first a foundation PR with no behaviour change, then small PRs, "
            "each linking the plan.")


def refusal(lines: int, limit: int) -> str:
    """The refusal: the count and the limit, that tests do not count, and how to split."""
    return (f"PR SIZE BLOCK (no PR was created): this PR would change {lines:,} non-test lines, and a PR must stay "
            f"under {limit:,}; test lines do not count. Split the work into a stack: first a foundation PR with no "
            "behaviour change, then PRs of about 100 lines, each linking the plan.")


def env_limit(name: str, default: int) -> int:
    """The line limit in the environment variable `name`, else `default`; 0 turns its check off."""
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw.isdigit() else default


def main(argv: list[str]) -> int:
    if argv[:1] == ["--before-create"] and len(argv) == 4:
        limit = env_limit("PR_SIZE_BLOCK_LINES", DEFAULT_BLOCK_LIMIT)
        lines = local_non_test_lines(*argv[1:]) if limit else None
        if lines is None or lines < limit:
            return 0
        print(refusal(lines, limit), file=sys.stderr)
        return 2
    limit = env_limit("PR_SIZE_WARN_LINES", DEFAULT_WARN_LIMIT)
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
