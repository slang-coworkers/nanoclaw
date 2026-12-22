"""Bot-hold check behind gate-bot-hold.sh (run as `python3 bot_hold.py`).

A GitHub write is refused when the issue or pull request it acts on carries the hold label
(BOT_HOLD_LABEL, `no-bot` by default): a person asked the bot to stay off the item, so the bot
posts nothing on it and changes nothing on it. The host stops the item's sessions and drops its
deliveries (src/modules/agent-to-agent/bot-hold-gate.ts); this check holds for every session,
the Orchestrator's included, whatever the session remembers.

The writes it reads from the PreToolUse hook JSON on stdin:

  Bash  `gh issue|pr <verb>` for a verb that changes the item (comment, review, edit, close,
        merge, ...) on a number, a URL, a branch or the current branch; and `gh api` with a
        method other than GET (gh POSTs when fields are given) on
        `repos/<owner>/<repo>/(issues|pulls)/<n>` or below, or on a comment by id. Variables
        set in the same command are read (github_comment_body.Reader).
  MCP   a GitHub MCP tool that is not a read (get_, list_, search_) and names owner, repo and
        issue_number or pull_number.

The labels are read with gh in the call's working directory, so gh resolves `{owner}/{repo}`
and the current branch the way the write would. Exit 0 = allow, exit 2 = deny with one line on
stderr. A write whose labels cannot be read is refused too: the gate cannot show the item is free.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import github_comment_body as gcb  # command reader with same-command variables
import pr_description as pd

LABEL = (os.environ.get("BOT_HOLD_LABEL") or "no-bot").strip().lower()
WRITE_VERBS = {
    "issue": {"comment", "edit", "close", "reopen", "lock", "unlock", "pin", "unpin", "transfer", "delete", "develop"},
    "pr": {"comment", "review", "edit", "close", "reopen", "merge", "ready", "lock", "unlock", "update-branch"},
}
# Flags that take a value, so the item argument is the first word that is neither a flag nor a
# flag's value. `gh pr merge -m/-r/-s/-d` and `gh pr review -a/-c/-r` are booleans.
VALUE_FLAGS = {"-b", "--body", "-F", "--body-file", "-R", "--repo", "-t", "--title", "-m", "--milestone",
               "-c", "--comment", "-r", "--reason", "-n", "--name", "-B", "--base", "--branch-repo",
               "--add-label", "--remove-label", "--add-assignee", "--remove-assignee",
               "--add-reviewer", "--remove-reviewer", "--add-project", "--remove-project"}
VERB_VALUE_FLAGS = {
    ("pr", "merge"): {"-b", "--body", "-F", "--body-file", "-R", "--repo", "-t", "--subject",
                      "-A", "--author-email", "--match-head-commit"},
    ("pr", "review"): {"-b", "--body", "-F", "--body-file", "-R", "--repo"},
}
ITEM_URL_RE = re.compile(r"github\.com/([\w.-]+/[\w.-]+)/(?:issues|pull)/(\d+)")
ITEM_ENDPOINT_RE = re.compile(r"(?:^|/)repos/([^/]+/[^/]+)/(?:issues|pulls)/(\d+)(?:/|$)")
COMMENT_ENDPOINT_RE = re.compile(r"(?:^|/)repos/([^/]+/[^/]+)/(issues|pulls)/comments/(\d+)(?:/|$)")
READ_TOOL_RE = re.compile(r"^mcp__github__(?:get|list|search)_")
LABELS_JQ = "{labels: [.labels[].name], url: .html_url}"


class Unknown(Exception):
    """The labels of the item a write names could not be read."""


def gh_json(args: list[str], cwd: str) -> dict:
    try:
        p = subprocess.run(["gh", *args], cwd=cwd or None, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unknown(str(e)) from e
    if p.returncode != 0:
        lines = (p.stderr or p.stdout).strip().splitlines()
        raise Unknown(lines[-1] if lines else f"gh exit {p.returncode}")
    try:
        return json.loads(p.stdout)
    except ValueError as e:
        raise Unknown("gh printed no JSON") from e


def issue_labels(repo: str, number: str, cwd: str) -> dict:
    """{labels, url} of issue or pull request `number` (the issues endpoint serves both)."""
    return gh_json(["api", f"repos/{repo}/issues/{number}", "--jq", LABELS_JQ], cwd)


def gh_verb_item(noun: str, verb: str, args: list[str], cwd: str) -> dict:
    flags, pos = pd.parse_flags(args, VERB_VALUE_FLAGS.get((noun, verb), VALUE_FLAGS))
    repo = next((v for n, v in flags if n in ("-R", "--repo") and v), "")
    target = pos[0] if pos else ""
    m = ITEM_URL_RE.search(target)
    if m:
        return issue_labels(m.group(1), m.group(2), cwd)
    if target.isdigit():
        return issue_labels(repo or "{owner}/{repo}", target, cwd)
    # A pull request named by branch, or the current branch's.
    view = ["pr", "view", *([target] if target else []), *(["-R", repo] if repo else [])]
    return gh_json([*view, "--json", "labels,url", "--jq", "{labels: [.labels[].name], url}"], cwd)


def gh_api_item(args: list[str], reader: gcb.Reader, cwd: str) -> dict | None:
    flags, pos = pd.parse_flags(args, pd.API_FLAGS_WITH_VALUE)
    if not pos:
        return None
    methods = [v for n, v in flags if n in ("-X", "--method") and v]
    fields = any(n in ("-f", "--raw-field", "-F", "--field", "--input") for n, _ in flags)
    if (methods[-1].upper() if methods else ("POST" if fields else "GET")) == "GET":
        return None
    endpoint = reader.resolve(pos[0]).split("?")[0]
    m = ITEM_ENDPOINT_RE.search(endpoint)
    if m:
        return issue_labels(m.group(1), m.group(2), cwd)
    m = COMMENT_ENDPOINT_RE.search(endpoint)
    if m:
        url = gh_json(["api", f"repos/{m.group(1)}/{m.group(2)}/comments/{m.group(3)}",
                       "--jq", "{url: (.issue_url // .pull_request_url)}"], cwd).get("url") or ""
        n = url.rstrip("/").rsplit("/", 1)[-1]
        return issue_labels(m.group(1), n, cwd) if n.isdigit() else None
    return None


def written_items(hook: dict) -> list[dict]:
    """{labels, url} of every issue or pull request the call would write to."""
    tool, ti, cwd = hook.get("tool_name") or "", hook.get("tool_input") or {}, hook.get("cwd") or ""
    if tool.startswith("mcp__github__"):
        number = ti.get("issue_number") or ti.get("pull_number") or ti.get("pullNumber")
        if READ_TOOL_RE.match(tool) or not (ti.get("owner") and ti.get("repo") and number):
            return []
        return [issue_labels(f"{ti['owner']}/{ti['repo']}", str(number), cwd)]
    if tool != "Bash":
        return []
    reader = gcb.Reader(ti.get("command") or "", cwd)
    items = []
    for _sep, seg in reader.segs:
        gi = pd.command_word(seg)
        if gi is None or (seg[gi] != "gh" and not seg[gi].endswith("/gh")):
            continue
        rest = [reader.resolve(t) for t in seg[gi + 1:] if not pd.PLACEHOLDER_RE.fullmatch(t)]
        if len(rest) >= 2 and rest[1] in WRITE_VERBS.get(rest[0], ()):
            items.append(gh_verb_item(rest[0], rest[1], rest[2:], cwd))
        elif rest and rest[0] == "api":
            item = gh_api_item(rest[1:], reader, cwd)
            if item is not None:
                items.append(item)
    return items


def main() -> int:
    try:
        hook = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        items = written_items(hook)
    except Unknown as e:
        print(f"BOT HOLD CHECK FAILED: could not read the labels of the issue or pull request this call "
              f"writes to ({e}), so it is refused. Retry once; if it fails again, do not write.", file=sys.stderr)
        return 2
    for item in items:
        if LABEL in {str(n).lower() for n in item.get("labels") or []}:
            print(f"BOT HOLD: {item.get('url') or 'this item'} has the {LABEL} label: a person asked the bot to "
                  f"stay off it. Post nothing on it, change nothing on it, do no more work on it, and stop.",
                  file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
