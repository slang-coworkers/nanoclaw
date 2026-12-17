from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_nothing_to_send_does_not_run(self) -> None:
        self.assertFalse(self.decide())
        self.assertFalse(self.state.exists())

    def test_missing_queue_dir_and_log_do_not_run(self) -> None:
        self.queue.rmdir()
        self.assertFalse(self.decide())

    def test_queued_request_runs(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide())
        self.assertTrue(self.state.exists())

    def test_settled_requests_do_not_run(self) -> None:
        for sub in ("done", "refused"):
            (self.queue / sub).mkdir()
            (self.queue / sub / "old.json").write_text("{}")
        self.assertFalse(self.decide())

    def test_publishing_off_never_runs(self) -> None:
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

    def test_new_work_runs_at_once(self) -> None:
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

    def test_clock_going_back_runs(self) -> None:
        self.queue_file("ack-1.json")
        self.assertTrue(self.decide(now=1000))
        self.assertTrue(self.decide(now=900))

    def test_unreadable_state_is_ignored(self) -> None:
        self.queue_file("ack-1.json")
        self.state.write_text("{not json")
        self.assertTrue(self.decide())

    def test_status_note_behind_runs(self) -> None:
        self.log(
            NOTE,
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "running"},
            {"kind": "final", "projectId": 7, "noteId": 40, "state": "complete"},
        )
        self.assertTrue(self.decide())

    def test_status_note_up_to_date_does_not_run(self) -> None:
        self.log(
            NOTE,
            {"kind": "final", "projectId": 7, "noteId": 40, "state": "complete"},
            {"kind": "status-sent", "projectId": 7, "noteId": 40, "state": "complete"},
        )
        self.assertFalse(self.decide())

    def test_refused_edit_does_not_run(self) -> None:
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

    def test_want_without_status_note_does_not_run(self) -> None:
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

    def test_cli_send_quiet_minute(self) -> None:
        # Only the quiet path runs as a real process: with work, --send would run
        # the real reply.py, which must never run in a test (RunTest uses a stub).
        out = self.run_cli("--send")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.splitlines()[-1], '{"wakeAgent": false}')
        self.assertEqual(out.stderr, "")

    def test_cli_unreadable_manifest_fails(self) -> None:
        self.manifest.write_text("{broken")
        out = self.run_cli()
        self.assertNotEqual(out.returncode, 0)
        self.assertNotIn("wakeAgent", out.stdout)


#: Stub reply.py: records its arguments, then answers as the scenario says.
STUB = """
import json, os, sys, time
with open(os.environ["STUB_ARGS"], "a") as fh:
    fh.write(json.dumps(sys.argv[1:]) + "\\n")
mode = os.environ["STUB_MODE"]
if mode == "slow":
    time.sleep(5)
if mode == "refused":
    print("KHR_REPLY=" + json.dumps({"status": "refused", "error": "bad manifest"}))
    sys.exit(2)
if mode == "silent":
    sys.exit(0)
if mode == "verify":
    print("KHR_REPLY=" + json.dumps({"executed": False, "replies": [],
          "statusNotes": [], "reason": "publishing is not enabled on this install"}))
    sys.exit(0)
print("progress line")
print("KHR_REPLY=" + json.dumps({"executed": True, "statusNotes": [{"status": "edited"}],
      "replies": [{"status": "posted"}, {"status": "posted"}, {"status": "pending"}]}))
"""


class RunTest(GateTest):
    """With --send and work, the gate runs reply.py itself and never wakes."""

    def setUp(self) -> None:
        super().setUp()
        stub = self.dir / "reply_stub.py"
        stub.write_text(STUB)
        self.args = self.dir / "args.jsonl"
        self.runs = self.dir / "runs.jsonl"
        patcher = mock.patch.object(reply_gate, "REPLY", stub)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.mode("ok")

    def mode(self, mode: str) -> None:
        env = {"STUB_ARGS": str(self.args), "STUB_MODE": mode}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def main(self, *extra: str) -> tuple[int, list[str], str]:
        out, err = io.StringIO(), io.StringIO()
        argv = ["--manifest", str(self.manifest), "--queue", str(self.queue)]
        argv += ["--state", str(self.state), "--runs-log", str(self.runs), "--send"]
        argv += extra
        with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            rc = reply_gate.main(argv)
        return rc, out.getvalue().splitlines(), err.getvalue()

    def logged(self) -> list[dict]:
        if not self.runs.exists():
            return []
        return [json.loads(x) for x in self.runs.read_text().splitlines()]

    def calls(self) -> list[list[str]]:
        if not self.args.exists():
            return []
        return [json.loads(x) for x in self.args.read_text().splitlines()]

    def test_work_runs_reply_once_and_never_wakes(self) -> None:
        self.queue_file("ack-1.json")
        rc, out, err = self.main()
        self.assertEqual(rc, 0, err)
        self.assertEqual(out[-1], '{"wakeAgent": false}')
        self.assertEqual(
            self.calls(), [["rejections", "--queue", str(self.queue), "--execute"]]
        )
        self.assertIn("replies {'pending': 1, 'posted': 2}", err)
        self.assertIn("status notes {'edited': 1}", err)
        [entry] = self.logged()
        self.assertTrue(entry["at"].endswith("Z"))
        self.assertEqual(len(entry["result"]["replies"]), 3)

    def test_without_send_work_wakes_and_reply_does_not_run(self) -> None:
        self.queue_file("ack-1.json")
        out, err = io.StringIO(), io.StringIO()
        argv = ["--manifest", str(self.manifest), "--queue", str(self.queue)]
        argv += ["--state", str(self.state), "--runs-log", str(self.runs)]
        with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            self.assertEqual(reply_gate.main(argv), 0)
        self.assertEqual(out.getvalue().splitlines()[-1], '{"wakeAgent": true}')
        self.assertEqual((self.calls(), self.logged()), ([], []))

    def test_reply_never_gets_a_manifest_option(self) -> None:
        self.queue_file("ack-1.json")
        self.main()
        self.assertNotIn("--manifest", self.calls()[0])

    def test_same_work_runs_again_only_after_repeat_after(self) -> None:
        self.queue_file("ack-1.json")
        self.main()
        rc, out, _ = self.main()
        self.assertEqual(rc, 0)
        self.assertEqual(out[-1], '{"wakeAgent": false}')
        self.assertEqual(len(self.calls()), 1)

    def test_no_work_does_not_run_reply(self) -> None:
        rc, out, err = self.main()
        self.assertEqual((rc, out[-1], err), (0, '{"wakeAgent": false}', ""))
        self.assertEqual((self.calls(), self.logged()), ([], []))

    def test_unwritable_runs_log_fails_no_run(self) -> None:
        self.runs = self.dir / "no-such-dir" / "runs.jsonl"
        self.queue_file("ack-1.json")
        rc, out, err = self.main()
        self.assertEqual((rc, out[-1]), (0, '{"wakeAgent": false}'))
        self.assertIn("runs log not written", err)

    def test_publishing_off_does_not_run_reply(self) -> None:
        self.set_manifest(publish=False)
        self.queue_file("ack-1.json")
        self.assertEqual(self.main()[0], 0)
        self.assertEqual(self.calls(), [])

    def test_refused_run_fails_without_a_decision(self) -> None:
        self.mode("refused")
        self.queue_file("ack-1.json")
        rc, out, err = self.main()
        self.assertEqual(rc, 1)
        self.assertNotIn("wakeAgent", "\n".join(out))
        self.assertIn("FAILED: reply.py exit 2: bad manifest", err)
        self.assertEqual(self.logged()[0]["error"], "reply.py exit 2: bad manifest")

    def test_run_without_a_result_line_fails(self) -> None:
        self.mode("silent")
        self.queue_file("ack-1.json")
        rc, out, err = self.main()
        self.assertEqual(rc, 1)
        self.assertNotIn("wakeAgent", "\n".join(out))
        self.assertIn("FAILED: reply.py exit 0: no output", err)

    def test_failed_run_is_tried_again_at_the_next_run(self) -> None:
        self.mode("refused")
        self.queue_file("ack-1.json")
        self.assertEqual(self.main()[0], 1)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.main()[0], 1)
        self.assertEqual(len(self.calls()), 2)

    def test_run_past_its_deadline_is_stopped_and_fails(self) -> None:
        self.mode("slow")
        self.queue_file("ack-1.json")
        rc, out, err = self.main("--deadline", "0.5")
        self.assertEqual(rc, 1)
        self.assertNotIn("wakeAgent", "\n".join(out))
        self.assertIn("did not finish in 0.5 s", err)

    def test_verify_only_run_is_reported(self) -> None:
        self.mode("verify")
        self.queue_file("ack-1.json")
        rc, out, err = self.main()
        self.assertEqual((rc, out[-1]), (0, '{"wakeAgent": false}'))
        self.assertIn("verified only (publishing is not enabled", err)

    def test_state_written_by_the_old_gate_is_honoured(self) -> None:
        self.queue_file("ack-1.json")
        sig = reply_gate._signature(
            reply_gate.work(json.loads(self.manifest.read_text()), self.queue)
        )
        self.state.write_text(json.dumps({"signature": sig, "wokeAt": 1000.0}))
        self.assertFalse(self.decide(now=1060))
        self.assertTrue(self.decide(now=1600))


if __name__ == "__main__":
    unittest.main()
