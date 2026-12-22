"""Shadow scope check of a PR the agent just created: is each changed hunk needed for the linked issue?

gate-pr-size.sh starts us detached after a command creates a PR, when lib/decide.sh puts the
workflow `scope-check` in shadow or act. Maintainers ask bot PRs to stay on their issue, and
reviewers ask for unrelated hunks (a drive-by refactor, a rewritten comment, an edit to an
existing test) to be reverted. We read the PR, its issue and its files from GitHub, split each
file's patch into hunks and ask the decision model one noul question per hunk. decide.sh logs each
answer with the current outcome `posted` and a ref naming the hunk; nothing here changes the PR.
A PR whose title or body names no issue is not asked about: there is nothing to judge it against.
Any failure exits 0 with no output.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

MAX_HUNKS = 20
HUNK_LINES = 80
GH_TIMEOUT_SEC = 20
PR_URL_RE = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)")
ISSUE_RE = re.compile(r"\b(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?)\s+#(\d+)", re.IGNORECASE)
QUESTION = (
    "Is this hunk needed to resolve the linked issue? Yes when it is part of the fix, a test of the "
    "fix, or documentation of it. No when it is an unrelated refactor or rename, a rewrite of an "
    "existing comment that the fix does not need, a reformat, a drive-by fix, an edit to an existing "
    "test where a new test would do, or a change to a different feature."
)


def trim(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n] + "\n[...truncated]"


def linked_issue(title: str, body: str) -> int | None:
    """The issue the PR fixes: the first `Fix #N` (or Fixes, Closes, Resolves) in the title, else in the body."""
    m = ISSUE_RE.search(title or "") or ISSUE_RE.search(body or "")
    return int(m.group(1)) if m else None


def hunks(patch: str) -> list[list[str]]:
    """The hunks of one file's unified-diff patch, each a list of lines from its `@@` header on."""
    out: list[list[str]] = []
    for line in (patch or "").splitlines():
        if line.startswith("@@") or not out:
            out.append([])
        out[-1].append(line)
    return [h for h in out if h[0].startswith("@@") and any(l[:1] in "+-" for l in h[1:])]


def requests(pr: dict, issue: dict, files: list[dict]) -> list[tuple[str, dict]]:
    """(ref, decide.sh request) for each hunk of the PR's files, at most MAX_HUNKS, in file order."""
    names = [f["filename"] for f in files]
    head = {"issue": f"#{issue['number']} {issue.get('title') or ''}\n\n" + trim(issue.get("body") or "", 1500),
            "pull_request": (pr.get("title") or "") + "\n\n" + trim(pr.get("body") or "", 900),
            "changed_files": names}
    out = []
    for f in files:
        for h in hunks(f.get("patch") or ""):
            shown = "\n".join(h[:HUNK_LINES]) + ("\n[...more lines]" if len(h) > HUNK_LINES else "")
            state = {**head, "file": f["filename"], "hunk": shown}
            out.append((f"{f['filename']} {h[0].split(' @@')[0]} @@",
                        {"state": state, "questions": {"needed": {"type": "noul", "instructions": QUESTION}}}))
    return out[:MAX_HUNKS]


def gh_json(path: str, paginate: bool = False):
    """GitHub's JSON for `path`; with paginate, the items of every page (one per line from `--jq`)."""
    cmd = ["gh", "api", *(["--paginate", "--jq", ".[] | @json"] if paginate else []), path]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=GH_TIMEOUT_SEC, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()] if paginate else json.loads(out)


def main(url: str) -> None:
    m = PR_URL_RE.search(url)
    if not m:
        return
    repo, number = m.groups()
    pr = gh_json(f"repos/{repo}/pulls/{number}")
    n = linked_issue(pr.get("title") or "", pr.get("body") or "")
    if n is None:
        return
    issue = gh_json(f"repos/{repo}/issues/{n}")
    files = gh_json(f"repos/{repo}/pulls/{number}/files?per_page=100", paginate=True)
    decide = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decide.sh")
    for ref, req in requests(pr, issue, [f for f in files if f.get("status") != "removed"]):
        subprocess.run(["bash", decide, "scope-check", "posted", f"{repo}#{number} {ref}"],
                       input=json.dumps(req), capture_output=True, text=True, timeout=60, check=False)


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "")
    except Exception:  # noqa: BLE001, S110 - a shadow check never reports its own failure
        pass
