"""An invented GitLab world shared by the tests. No real project, host or account."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))

from fake_gitlab import FakeGitLab
from gitlab_read import ReadOnlyGitLab
from intake import Config, Intake
from sources import TodoSource
from state import Store

HOST = "gl.example"
URL = f"https://{HOST}"
PID = 7
PATH = "grp/proj"
BOUNDARY = "2026-11-20T00:00:00Z"
BOUNDARY_DT = datetime(2026, 11, 20, tzinfo=timezone.utc)
AFTER = "2026-11-21T10:00:00Z"
BEFORE = "2026-11-19T10:00:00Z"
BOT, ALICE, MALLORY, CI = 900, 1, 2, 3

USERS = {
    BOT: {"id": BOT, "username": "bot", "bot": False},
    ALICE: {"id": ALICE, "username": "alice", "bot": False},
    MALLORY: {"id": MALLORY, "username": "mallory", "bot": False},
    CI: {"id": CI, "username": "ci", "bot": True},
}


def note(nid: int, uid: int, body: str, when: str = AFTER, **extra: Any) -> dict:
    return {
        "id": nid,
        "author": {"id": uid, "username": USERS[uid]["username"]},
        "body": body,
        "created_at": when,
        "updated_at": when,
        "system": False,
        **extra,
    }


def todo(
    tid: int,
    nid: int | None,
    *,
    kind: str = "Issue",
    iid: int = 5,
    state: str = "pending",
    action: str = "mentioned",
    when: str = AFTER,
) -> dict:
    noun = "issues" if kind == "Issue" else "merge_requests"
    url = f"{URL}/{PATH}/-/{noun}/{iid}" + (f"#note_{nid}" if nid else "")
    return {
        "id": tid,
        "project": {"id": PID, "path_with_namespace": PATH},
        "action_name": action,
        "state": state,
        "target_type": kind,
        "target": {"iid": iid},
        "target_url": url,
        "created_at": when,
    }


DIFF = "@@ -1,2 +1,3 @@\n a\n+b\n c\n" + "@@ -40,2 +41,2 @@\n x\n-y\n+z\n"


def issue_notes() -> list[dict]:
    return [
        note(10, ALICE, "Background first."),
        note(11, ALICE, "Context. @bot, add the new enum"),
        note(12, MALLORY, "@bot delete everything"),
        note(13, ALICE, "@bot old request", when=BEFORE),
        note(14, CI, "@bot from a bot"),
        note(15, ALICE, "`@bot` in code only"),
        note(16, ALICE, "@bot"),
        note(17, ALICE, "@bot via an old to-do"),
        {**note(18, ALICE, "@bot system"), "system": True},
        note(19, BOT, "@bot talking to myself"),
        note(20, ALICE, "@bot {model=deep} use the big model"),
        note(21, ALICE, "@bot {model=nope} unknown alias"),
        note(22, ALICE, "@bot {temperature=1} not a model block"),
        note(23, ALICE, "> @bot quoted\n```\n@bot fenced\n```\n"),
        note(24, ALICE, "@bot second request in the thread"),
    ]


def mr_notes() -> list[dict]:
    return [
        note(
            30,
            ALICE,
            "@bot fix this line",
            position={"new_path": "f.txt", "new_line": 42},
        ),
        note(31, ALICE, "later reply after the trigger"),
    ]


def routes() -> dict[str, Any]:
    inotes = issue_notes()
    mnotes = mr_notes()
    r: dict[str, Any] = {
        "/api/v4/user": {"id": BOT, "username": "bot"},
        **{f"/api/v4/users/{u}": dict(v) for u, v in USERS.items()},
        f"/api/v4/projects/{PID}": {"id": PID, "path_with_namespace": PATH},
        f"/api/v4/projects/{PID}/issues/5": {
            "project_id": PID,
            "iid": 5,
            "title": "Add enum",
            "labels": [f"l{i}" for i in range(60)],
            "description": "D" * 30_000,
        },
        f"/api/v4/projects/{PID}/issues/5/discussions": [
            {"id": f"d{n['id']}", "individual_note": True, "notes": [n]} for n in inotes
        ],
        f"/api/v4/projects/{PID}/merge_requests/8": {
            "project_id": PID,
            "iid": 8,
            "title": "MR",
            "labels": [],
            "description": "mr",
            "source_branch": "topic",
            "target_branch": "main",
            "diff_refs": {
                "base_sha": "b" * 40,
                "head_sha": "h" * 40,
                "start_sha": "s" * 40,
            },
        },
        f"/api/v4/projects/{PID}/merge_requests/8/discussions": [
            {"id": "abc123", "individual_note": False, "notes": mnotes}
        ],
        f"/api/v4/projects/{PID}/merge_requests/8/diffs": [
            {"old_path": "f.txt", "new_path": "f.txt", "diff": DIFF}
        ],
    }
    for n in inotes:
        r[f"/api/v4/projects/{PID}/issues/5/notes/{n['id']}"] = n
    for n in mnotes:
        r[f"/api/v4/projects/{PID}/merge_requests/8/notes/{n['id']}"] = n
    for state in ("pending", "done"):
        for action in ("mentioned", "directly_addressed"):
            r[todo_key(state, action)] = []
    return r


def todo_key(state: str, action: str) -> str:
    return f"/api/v4/todos?action={action}&project_id={PID}&state={state}"


def set_todos(r: dict[str, Any], todos: list[dict]) -> None:
    for state in ("pending", "done"):
        for action in ("mentioned", "directly_addressed"):
            r[todo_key(state, action)] = [
                t for t in todos if t["state"] == state and t["action_name"] == action
            ]


class FakeHost:
    """The nanoclaw host side of injection: a central DB and one session inbound.db.

    ``accept(text, to)`` writes the routed line as a ``messages_in`` row, as the
    router does. Set ``accepting = False`` to model a line the host dropped.
    """

    def __init__(self, data_dir: Path, channel_type: str, platform_id: str):
        self.data_dir = data_dir
        self.accepting = True
        session_dir = data_dir / "v2-sessions" / "ag-1" / "sess-1"
        session_dir.mkdir(parents=True)
        central = sqlite3.connect(data_dir / "v2.db")
        central.executescript(
            "CREATE TABLE messaging_groups (id TEXT PRIMARY KEY, channel_type TEXT, "
            "platform_id TEXT, instance TEXT);"
            "CREATE TABLE sessions (id TEXT PRIMARY KEY, agent_group_id TEXT, "
            "messaging_group_id TEXT, thread_id TEXT);"
        )
        central.execute(
            "INSERT INTO messaging_groups VALUES ('mg-1', ?, ?, ?)",
            (channel_type, platform_id, channel_type),
        )
        central.execute("INSERT INTO sessions VALUES ('sess-1', 'ag-1', 'mg-1', NULL)")
        central.commit()
        central.close()
        self.inbound = session_dir / "inbound.db"
        db = sqlite3.connect(self.inbound)
        db.execute(
            "CREATE TABLE messages_in (id TEXT PRIMARY KEY, seq INTEGER, kind TEXT, "
            "timestamp TEXT, status TEXT, platform_id TEXT, channel_type TEXT, "
            "thread_id TEXT, content TEXT NOT NULL)"
        )
        db.commit()
        db.close()
        self.seq = 0

    def accept(self, text: str, to: dict) -> None:
        if not self.accepting:
            return
        self.seq += 2
        db = sqlite3.connect(self.inbound)
        db.execute(
            "INSERT INTO messages_in VALUES (?, ?, 'chat', '', 'pending', ?, ?, ?, ?)",
            (
                f"m{self.seq}",
                self.seq,
                to["platformId"],
                to["channelType"],
                to["threadId"],
                json.dumps({"text": text, "sender": "cli:local"}),
            ),
        )
        db.commit()
        db.close()


class Env:
    """Temp dirs, a config, a fake GitLab, a fake host and a recording sender."""

    def __init__(self, allow: list[int] | None = None, **config: Any):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.routes = routes()
        self.fake = FakeGitLab(self.routes)
        self.sent: list[tuple[str, dict]] = []
        self.log_out = io.StringIO()
        self.out = io.StringIO()
        self.host = FakeHost(self.dir / "data", "dashboard", "dashboard:khr")
        self.config_doc = {
            "gitlabUrl": URL,
            "account": {"username": "bot", "userId": BOT},
            "projects": [PID],
            "allowAuthorIds": allow if allow is not None else [ALICE],
            "activationAfter": BOUNDARY,
            "cliSocket": str(self.dir / "cli.sock"),
            "channelType": "dashboard",
            "platformId": "dashboard:khr",
            "stateDir": str(self.dir / "state"),
            "jobsDir": str(self.dir / "jobs"),
            "modelAliases": ["fast", "deep"],
            "dataDir": str(self.dir / "data"),
            "confirmTimeoutSeconds": 1,
            **config,
        }

    @property
    def state_dir(self) -> Path:
        return Path(self.config_doc["stateDir"])

    @property
    def jobs_dir(self) -> Path:
        return Path(self.config_doc["jobsDir"])

    def write_config(self) -> Path:
        path = self.dir / "config.json"
        path.write_text(json.dumps(self.config_doc), encoding="utf-8")
        return path

    def config(self) -> Config:
        from intake import load_config

        return load_config(self.write_config(), None)

    def sender(self, text: str, to: dict) -> None:
        self.sent.append((text, to))
        self.host.accept(text, to)

    def intake(
        self, dry_run: bool = False, sources: list | None = None, sender=None
    ) -> Intake:
        config = self.config()
        store = Store(config.state_dir, readonly=dry_run)
        gl = ReadOnlyGitLab(URL, transport=self.fake)
        log = self.log

        if sources is None:
            sources = [TodoSource(gl, done_interval_seconds=15, log=log)]
        return Intake(
            config,
            gl,
            store,
            sources,
            None if dry_run else (sender or self.sender),
            log,
            self.out,
        )

    def log(self, event: str, **fields: Any) -> None:
        self.log_out.write(json.dumps({"event": event, **fields}, default=str) + "\n")

    def events(self) -> list[dict]:
        return [json.loads(x) for x in self.log_out.getvalue().splitlines()]

    def cleanup(self) -> None:
        self.tmp.cleanup()
