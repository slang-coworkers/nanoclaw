"""The reply gate: decide, without a model call, whether khr-publisher has replies to send.

    python3 reply_gate.py [--manifest /workspace/agent/khr-manifest.json]
                          [--queue /workspace/agent/replies]
                          [--state /workspace/agent/reply-gate.json]
                          [--repeat-after 600]
                          [--send [--deadline 25]
                                  [--runs-log /workspace/agent/reply-gate-runs.jsonl]]

It is the pre-agent script of the group's recurring ``KHR_REPLIES rejections``
task (docs/scheduled-tasks.md, "Script gates"). The publisher has work when
publishing is enabled (``publishEnabled`` is true in the manifest; when it is
not, ``reply.py`` only verifies and changes nothing) and either:

- intake's reply queue holds a request file (``<queue>/*.json``: an
  acknowledgement, a ``running`` update, a rejection or a stalled-job reply), or
- a status note must move forward (``status_note.due``, the same test that
  ``reply.py`` applies), for example to ``complete`` after a publish.

A request that a run leaves in place (GitLab answered 429 or 5xx, or could not be
reached) would otherwise be tried every minute. So the gate records what it ran
for, and runs again for the same work only after ``--repeat-after`` seconds
(default 600). New work runs at once.

What it does with work depends on ``--send``:

- Without ``--send`` (the default), it answers ``{"wakeAgent": true}`` and the
  agent's turn runs ``reply.py rejections --execute``. Use this when the gateway
  holds reply writes for a human approval: ``publish.py`` waits up to 900 s for
  each write, and a turn can wait that long. The cost: after the turn, the
  runner holds the finished query open for 300 s before it takes the next task
  of the series. A reply queued in that time waits, and an acknowledgement whose
  job finishes in that time is skipped (it never follows the answer).
- With ``--send``, it runs ``reply.py rejections --queue <queue> --execute``
  itself (the same command, writes and journal as the agent's turn) and answers
  ``{"wakeAgent": false}``. No model call and no held query, so a reply waits at
  most one task interval. Use it only when reply writes need no approval: the
  run gets ``--deadline`` seconds (default 25, inside the runner's 30 s script
  budget; a task script whose first line is ``# nanoclaw-task-timeout: N`` may
  pass up to about N - 5). A run that is not done by then is stopped. That is
  safe: each reply is journaled and carries a marker that the next run finds on
  the thread, so nothing is posted twice. ``reply.py`` reads the fixed install
  manifest (it has no manifest option, as ``publish.py`` has none);
  ``--manifest`` sets only what the gate reads to decide. Each run's full
  ``KHR_REPLY`` result, or its failure, is appended to ``--runs-log``: with
  ``--send`` there is no agent turn to keep it in the task's run log.

The gate exits non-zero, with no decision line, when the manifest cannot be read,
and with ``--send`` also when ``reply.py`` refuses the run, gives no result or
passes its deadline. The scheduler counts each as a failed run. A failed send
forgets what it ran for, so the scheduler alone sets when the same work is tried
again: it backs off (2, 4, 8 ... 60 minutes) and, after eight failed runs in a
row, pauses the series and says so in the run log. A one-line summary of each
send, or why it failed, goes to standard error (``reply gate: ...``), which the
runner writes to the container log.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import status_note
from publish import DEFAULT_MANIFEST, DEFAULT_ROOT, read_log

DEFAULT_QUEUE = "/workspace/agent/replies"
DEFAULT_STATE = "/workspace/agent/reply-gate.json"
DEFAULT_RUNS_LOG = "/workspace/agent/reply-gate-runs.jsonl"
REPEAT_AFTER_S = 600
DEADLINE_S = 25
#: The script the gate runs; the tests replace it with a stub.
REPLY = Path(__file__).resolve().parent / "reply.py"


class GateError(Exception):
    """The run did not finish: the scheduler must count a failed run."""


def work(manifest: dict[str, Any], queue: Path) -> dict[str, Any]:
    """What a ``KHR_REPLIES rejections`` run would act on now."""
    queued = (
        sorted(p.name for p in queue.glob("*.json") if p.is_file())
        if queue.is_dir()
        else []
    )
    root = Path(manifest.get("publishRoot", DEFAULT_ROOT))
    due = [
        [pid, nid, row["want"]] for (pid, nid), row in status_note.due(read_log(root))
    ]
    return {"queued": queued, "due": due}


def _signature(found: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()


def _read_state(path: Path) -> dict[str, Any]:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def _write_state(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def decide(
    manifest_path: Path,
    queue: Path,
    state_path: Path,
    repeat_after: int = REPEAT_AFTER_S,
    now: float | None = None,
) -> tuple[bool, str]:
    """Whether to run ``reply.py`` now, and a one-line reason."""
    now = time.time() if now is None else now
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("publishEnabled") is not True:
        return False, "reply gate: publishing is not enabled; nothing to send"
    found = work(manifest, queue)
    if not found["queued"] and not found["due"]:
        if state_path.exists():
            state_path.unlink()
        return False, "reply gate: nothing to send"
    summary = f"{len(found['queued'])} queued, {len(found['due'])} status note(s) due"
    sig = _signature(found)
    state = _read_state(state_path)
    last = state.get("ranAt", state.get("wokeAt"))
    if (
        state.get("signature") == sig
        and isinstance(last, (int, float))
        and 0 <= now - last < repeat_after
    ):
        return False, (
            f"reply gate: {summary}; the same work ran "
            f"{int(now - last)} s ago, next try after {repeat_after} s"
        )
    _write_state(state_path, {"signature": sig, "ranAt": now})
    return True, f"reply gate: {summary}; send"


def _counts(items: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items if isinstance(items, list) else []:
        status = item.get("status", "?") if isinstance(item, dict) else "?"
        out[status] = out.get(status, 0) + 1
    return dict(sorted(out.items()))


def send(queue: Path, deadline: float) -> dict[str, Any]:
    """Run ``reply.py rejections --execute`` once; its ``KHR_REPLY`` result."""
    cmd = [sys.executable, "-I", str(REPLY), "rejections", "--queue", str(queue)]
    try:
        out = subprocess.run(
            [*cmd, "--execute"],
            capture_output=True,
            text=True,
            timeout=deadline,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise GateError(
            f"reply.py did not finish in {deadline:g} s; it was stopped, "
            "the next run continues"
        ) from None
    line = next(
        (x for x in reversed(out.stdout.splitlines()) if x.startswith("KHR_REPLY=")),
        None,
    )
    try:
        result = json.loads(line.removeprefix("KHR_REPLY=")) if line else None
    except ValueError:
        result = None
    if out.returncode != 0 or not isinstance(result, dict):
        why = result.get("error") if isinstance(result, dict) else None
        tail = why or (out.stderr.strip().splitlines() or ["no output"])[-1]
        raise GateError(f"reply.py exit {out.returncode}: {str(tail)[:300]}")
    return result


def summary(result: dict[str, Any]) -> str:
    if result.get("executed") is not True:
        return f"reply.py verified only ({result.get('reason', 'not executed')})"
    return (
        f"reply.py replies {_counts(result.get('replies'))}, "
        f"status notes {_counts(result.get('statusNotes'))}"
    )


def _log_run(path: Path, entry: dict[str, Any]) -> None:
    """Append one run to the runs log; a log that cannot be written fails no run."""
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": at, **entry}, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"reply gate: runs log not written: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--queue", default=DEFAULT_QUEUE)
    ap.add_argument("--state", default=DEFAULT_STATE)
    ap.add_argument("--repeat-after", type=int, default=REPEAT_AFTER_S)
    ap.add_argument(
        "--send",
        action="store_true",
        help="run reply.py here and never wake the agent (no approval holds only)",
    )
    ap.add_argument("--deadline", type=float, default=DEADLINE_S)
    ap.add_argument("--runs-log", default=DEFAULT_RUNS_LOG)
    args = ap.parse_args(argv)
    run, why = decide(
        Path(args.manifest), Path(args.queue), Path(args.state), args.repeat_after
    )
    print(why)
    if not args.send:
        print(json.dumps({"wakeAgent": run}))
        return 0
    if run:
        try:
            result = send(Path(args.queue), args.deadline)
        except GateError as exc:
            # Not "the same work ran": the next run must try again, so that
            # failures stay consecutive and the scheduler's back-off and pause
            # apply. A quiet minute in between would reset its count.
            Path(args.state).unlink(missing_ok=True)
            _log_run(Path(args.runs_log), {"error": str(exc)})
            print(f"reply gate: FAILED: {exc}", file=sys.stderr)
            return 1
        _log_run(Path(args.runs_log), {"result": result})
        print(f"reply gate: {summary(result)}", file=sys.stderr)
    print(json.dumps({"wakeAgent": False}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
