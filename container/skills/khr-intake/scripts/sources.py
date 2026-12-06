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
budget, whether or not the source finished.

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

    def poll_row(self, project_id: int, scan: str) -> Any: ...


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
        self._paths: dict[int, str] = {}
        self._ignored: set[int] = set()

    def _project_path(self, project_id: int) -> str:
        if project_id not in self._paths:
            meta = self.gl.get(f"/api/v4/projects/{project_id}")
            if not isinstance(meta, dict) or meta.get("id") != project_id:
                raise GitLabError("project identity mismatch")
            self._paths[project_id] = str(meta["path_with_namespace"])
        return self._paths[project_id]

    def poll(self, project_id: int, sink: Sink) -> None:
        path = self._project_path(project_id)
        for state in TODO_STATES:
            for action in TODO_ACTIONS:
                self._scan(project_id, path, state, action, sink)

    def _scan(
        self, project_id: int, path: str, state: str, action: str, sink: Sink
    ) -> None:
        """Read up to ``max_pages`` pages, resuming where the last scan stopped.

        Each page's candidates and the cursor after it go to the sink together.
        A dry run (read-only sink) starts at page 1 and saves no cursor.
        """
        scan = f"todo:{state}:{action}"
        cursor: dict[str, Any] = {}
        if not sink.readonly:
            row = sink.poll_row(project_id, scan)
            cursor = json.loads(row["cursor"]) if row and row["cursor"] else {}
        page = int(cursor.get("page", 1))
        completed = cursor.get("completedAt")
        now = self.now()
        if (
            state == "done"
            and page == 1
            and completed
            and now - parse_ts(completed) < self.done_interval
        ):
            return
        params = {"project_id": project_id, "state": state, "action": action}
        for _ in range(self.max_pages):
            batch, next_page = self.gl.page("/api/v4/todos", params, page)
            # Validate the whole page before any of it is stored.
            cands = [
                c
                for c in (
                    self._candidate(project_id, path, state, action, t) for t in batch
                )
                if c is not None
            ]
            page = next_page or 1
            if not next_page:
                completed = now.isoformat()
            sink.enqueue(
                cands,
                (
                    project_id,
                    scan,
                    json.dumps({"page": page, "completedAt": completed}),
                ),
            )
            if not next_page:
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
