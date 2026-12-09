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
        note(17, ALICE, "@bot via an old to-do", when=BEFORE),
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
    """The nanoclaw host side of injection: a central DB and session inbound.dbs.

    ``accept(text, to)`` writes the routed line as ``src/router.ts`` does for
    a routed CLI event: thread policy (``resolveThreadPolicy``), session-mode
    promotion in a group chat, ``resolveSession``, then a waking ``chat`` row
    from the CLI sender. The router's rules are written out here on their own,
    from the TypeScript, not shared with ``confirm.py``.
    Set ``accepting = False`` to model a line the host dropped.
    """

    def __init__(
        self,
        data_dir: Path,
        channel_type: str,
        platform_id: str,
        agent_group: str = "ag-1",
        session_mode: str = "shared",
        threads: int | None = None,
        is_group: int = 1,
        supports_threads: bool = True,
        declared_threads: bool = True,
        privilege: str = "open",
    ):
        self.data_dir = data_dir
        self.agent_group = agent_group
        self.accepting = True
        self.seq = 0
        self.mode = session_mode
        self.threads = threads
        self.is_group = is_group
        self.supports_threads = supports_threads
        self.declared_threads = declared_threads
        self.privilege = privilege
        data_dir.mkdir(parents=True)
        self.central = data_dir / "v2.db"
        db = sqlite3.connect(self.central)
        db.executescript(
            "CREATE TABLE messaging_groups (id TEXT PRIMARY KEY, channel_type TEXT, "
            "platform_id TEXT, instance TEXT, is_group INTEGER DEFAULT 0);"
            "CREATE TABLE messaging_group_agents (id TEXT PRIMARY KEY, "
            "messaging_group_id TEXT, agent_group_id TEXT, session_mode TEXT, "
            "threads INTEGER);"
            "CREATE TABLE sessions (id TEXT PRIMARY KEY, agent_group_id TEXT, "
            "messaging_group_id TEXT, thread_id TEXT, status TEXT DEFAULT 'active', "
            "privilege TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL);"
        )
        db.execute(
            "INSERT INTO messaging_groups VALUES ('mg-1', ?, ?, ?, ?)",
            (channel_type, platform_id, channel_type, is_group),
        )
        db.execute(
            "INSERT INTO messaging_group_agents VALUES ('w-1', 'mg-1', ?, ?, ?)",
            (agent_group, session_mode, threads),
        )
        db.commit()
        db.close()

    def effective(self, thread: str | None) -> tuple[str, str | None]:
        """(session mode, thread id) after the router's thread policy."""
        wanted = self.declared_threads if self.threads is None else self.threads != 0
        on = wanted and self.supports_threads
        mode = self.mode
        if on and mode != "agent-shared" and self.is_group != 0:
            mode = "per-thread"
        return mode, (thread if on else None)

    def add_session(
        self,
        sid: str,
        thread: str | None,
        mg: str = "mg-1",
        status: str = "active",
        privilege: str = "open",
        created_at: str = "2026-12-01T00:00:00Z",
    ) -> Path:
        """Plant a session row and its inbound.db (tests use it for old sessions)."""
        db = sqlite3.connect(self.central)
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sid, self.agent_group, mg, thread, status, privilege, created_at),
        )
        db.commit()
        db.close()
        return self._session_dir(sid)

    def session(self, thread: str | None, mode: str | None = None) -> Path:
        """resolveSession (src/session-manager.ts) for the host's privilege."""
        mode = mode or self.effective(thread)[0]
        db = sqlite3.connect(self.central)
        priv = self.privilege
        if mode == "agent-shared":
            row = db.execute(
                "SELECT id FROM sessions WHERE agent_group_id = ? AND status = 'active' "
                "AND privilege = ? ORDER BY created_at DESC LIMIT 1",
                (self.agent_group, priv),
            ).fetchone()
        else:
            key = None if mode == "shared" else thread
            row = db.execute(
                "SELECT id FROM sessions WHERE agent_group_id = ? "
                "AND messaging_group_id = 'mg-1' AND thread_id IS ? "
                "AND status = 'active' AND privilege = ?",
                (self.agent_group, key, priv),
            ).fetchone()
            if row is None and key is not None:
                # dashboard cross-channel fallback: findSessionByAgentThread
                row = db.execute(
                    "SELECT id FROM sessions WHERE agent_group_id = ? AND thread_id = ? "
                    "AND status = 'active' AND privilege = ? "
                    "ORDER BY created_at ASC, id ASC LIMIT 1",
                    (self.agent_group, key, priv),
                ).fetchone()
        if row is None:
            sid = f"sess-{len(db.execute('SELECT id FROM sessions').fetchall()) + 1}"
            create_key = thread if mode == "per-thread" else None
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, 'mg-1', ?, 'active', ?, ?)",
                (
                    sid,
                    self.agent_group,
                    create_key,
                    priv,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            db.commit()
        else:
            sid = row[0]
        db.close()
        return self._session_dir(sid)

    def _session_dir(self, sid: str) -> Path:
        path = self.data_dir / "v2-sessions" / self.agent_group / sid
        if not path.exists():
            path.mkdir(parents=True)
            idb = sqlite3.connect(path / "inbound.db")
            idb.execute(
                "CREATE TABLE messages_in (id TEXT PRIMARY KEY, seq INTEGER, "
                "kind TEXT NOT NULL, timestamp TEXT NOT NULL, status TEXT, "
                "trigger INTEGER NOT NULL DEFAULT 1, platform_id TEXT, "
                "channel_type TEXT, thread_id TEXT, content TEXT NOT NULL)"
            )
            idb.commit()
            idb.close()
        return path

    def write(
        self,
        to: dict,
        content: dict,
        trigger: int = 1,
        kind: str = "chat",
        when: str | None = None,
        session_thread: str | None = "same",
        row_thread: str | None = "same",
    ) -> None:
        """Write one messages_in row as the router would.

        Tests override ``session_thread`` (which per-thread session) or
        ``row_thread`` (the row's thread_id) to plant look-alike rows.
        """
        mode, thread = self.effective(to["threadId"])
        if session_thread != "same":
            path = self.session(session_thread, "per-thread") / "inbound.db"
        else:
            path = self.session(thread, mode) / "inbound.db"
        self.seq += 2
        db = sqlite3.connect(path)
        db.execute(
            "INSERT INTO messages_in VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)",
            (
                f"m{self.seq}",
                self.seq,
                kind,
                when or datetime.now(timezone.utc).isoformat(),
                trigger,
                to["platformId"],
                to["channelType"],
                thread if row_thread == "same" else row_thread,
                json.dumps(content),
            ),
        )
        db.commit()
        db.close()

    def accept(self, text: str, to: dict) -> None:
        if self.accepting:
            self.write(to, {"text": text, "sender": "cli", "senderId": "cli:local"})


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
        (self.dir / "group").mkdir()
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
            "groupDir": str(self.dir / "group"),
            "jobsDir": str(self.dir / "group" / "jobs"),
            "agentGroupId": "ag-1",
            "doneIntervalSeconds": 0,
            "modelAliases": ["fast", "deep"],
            "dataDir": str(self.dir / "data"),
            "confirmTimeoutSeconds": 1,
            "snapshotPagesPerPoll": 40,
            # The tests read through a fake transport, never the network.
            "directGitLab": True,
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
            sources = [
                TodoSource(
                    gl,
                    max_pages=config.max_pages,
                    done_interval_seconds=config.done_interval,
                    log=log,
                )
            ]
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
