"""The reply gate: wake khr-publisher's ``KHR_REPLIES rejections`` task only when it has work.

    python3 reply_gate.py [--manifest /workspace/agent/khr-manifest.json]
                          [--queue /workspace/agent/replies]
                          [--state /workspace/agent/reply-gate.json]
                          [--repeat-after 600]

It is the pre-agent script of the group's recurring task (docs/scheduled-tasks.md,
"Script gates"). It runs before any model call, and its last output line is the
decision: ``{"wakeAgent": true}`` or ``{"wakeAgent": false}``. It never adds
``data``, so a woken run's prompt stays exactly ``KHR_REPLIES rejections``.

The publisher has work when publishing is enabled (``publishEnabled`` is true in
the manifest; when it is not, ``reply.py`` only verifies and changes nothing) and
either:

- intake's reply queue holds a request file (``<queue>/*.json``: an
  acknowledgement, a ``running`` update, a rejection or a stalled-job reply), or
- a status note must move forward (``status_note.due``, the same test that
  ``reply.py`` applies), for example to ``complete`` after a publish.

A request that a run leaves in place (GitLab answered 429 or 5xx, or could not be
reached) would otherwise wake the agent every minute. So the gate records what it
woke for, and wakes again for the same work only after ``--repeat-after`` seconds
(default 600). New work wakes it at once.

It only reads: it writes nothing but its own state file, never the queue or the
publish log, and it takes no lock (a torn last line of the log is skipped, as
``read_log`` does). An unreadable manifest raises: the run counts as a script
failure, the scheduler backs off, and after eight failures it pauses the series
and says so in the run log. An unreadable state file is ignored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import status_note
from publish import DEFAULT_MANIFEST, DEFAULT_ROOT, read_log

DEFAULT_QUEUE = "/workspace/agent/replies"
DEFAULT_STATE = "/workspace/agent/reply-gate.json"
REPEAT_AFTER_S = 600


def work(manifest: dict[str, Any], queue: Path) -> dict[str, Any]:
    """What the publisher's ``KHR_REPLIES rejections`` run would act on now."""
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
    """Whether to wake the publisher, and a one-line reason."""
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
    last = state.get("wokeAt")
    if (
        state.get("signature") == sig
        and isinstance(last, (int, float))
        and 0 <= now - last < repeat_after
    ):
        return False, (
            f"reply gate: {summary}; the same work woke the agent "
            f"{int(now - last)} s ago, next try after {repeat_after} s"
        )
    _write_state(state_path, {"signature": sig, "wokeAt": now})
    return True, f"reply gate: {summary}; wake"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--queue", default=DEFAULT_QUEUE)
    ap.add_argument("--state", default=DEFAULT_STATE)
    ap.add_argument("--repeat-after", type=int, default=REPEAT_AFTER_S)
    args = ap.parse_args(argv)
    wake, why = decide(
        Path(args.manifest), Path(args.queue), Path(args.state), args.repeat_after
    )
    print(why)
    print(json.dumps({"wakeAgent": wake}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
