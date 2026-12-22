#!/usr/bin/env python3
"""Ask the group's decision model whose move a chain is when the supervise gate flags it for a nudge
(workflow supervise-nudge, choice question next_move: bot, human or nobody), through decide.sh.

scan.py reads only who wrote last and when, so an approval, a board-sync notice or a maintainer's note
to another maintainer reads as a turn the bot owes. This question reads the thread itself: the issue,
the comments and reviews on it and on the chain's pull request, and the session's last message. The
gate pipes {"thread", "chain", "role"} into one detached run per chain it newly flags for a nudge, and
decide.sh records the answer with the outcome "nudge" in decisions.jsonl. Nothing reads the answer.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

DECIDE_SH = next((p for p in ("/app/hooks/lib/decide.sh", os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "hooks", "lib", "decide.sh")) if os.path.isfile(p)), "")
BOT_LOGINS = {"nv-slang-bot", "nv-slang-bot[bot]"}
INSTRUCTIONS = (
    "The state is a GitHub issue or pull request that this project's bot (nv-slang-bot) has worked on, as it is now: "
    "its comments and reviews oldest first (ours is true for the bot's own account, bot is true for any automated "
    "account), the bot's pull requests for it, the time of the bot's last GitHub activity, and the last message of the "
    "bot's session on it (session_role says what that session does). A long text is cut in the middle. A supervisor "
    "is about to wake that session because the chain looks stuck. Say whose move it is now: who must act next for the "
    "work to go on. Read the comments in order, and the session's last message.")
CRITERIA = {
    "bot": "The bot owes the next step: a person asked the bot a question or for a change, a pull request or a fix, "
           "and no bot reply, push or pull request came after it; a review asked for changes on the bot's pull request "
           "and the bot has not pushed or answered since; the bot said it would do something (open a pull request, post "
           "results, follow up) and has not done it; the session's last message says its work was interrupted, is still "
           "going, or waits on its own build, tests or tools; the bot's pull request needs a rebase or a fix for its own "
           "failing checks.",
    "human": "A person owes the next step: the bot posted its triage, analysis, review, results or a question and no "
             "person has answered since; the bot's pull request is ready and waits for a maintainer's review, approval or "
             "merge; a person approved without asking for anything; a maintainer or another contributor is driving the "
             "fix or said they will handle it; a person asked the bot to stand down or hold.",
    "nobody": "Nothing is owed by anyone: the issue or pull request is closed, merged, fixed elsewhere or superseded; "
              "the newest comments are automated notices that ask for no reply (CI results, board-sync or shepherd "
              "notices, review-skipped notices); the chain was deliberately deferred or parked.",
}
QUESTIONS = {"next_move": {"type": "choice", "instructions": INSTRUCTIONS, "criteria": CRITERIA}}


def cut(text, n):
    """The text without HTML comments, cut in the middle to about n characters."""
    text = re.sub(r"<!--[\s\S]*?-->", "", (text or "").replace("\r", ""))
    return text if len(text) <= n else text[: n * 2 // 3] + " [...] " + text[-(n // 3):]


def entry(item, where):
    """One GitHub comment or review as the question reads it."""
    user = item.get("user") or {}
    login = user.get("login") or ""
    state = (item.get("state") or "").lower()
    return {"login": login, "association": item.get("author_association"),
            "bot": user.get("type") == "Bot" or login.endswith("[bot]"), "ours": login in BOT_LOGINS,
            "at": (item.get("created_at") or item.get("submitted_at") or "")[:16] + "Z", "where": where,
            "kind": f"review {state}" if state else "comment", "body": cut(item.get("body"), 1200)}


def request(data):
    """The decide.sh request for a chain: data holds the gate's thread, scan chain and session role, the issue
    and the comment and review entries as gh read them, and the time."""
    issue, chain = data["issue"], data["chain"]
    comments = sorted(data["comments"], key=lambda c: c["at"])
    pr = chain.get("pr") or {}
    return {"state": {
        "now": data["now"], "chain": data["thread"], "session_role": data["role"],
        "kind": "pull request" if issue.get("pull_request") else "issue", "title": issue.get("title"),
        "author": (issue.get("user") or {}).get("login"), "author_association": issue.get("author_association"),
        "state": issue.get("state"), "labels": sorted(label.get("name") for label in issue.get("labels") or []),
        "body": cut(issue.get("body"), 3000),
        "our_pull_requests": [{"number": pr["number"], "state": str(pr.get("state")).lower()}]
        if pr.get("number") and pr["number"] != chain.get("issue") else [],
        "last_github_activity_by_bot": max((c["at"] for c in comments if c["ours"]), default=None),
        "session_last_message": cut(chain.get("last_outbound_text"), 1500) or None,
        "comments_total": len(comments),
        "comments": comments[:5] + comments[-25:] if len(comments) > 30 else comments,
    }, "questions": QUESTIONS}


def gh(path, *args):
    return subprocess.run(["gh", "api", path, *args], capture_output=True, text=True, timeout=60, check=True).stdout


def gh_list(path):
    """Every item of a paged GitHub list, one compact JSON object per line from gh."""
    return [json.loads(line) for line in gh(path, "--paginate", "--jq", ".[]").splitlines() if line]


def read_thread(chain):
    """The issue and every comment and review on it and on the chain's pull request, read with gh."""
    repo, number = chain["repo"], chain["issue"]
    issue = json.loads(gh(f"repos/{repo}/issues/{number}"))
    pr = (chain.get("pr") or {}).get("number")
    comments = []
    for n in dict.fromkeys(n for n in (number, pr) if n):
        where = f"PR #{n}" if n != number else f"#{n}"
        comments += [entry(c, where) for c in gh_list(f"repos/{repo}/issues/{n}/comments?per_page=100")]
        if n == pr or issue.get("pull_request"):
            comments += [entry(r, where) for r in gh_list(f"repos/{repo}/pulls/{n}/reviews?per_page=100")
                         if r.get("submitted_at")]
    return issue, comments


def main():
    data = json.load(sys.stdin)
    mode = subprocess.run(["bash", DECIDE_SH, "--mode", "supervise-nudge"], capture_output=True, text=True,
                          check=False).stdout.strip() if DECIDE_SH else "off"
    if mode == "off":
        return 0
    try:
        data["issue"], data["comments"] = read_thread(data["chain"])
    except (subprocess.SubprocessError, OSError, ValueError, KeyError):
        return 0
    data["now"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    subprocess.run(["bash", DECIDE_SH, "supervise-nudge", "nudge", data["thread"]], input=json.dumps(request(data)),
                   capture_output=True, text=True, check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
