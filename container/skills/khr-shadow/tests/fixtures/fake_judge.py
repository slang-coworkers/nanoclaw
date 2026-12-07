"""A stand-in for ``codex exec`` in tests. Never calls a model.

    fake_judge.py <mode> <out> [<counter>]

It reads the prompt from stdin (and fails if stdin is a terminal), counts its
calls in ``<counter>``, and writes an answer to ``<out>`` by mode.
"""

from __future__ import annotations

import json
import sys
import time

mode, out = sys.argv[1], sys.argv[2]
if sys.stdin.isatty():
    sys.exit(9)
prompt = sys.stdin.read()
if len(sys.argv) > 3:
    with open(sys.argv[3], "a", encoding="utf-8") as fh:
        fh.write("x")
if mode == "sleep":
    time.sleep(60)
elif mode == "exit1":
    sys.exit(1)
elif mode == "noout":
    sys.exit(0)
answers = {
    "same": {
        "verdict": "same",
        "reasons": ["same files and identifiers; wording differs"],
    },
    "different": {"verdict": "different", "reasons": ["result B adds a requirement"]},
    "unsure": {"verdict": "unsure", "reasons": ["not enough context"]},
    "extra": {"verdict": "same", "reasons": ["x"], "confidence": 1},
    "badverdict": {"verdict": "maybe", "reasons": ["x"]},
}
with open(out, "w", encoding="utf-8") as fh:
    if mode == "badjson":
        fh.write("{not json")
    else:
        fh.write(json.dumps(answers[mode]))
