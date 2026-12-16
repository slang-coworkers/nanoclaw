from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE.parents[1] / "khr-job-prep" / "scripts"))

import reply_gate
import status_note

NOTE = {
    "kind": "status-note",
    "projectId": 7,
    "noteId": 40,
    "target": {"projectId": 7, "kind": "issue", "iid": 5, "noteId": 40},
    "statusNoteId": 41,
    "sourceKey": "khrbot-production:p7:issue-note:40",
}


class GateTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.root = self.dir / "publish"
        self.root.mkdir()
        self.queue = self.dir / "replies"
        self.queue.mkdir()
        self.state = self.dir / "reply-gate.json"
        self.manifest = self.dir / "khr-manifest.json"
        self.set_manifest(publish=True)

    def set_manifest(self, publish: bool) -> None:
        self.manifest.write_text(
            json.dumps(
                {"schema": 1, "publishEnabled": publish, "publishRoot": str(self.root)}
            )
        )

    def log(self, *entries: dict, torn: str = "") -> None:
        with (self.root / "publish-log.jsonl").open("a") as fh:
            for e in entries:
                fh.write(json.dumps(e) + "\n")
            fh.write(torn)

    def queue_file(self, name: str) -> None:
        (self.queue / name).write_text('{"schema": "khr-reply-request/1"}')

    def decide(self, now: float = 1000.0, repeat_after: int = 600) -> bool:
        wake, why = reply_gate.decide(
            self.manifest, self.queue, self.state, repeat_after, now
        )
        self.assertTrue(why.startswith("reply gate: "), why)
        return wake

    def test_nothing_to_send_does_not_wake(self) -> None:
        self.assertFalse(self.decide())
        self.assertFalse(self.state.exists())

    def test_missing_queue_dir_and_log_do_not_wake(self) -> None:
        self.queue.rmdir()
        self.assertFalse(self.decide())

    def test_queued_request_wakes(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide())
        self.assertTrue(self.state.exists())

    def test_settled_requests_do_not_wake(self) -> None:
        for sub in ("done", "refused"):
            (self.queue / sub).mkdir()
            (self.queue / sub / "old.json").write_text("{}")
        self.assertFalse(self.decide())

    def test_publishing_off_never_wakes(self) -> None:
        self.set_manifest(publish=False)
        self.queue_file("ack-1.json")
        self.log(
            NOTE,
            {"kind": "status-want", "projectId": 7, "noteId": 40, "state": "running"},
        )
        self.assertFalse(self.decide())
        self.assertFalse(self.state.exists())

    def test_same_work_waits_for_repeat_after(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1000))
        self.assertFalse(self.decide(now=1060))
        self.assertFalse(self.decide(now=1599))
        self.assertTrue(self.decide(now=1600))

    def test_new_work_wakes_at_once(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1000))
        self.queue_file("ack-2.json")
        self.assertTrue(self.decide(now=1060))

    def test_cleared_queue_resets_state(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1000))
        (self.queue / "ack-1.json").unlink()
        self.assertFalse(self.decide(now=1060))
        self.assertFalse(self.state.exists())
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1120))

    def test_clock_going_back_wakes(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1000))
        self.assertTrue(self.decide(now=900))

    def test_unreadable_state_is_ignored(self) -> None:
        self.queue_file("ack-1.json")
        self.state.write_text("{not json")
        self.assertTrue(self.decide())

    def test_status_note_behind_wakes(self) -> None:
        self.log(
            NOTE,
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "running"},
            {"kind": "final", "projectId": 7, "noteId": 40, "state": "complete"},
        )
        self.assertTrue(self.decide())

    def test_status_note_up_to_date_does_not_wake(self) -> None:
        self.log(
            NOTE,
            {"kind": "final", "projectId": 7, "noteId": 40, "state": "complete"},
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "complete"},
        )
        self.assertFalse(self.decide())

    def test_refused_edit_does_not_wake(self) -> None:
        self.log(
            NOTE,
            {"kind": "status-want", "projectId": 7, "noteId": 40, "state": "running"},
            {
                "kind": "status-sent",
                "projectId": 7,
                "noteId": 40,
                "state": "running",
                "refused": "status note 41 is not by this account",
            },
        )
        self.assertFalse(self.decide())

    def test_want_without_status_note_does_not_wake(self) -> None:
        self.log(
            {"kind": "status-want", "projectId": 7, "noteId": 40, "state": "queued"}
        )
        self.assertFalse(self.decide())

    def test_torn_last_log_line_is_skipped(self) -> None:
        self.log(
            NOTE,
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "running"},
            torn='{"kind": "final", "projectId": 7, "noteI',
        )
        self.assertFalse(self.decide())

    def test_due_is_what_sync_would_edit(self) -> None:
        self.log(
            NOTE,
            {**NOTE, "noteId": 50, "target": {**NOTE["target"], "noteId": 50}},
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "queued"},
            {"kind": "status-want", "projectId": 7, "noteId": 40, "state": "running"},
            {"kind": "status-sent", "projectId": 7, "noteId": 50, "state": "complete"},
            {"kind": "status-want", "projectId": 7, "noteId": 50, "state": "running"},
        )
        planned = status_note.sync(self.root, api=None, execute=False)
        self.assertEqual(
            [(p["projectId"], p["noteId"], p["state"]) for p in planned],
            [(7, 40, "running")],
        )
        self.assertEqual(
            reply_gate.work(json.loads(self.manifest.read_text()), self.queue)["due"],
            [[7, 40, "running"]],
        )

    def run_cli(self, *extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                "-I",
                str(SCRIPTS / "reply_gate.py"),
                "--manifest",
                str(self.manifest),
                "--queue",
                str(self.queue),
                "--state",
                str(self.state),
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_last_line_is_the_decision(self) -> None:
        out = self.run_cli()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout.splitlines()[-1]), {"wakeAgent": False})
        self.queue_file("ack-1.json")
        out = self.run_cli()
        self.assertEqual(json.loads(out.stdout.splitlines()[-1]), {"wakeAgent": True})
        self.assertNotIn("data", out.stdout.splitlines()[-1])

    def test_cli_unreadable_manifest_fails(self) -> None:
        self.manifest.write_text("{broken")
        out = self.run_cli()
        self.assertNotEqual(out.returncode, 0)
        self.assertNotIn("wakeAgent", out.stdout)


if __name__ == "__main__":
    unittest.main()
