"""The source bot's side of a pair, read from GitLab with GET only.

For one issue or MR thread, the notes the source bot wrote (by numeric author
id) are scanned for reply markers. Markers are grouped by the trigger note id
at the end of their source key. Per trigger, the latest terminal reply
(``complete``, ``failed``, ``rejected``) by note id wins. With only ``ack`` or
``partial`` replies the request is still pending on that side.

For a ``complete`` reply, the Draft MR links give the changed repositories.
Their diffs are read only when our side has changed files too (otherwise the
outcome alone decides). Each MR's change is read from its diff
versions (``…/merge_requests/<iid>/versions``, then ``…/repository/compare``):
up to the newest version at or before the reply, from that version's base for
an MR the reply says it ``created``, or from the newest version before the
trigger (the ``ack``) for one it ``updated``. So a later follow-up push is not
counted. Without versions the whole MR diff is used (``…/diffs``, falling back
to ``…/changes``). ``unchanged`` links carry no change.

Every request goes through ``ReadOnlyGitLab``: GET to ``/api/v4`` on the one
configured host, no redirects, no credential, a request budget.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime, timezone
from typing import Any

from diffnorm import FileChange, parse_hunks
from khrread import GitLabError, ReadOnlyGitLab
from markers import (
    TERMINAL,
    Marker,
    parse_markers,
    parse_mr_links,
    parse_test_results,
    tests_category,
)


def _thread_path(thread: dict[str, Any]) -> str:
    kind = "issues" if thread["kind"] == "issue" else "merge_requests"
    return f"/api/v4/projects/{int(thread['projectId'])}/{kind}/{int(thread['iid'])}"


def _ts(value: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def read_thread_markers(
    gl: ReadOnlyGitLab,
    thread: dict[str, Any],
    source_user_id: int,
    deployment: str | None,
    max_pages: int,
) -> tuple[dict[int, list[tuple[int, str, Marker]]], dict[int, dict[str, Any]], int]:
    """``{trigger note id: [(note id, created_at, marker)]}``, those notes, and ignored count."""
    found: dict[int, list[tuple[int, str, Marker]]] = {}
    notes: dict[int, dict[str, Any]] = {}
    ignored = 0
    path = _thread_path(thread) + "/notes"
    params = {"sort": "asc", "order_by": "created_at"}
    for note in gl.paged(path, params, max_pages=max_pages):
        author = note.get("author") or {}
        if note.get("system") or author.get("id") != source_user_id:
            continue
        for marker in parse_markers(str(note.get("body") or "")):
            if (
                marker.project_id != int(thread["projectId"])
                or marker.note_id is None
                or (deployment and marker.deployment != deployment)
            ):
                ignored += 1
                continue
            nid = int(note["id"])
            found.setdefault(marker.note_id, []).append(
                (nid, str(note.get("created_at") or ""), marker)
            )
            notes[nid] = note
    return found, notes, ignored


def summarize_replies(
    replies: list[tuple[int, str, Marker]], notes: dict[int, dict[str, Any]], host: str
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
        "repos": {},
        "diffSource": {},
        "note": None,
        "replyAt": None,
    }
    if not terminal:
        return side
    note_id, created, marker = terminal[-1]
    body = str(notes[note_id].get("body") or "")
    side.update(
        state="final", kind=marker.kind, sourceKey=marker.source_key, replyAt=created
    )
    side["note"] = body
    side["tests"] = tests_category(parse_test_results(body))
    if marker.kind == "complete":
        links, foreign = parse_mr_links(body, host)
        side["mrs"] = [
            {
                "name": m.name,
                "projectPath": m.project_path,
                "iid": m.iid,
                "action": m.action,
            }
            for m in links
        ]
        side["foreignLinks"] = foreign
        side["outcome"] = (
            "changed" if any(m.action != "unchanged" for m in links) else "no-change"
        )
    else:
        side["outcome"] = marker.kind  # failed | rejected
    return side


def _files_from_entries(
    entries: list[dict[str, Any]], limit: int
) -> dict[str, FileChange]:
    files: dict[str, FileChange] = {}
    size = 0
    for e in entries:
        path = str(e.get("new_path") or e.get("old_path") or "")
        if not path:
            continue
        text = str(e.get("diff") or "")
        size += len(text.encode("utf-8"))
        change = parse_hunks(text)
        if (
            size > limit
            or e.get("too_large")
            or e.get("collapsed")
            or (not text and not e.get("new_file") and not e.get("deleted_file"))
        ):
            change = FileChange(opaque=True)
        prev = files.get(path)
        if prev is None:
            files[path] = change
        else:
            prev.added += change.added
            prev.removed += change.removed
            prev.opaque = prev.opaque or change.opaque
    return files


def _mr_diff_entries(gl: ReadOnlyGitLab, mr_path: str, max_pages: int) -> list[dict]:
    try:
        return list(gl.paged(mr_path + "/diffs", {}, max_pages=max_pages))
    except GitLabError as exc:
        if exc.status != 404:
            raise
    body = gl.get(mr_path + "/changes")
    return list((body or {}).get("changes") or [])


def _job_entries(
    gl: ReadOnlyGitLab,
    project_id: int,
    mr_path: str,
    action: str,
    since: datetime | None,
    until: datetime | None,
    max_pages: int,
) -> tuple[list[dict], str]:
    """The diff this job pushed, from the MR's diff versions.

    ``to`` is the newest version at or before the reply, so a later push by a
    follow-up job is left out. ``from`` is that version's base for a ``created``
    MR, or the newest version before the trigger for an ``updated`` one.
    Without versions the whole MR diff is used.
    """
    versions = list(gl.paged(mr_path + "/versions", {}, max_pages=max_pages))
    dated = sorted(
        ((_ts(v.get("created_at")), v) for v in versions if _ts(v.get("created_at"))),
        key=lambda x: (x[0], int(x[1].get("id") or 0)),
    )
    after = [v for t, v in dated if until is None or t <= until]
    if not after:
        return _mr_diff_entries(gl, mr_path, max_pages), "mr-diffs"
    new = str(after[-1].get("head_commit_sha") or "")
    old = str(after[-1].get("base_commit_sha") or "")
    source = "versions"
    if action == "updated":
        before = [v for t, v in dated if since is not None and t < since]
        if before:
            old = str(before[-1].get("head_commit_sha") or "")
            source = "versions:push"
    if not old or not new:
        return _mr_diff_entries(gl, mr_path, max_pages), "mr-diffs"
    if old == new:
        return [], source
    body = gl.get(
        f"/api/v4/projects/{project_id}/repository/compare",
        {"from": old, "to": new, "straight": "false"},
    )
    return list((body or {}).get("diffs") or []), source


def fetch_mr_changes(
    gl: ReadOnlyGitLab,
    side: dict[str, Any],
    trigger_at: str | None,
    max_pages: int,
    max_diff_bytes: int,
) -> None:
    """Fill ``side['repos']`` with each linked MR's change for this job (GET only)."""
    since = (
        _ts(side.get("ackAt") or trigger_at)
        if (side.get("ackAt") or trigger_at)
        else None
    )
    until = _ts(side.get("replyAt")) if side.get("replyAt") else None
    for mr in side["mrs"]:
        if mr["action"] == "unchanged":
            continue
        enc = urllib.parse.quote(mr["projectPath"], safe="")
        info = gl.get(f"/api/v4/projects/{enc}/merge_requests/{int(mr['iid'])}")
        project_id = int(info["project_id"])
        mr_path = f"/api/v4/projects/{project_id}/merge_requests/{int(mr['iid'])}"
        mr["headSha"] = str(
            (info.get("diff_refs") or {}).get("head_sha") or info.get("sha") or ""
        )
        mr["state"] = str(info.get("state") or "")
        commits = list(gl.paged(mr_path + "/commits", {}, max_pages=max_pages))
        mr["commits"] = len(commits)
        entries, source = _job_entries(
            gl, project_id, mr_path, mr["action"], since, until, max_pages
        )
        key = mr["projectPath"].lower()
        files = _files_from_entries(entries, max_diff_bytes)
        merged = side["repos"].setdefault(key, {})
        for path, change in sorted(files.items()):
            merged[path] = change.to_json()
        side["diffSource"][key] = source


def discover_threads(
    gl: ReadOnlyGitLab,
    source_user_id: int,
    after: str,
    projects: set[int],
    max_pages: int,
) -> set[tuple[int, str, int]]:
    """Threads where the source bot commented since ``after`` (its user events, GET)."""
    threads: set[tuple[int, str, int]] = set()
    params = {"action": "commented", "after": after, "sort": "asc"}
    for event in gl.paged(
        f"/api/v4/users/{source_user_id}/events", params, max_pages=max_pages
    ):
        note = event.get("note") or {}
        pid = event.get("project_id")
        ntype, iid = note.get("noteable_type"), note.get("noteable_iid")
        if pid not in projects or iid is None or ntype not in ("Issue", "MergeRequest"):
            continue
        if not parse_markers(str(note.get("body") or "")):
            continue
        threads.add((int(pid), "issue" if ntype == "Issue" else "mr", int(iid)))
    return threads
