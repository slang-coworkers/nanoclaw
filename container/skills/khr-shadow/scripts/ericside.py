"""The source bot's side of a pair, read from GitLab with GET only.

Notes are read page by page by ``shadow.py`` (so progress survives a request
budget); this module turns them into one side per trigger note:

- Only notes by the source account (numeric id), not system notes, count, and
  only their **trailing** marker (``markers.trailing_marker``). The marker must
  name the thread's project, its trigger type must fit the thread
  (``issue-note`` on an issue, ``merge-request-discussion-note`` with the same
  MR iid on an MR), and its deployment must be ``sourceDeployment`` when set.
- The latest ``complete``, ``failed`` or ``rejected`` reply by note id wins;
  with only ``ack`` or ``partial`` the side is pending.
- The winning reply is read by ``markers.read_reply`` whatever its kind: a
  ``failed`` reply can carry an MR that was published before a later failure.
  A side with a ``created`` or ``updated`` MR counts as ``changed``. A
  ``complete`` reply is ``no-change`` only on the daemon's fixed no-change
  line with no MR URL anywhere, or, on an MR thread, when its one MR line is
  that same MR marked ``unchanged``. Any contradiction in the reply is kept in
  ``conflicts`` and makes the pair undecided.

**The MR's change for this job** (``fetch_mr_changes``) comes only from
verified historical bounds, never from the MR's current state. From the MR's
diff versions, ``to`` is the newest version at or before the reply. ``from``
is that version's ``base_commit_sha`` for a ``created`` MR, or the head of the
newest version before the trigger (the ``ack``) for an ``updated`` one, and
the change is read with ``repository/compare?straight=true`` between exactly
those two commits (``straight=false`` would diff from their merge base). A
missing bound, a ``compare_timeout``, a duplicate MR for one repository, or an
MR not authored by the source account makes that repository *incomplete*: it
is reported, and it can never match.
"""

from __future__ import annotations

import hashlib
import urllib.parse
from datetime import datetime, timezone
from typing import Any

from diffnorm import from_gitlab_entry
from khrread import ReadOnlyGitLab
from markers import (
    TERMINAL,
    Marker,
    parse_markers,
    read_reply,
    tests_category,
    trailing_marker,
)


def thread_path(thread: dict[str, Any]) -> str:
    kind = "issues" if thread["kind"] == "issue" else "merge_requests"
    return f"/api/v4/projects/{int(thread['projectId'])}/{kind}/{int(thread['iid'])}"


def ts(value: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def source_notes(items: list[dict], source_user_id: int) -> list[dict[str, Any]]:
    """The source account's own, non-system notes: id, author id (re-checked on resume), time, body."""
    out = []
    for note in items:
        author = note.get("author") or {}
        if note.get("system") or author.get("id") != source_user_id:
            continue
        out.append(
            {
                "id": int(note["id"]),
                "authorId": author.get("id"),
                "created_at": str(note.get("created_at") or ""),
                "body": str(note.get("body") or ""),
            }
        )
    return out


def marker_fits(marker: Marker, thread: dict[str, Any], deployment: str | None) -> bool:
    if marker.project_id != int(thread["projectId"]) or marker.note_id is None:
        return False
    if deployment and marker.deployment != deployment:
        return False
    if thread["kind"] == "issue":
        return marker.trigger == "issue-note"
    return marker.trigger == "merge-request-discussion-note" and marker.mr_iid == int(
        thread["iid"]
    )


def group_replies(
    notes: list[dict[str, Any]], thread: dict[str, Any], deployment: str | None
) -> tuple[dict[int, list[tuple[int, str, Marker, str]]], int]:
    """``{trigger note id: [(note id, created_at, marker, body)]}`` and how many were ignored."""
    found: dict[int, list[tuple[int, str, Marker, str]]] = {}
    ignored = 0
    for note in notes:
        marker = trailing_marker(note["body"])
        if marker is None:
            if parse_markers(note["body"]):
                ignored += 1  # only marker-like text inside the body
            continue
        if not marker_fits(marker, thread, deployment):
            ignored += 1
            continue
        found.setdefault(marker.note_id, []).append(
            (note["id"], note["created_at"], marker, note["body"])
        )
    return found, ignored


def summarize_replies(
    replies: list[tuple[int, str, Marker, str]],
    host: str,
    thread: dict[str, Any] | None = None,
) -> dict[str, Any]:
    replies = sorted(replies, key=lambda r: r[0])
    terminal = [r for r in replies if r[2].kind in TERMINAL]
    side: dict[str, Any] = {
        "state": "pending",
        "kind": replies[-1][2].kind if replies else None,
        "sourceKey": replies[-1][2].source_key if replies else None,
        "replyNoteIds": [r[0] for r in replies],
        "ackAt": next((r[1] for r in replies if r[2].kind == "ack"), None),
        "outcome": None,
        "mrs": [],
        "foreignLinks": 0,
        "tests": None,
        "conflicts": [],
        "repos": {},
        "note": None,
        "replyAt": None,
    }
    if not terminal:
        return side
    _, created, marker, body = terminal[-1]
    side.update(
        state="final", kind=marker.kind, sourceKey=marker.source_key, replyAt=created
    )
    side["note"] = body
    if marker.kind == "rejected":
        side["outcome"] = "rejected"
        side["tests"] = "none"
        return side
    ev = read_reply(body, host)
    side["tests"] = tests_category(ev.tests)
    side["conflicts"] = ev.conflicts
    side["foreignLinks"] = ev.foreign
    side["mrs"] = [
        {
            "name": m.name,
            "projectPath": m.project_path,
            "iid": m.iid,
            "action": m.action,
        }
        for m in ev.links
    ]
    for m in side["mrs"]:
        if m["action"] != "unchanged":
            side["repos"][m["projectPath"].lower()] = {
                "base": None,
                "head": None,
                "source": None,
                "complete": False,
                "reason": "not read",
                "files": {},
            }
    own_mr_unchanged = (
        thread is not None
        and thread.get("kind") == "mr"
        and len(ev.links) == 1
        and ev.links[0].action == "unchanged"
        and ev.links[0].iid == int(thread["iid"])
    )
    if side["repos"]:
        side["outcome"] = "changed"
    elif marker.kind == "failed":
        side["outcome"] = "failed"
    elif ev.no_change or own_mr_unchanged:
        side["outcome"] = "no-change"
    else:
        side["outcome"] = "no-change"
        side["conflicts"] = sorted(
            {*side["conflicts"], "no-change is not proven by the reply"}
        )
    return side


def _topic_digest(source_key: str) -> str:
    return hashlib.sha256(source_key.encode("utf-8")).hexdigest()[:12]


def _versions_bounds(
    versions: list[dict], action: str, since: datetime | None, until: datetime | None
) -> tuple[str | None, str | None, str]:
    dated = sorted(
        ((ts(v.get("created_at")), v) for v in versions if ts(v.get("created_at"))),
        key=lambda x: (x[0], int(x[1].get("id") or 0)),
    )
    if until is None:
        return None, None, "no-reply-time"
    after = [v for t, v in dated if t <= until]
    if not after:
        return None, None, "no-version-before-reply"
    new = str(after[-1].get("head_commit_sha") or "")
    if action == "updated":
        if since is None:
            return None, None, "no-trigger-time"
        # A queued acknowledgement can precede its predecessor's push.
        # Multiple updates do not establish this request's starting head.
        if sum(since <= t <= until for t, _ in dated) > 1:
            return None, None, "multiple-versions-during-request"
        before = [v for t, v in dated if t < since]
        if not before:
            return None, None, "no-version-before-trigger"
        old = str(before[-1].get("head_commit_sha") or "")
    else:
        old = str(after[-1].get("base_commit_sha") or "")
    if not old or not new:
        return None, None, "version-without-sha"
    return old, new, "versions"


def fetch_mr_changes(
    gl: ReadOnlyGitLab,
    side: dict[str, Any],
    trigger_at: str | None,
    source_user_id: int,
    max_pages: int,
    max_diff_bytes: int,
) -> None:
    """Fill ``side['repos']`` with each linked MR's change for this job (GET only)."""
    since = (
        ts(side.get("ackAt") or trigger_at)
        if (side.get("ackAt") or trigger_at)
        else None
    )
    until = ts(side.get("replyAt")) if side.get("replyAt") else None
    repos: dict[str, dict[str, Any]] = {}
    for mr in side["mrs"]:
        if mr["action"] == "unchanged":
            continue
        key = mr["projectPath"].lower()
        repo = {
            "base": None,
            "head": None,
            "source": None,
            "complete": False,
            "reason": None,
            "files": {},
        }
        if key in repos:
            repos[key].update(complete=False, reason="two MRs for one repository")
            continue
        repos[key] = repo
        enc = urllib.parse.quote(mr["projectPath"], safe="")
        info = gl.get(f"/api/v4/projects/{enc}/merge_requests/{int(mr['iid'])}")
        author = (info.get("author") or {}).get("id")
        branch = str(info.get("source_branch") or "")
        mr["state"] = str(info.get("state") or "")
        if author != source_user_id:
            repo["reason"] = "MR not authored by the source account"
            continue
        if mr["action"] == "created" and not (
            branch.startswith("codex/khrbot-")
            and branch.endswith("-" + _topic_digest(str(side.get("sourceKey") or "")))
        ):
            repo["reason"] = "MR branch is not this request's topic branch"
            continue
        project_id = int(info["project_id"])
        mr_path = f"/api/v4/projects/{project_id}/merge_requests/{int(mr['iid'])}"
        versions = list(gl.paged(mr_path + "/versions", {}, max_pages=max_pages))
        old, new, source = _versions_bounds(versions, mr["action"], since, until)
        repo["source"] = source
        if old is None:
            repo["reason"] = source
            continue
        repo.update(base=old, head=new)
        if old == new:
            repo.update(complete=True)
            continue
        body = gl.get(
            f"/api/v4/projects/{project_id}/repository/compare",
            # straight=true: exactly old..new, not merge-base(old, new)..new.
            {"from": old, "to": new, "straight": "true"},
        )
        if not isinstance(body, dict) or body.get("compare_timeout"):
            repo["reason"] = "compare timed out (partial diffs)"
            continue
        size = 0
        files: dict[str, Any] = {}
        for entry in body.get("diffs") or []:
            size += len(str(entry.get("diff") or "").encode("utf-8"))
            path, change = from_gitlab_entry(entry)
            if not path or path in files:
                repo["reason"] = "unreadable or repeated diff entry"
                break
            files[path] = change.to_json()
        else:
            if size > max_diff_bytes:
                repo["reason"] = "diff larger than maxDiffBytes"
            else:
                repo.update(files=dict(sorted(files.items())), complete=True)
    side["repos"] = dict(sorted(repos.items()))


def discover_page(
    gl: ReadOnlyGitLab, source_user_id: int, after: str, projects: set[int], page: int
) -> tuple[dict[tuple[int, str, int], int], int]:
    """One page of the source bot's comment events: ``{thread: newest note id}``, next page."""
    threads: dict[tuple[int, str, int], int] = {}
    params = {"action": "commented", "after": after, "sort": "asc"}
    items, nxt = gl.page(f"/api/v4/users/{source_user_id}/events", params, page)
    for event in items:
        note = event.get("note") or {}
        pid = event.get("project_id")
        ntype, iid = note.get("noteable_type"), note.get("noteable_iid")
        if pid not in projects or iid is None or ntype not in ("Issue", "MergeRequest"):
            continue
        if trailing_marker(str(note.get("body") or "")) is None:
            continue
        key = (int(pid), "issue" if ntype == "Issue" else "mr", int(iid))
        nid = int(note.get("id") or event.get("target_id") or 0)
        threads[key] = max(threads.get(key, 0), nid)
    return threads, nxt
