"""Event sources: where intake finds candidate requests.

A source only says "this note may be a request". It never decides. The
pipeline in ``intake.py`` re-reads every candidate from GitLab and applies all
the rules, so a source can be swapped (for example, for a webhook source)
without any change to gating, staging, state or injection.

A source implements ``EventSource``:

- ``name``: a short label used in logs;
- ``poll(project_id, sink)``: hand the candidates it sees for one project to
  ``sink.enqueue(candidates, scan)``. The sink is the durable discovery queue:
  one call stores the candidates and the optional scan cursor in one
  transaction, so a candidate is never lost to a later failure. Handing a
  candidate in again is harmless; the queue dedupes on ``(project_id, note_id)``.

The pipeline drains the queue separately, with its own share of the request
budget. A source may also have ``covered_until(project_id, sink)``: then a
queued candidate is released only after a complete sweep covers it.

``TodoSource`` reads the bot account's GitLab to-do list. It reads ``pending``
and ``done`` to-dos, because the source bot may mark a to-do done within
seconds of its creation. Both actions (``mentioned`` and
``directly_addressed``) are read. It never marks a to-do done.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Protocol

from gitlab_read import GitLabError, ReadOnlyGitLab

TODO_STATES = ("pending", "done")
TODO_ACTIONS = ("mentioned", "directly_addressed")
# One sweep reads these lists in this order. Pending comes before done.
SCANS = tuple((state, action) for state in TODO_STATES for action in TODO_ACTIONS)
SWEEP = "todo-sweep"
NOTEABLE_TYPES = ("Issue", "MergeRequest")
_NOTE_ANCHOR = re.compile(r"note_(\d+)")


@dataclass(frozen=True)
class Candidate:
    """A note that may hold a request. The pipeline re-reads it before any use."""

    project_id: int
    noteable_type: str  # "Issue" or "MergeRequest"
    noteable_iid: int
    note_id: int
    event_created_at: datetime
    origin: str  # for logs, for example "todo:pending:123"


class Sink(Protocol):
    readonly: bool

    def enqueue(
        self, cands: list[Candidate], scan: tuple[int, str, str] | None = None
    ) -> int: ...

    def cursor(self, project_id: int, scan: str) -> str | None: ...


class EventSource(Protocol):
    name: str

    def poll(self, project_id: int, sink: Sink) -> None: ...


def parse_ts(value: Any) -> datetime:
    """Parse an ISO-8601 time that carries a timezone."""
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp lacks a timezone")
    return parsed


class TodoSource:
    """Poll the account's to-do list for one project at a time (GET only)."""

    name = "todos"

    def __init__(
        self,
        gl: ReadOnlyGitLab,
        max_pages: int = 5,
        done_interval_seconds: int = 15,
        log: Callable[..., None] = lambda *a, **k: None,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self.gl = gl
        self.max_pages = max_pages
        self.done_interval = timedelta(seconds=done_interval_seconds)
        self.log = log
        self.now = now
        self._ignored: set[int] = set()

    def _project_path(self, project_id: int) -> str:
        meta = self.gl.get(f"/api/v4/projects/{project_id}")
        if not isinstance(meta, dict) or meta.get("id") != project_id:
            raise GitLabError("project identity mismatch")
        path = meta.get("path_with_namespace")
        if not isinstance(path, str) or not path:
            raise GitLabError("project has no path")
        return path

    def _load(self, project_id: int, sink: Sink) -> dict[str, Any]:
        raw = sink.cursor(project_id, SWEEP)
        cur = json.loads(raw) if raw else {}
        cur.setdefault("step", 0)
        cur.setdefault("page", 1)
        cur.setdefault("startedAt", None)
        cur.setdefault("coveredUntil", None)
        cur.setdefault("path", None)
        return cur

    def covered_until(self, project_id: int, sink: Sink) -> datetime | None:
        """The start time of the last complete sweep, or None before the first."""
        value = self._load(project_id, sink)["coveredUntil"]
        return parse_ts(value) if value else None

    def poll(self, project_id: int, sink: Sink) -> None:
        """Advance the sweep by up to ``max_pages`` pages.

        A sweep reads the four lists in a fixed order, each from page 1 to its
        end: pending before done, so a to-do that moves from pending to done
        while the sweep runs is still seen in the done list. The position (list
        and page) is saved with each page, so every list makes progress across
        polls, however small the budget. When the last list ends, the sweep is
        complete: ``coveredUntil`` becomes its start time. A new sweep starts no
        sooner than ``done_interval`` after the previous one started.
        """
        cur = self._load(project_id, sink)
        for _ in range(self.max_pages):
            now = self.now()
            if cur["startedAt"] is None:
                last = cur["coveredUntil"]
                if last and now - parse_ts(last) < self.done_interval:
                    return
                # A new sweep reads the project path again (it can be renamed).
                cur.update(step=0, page=1, startedAt=now.isoformat(), path=None)
            if cur["path"] is None:
                # Saved at once, so a later poll or a fresh process spends its
                # budget on the lists, not on this lookup again.
                cur["path"] = self._project_path(project_id)
                sink.enqueue([], (project_id, SWEEP, json.dumps(cur)))
            path = cur["path"]
            state, action = SCANS[cur["step"]]
            params = {"project_id": project_id, "state": state, "action": action}
            batch, next_page = self.gl.page("/api/v4/todos", params, cur["page"])
            # Validate the whole page before any of it is stored.
            cands = [
                c
                for c in (
                    self._candidate(project_id, path, state, action, t) for t in batch
                )
                if c is not None
            ]
            finished = False
            if next_page:
                cur["page"] = next_page
            elif cur["step"] + 1 < len(SCANS):
                cur.update(step=cur["step"] + 1, page=1)
            else:
                cur.update(
                    step=0, page=1, coveredUntil=cur["startedAt"], startedAt=None
                )
                finished = True
            sink.enqueue(cands, (project_id, SWEEP, json.dumps(cur)))
            if finished:
                return

    def _ignore(self, todo_id: Any, project_id: int, reason: str) -> None:
        key = todo_id if isinstance(todo_id, int) else -1
        if key not in self._ignored:
            self._ignored.add(key)
            self.log("todo-ignored", project=project_id, todo=key, reason=reason)

    def _candidate(
        self, project_id: int, path: str, state: str, action: str, todo: Any
    ) -> Candidate | None:
        if not isinstance(todo, dict):
            raise GitLabError("to-do response is not an object")
        todo_id = todo.get("id")
        project = todo.get("project") or {}
        if (
            type(todo_id) is not int
            or todo_id <= 0
            or project.get("id") != project_id
            or todo.get("action_name") != action
            or todo.get("state") != state
        ):
            raise GitLabError(
                "to-do response does not match the project, action or state"
            )
        target_type = todo.get("target_type")
        if target_type not in NOTEABLE_TYPES:
            self._ignore(todo_id, project_id, "unsupported-target")
            return None
        iid = (todo.get("target") or {}).get("iid")
        url = urllib.parse.urlsplit(str(todo.get("target_url") or ""))
        if type(iid) is not int or iid <= 0:
            self._ignore(todo_id, project_id, "no-target-iid")
            return None
        kind = "issues" if target_type == "Issue" else "merge_requests"
        paths = {f"/{path}/-/{kind}/{iid}", f"/{path}/{kind}/{iid}"}
        if target_type == "Issue":
            paths.add(f"/{path}/-/work_items/{iid}")
        if (
            url.scheme != "https"
            or url.netloc != self.gl.host
            or url.query
            or url.path not in paths
        ):
            self._ignore(todo_id, project_id, "untrusted-target-url")
            return None
        anchor = _NOTE_ANCHOR.fullmatch(url.fragment)
        if not anchor:
            # A mention in a description, or a link without a note anchor.
            self._ignore(todo_id, project_id, "not-a-note")
            return None
        try:
            created = parse_ts(todo.get("created_at"))
        except (TypeError, ValueError):
            self._ignore(todo_id, project_id, "bad-created-at")
            return None
        return Candidate(
            project_id=project_id,
            noteable_type=target_type,
            noteable_iid=iid,
            note_id=int(anchor.group(1)),
            event_created_at=created,
            origin=f"todo:{state}:{todo_id}",
        )
