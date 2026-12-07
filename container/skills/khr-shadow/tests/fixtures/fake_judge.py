"""A stand-in for ``codex exec`` in tests. Never calls a model.

    fake_judge.py <mode> <out> [<counter>]
    fake_judge.py argvdump <dump> <codex argv...>

It reads the prompt from stdin (and fails if stdin is a terminal), counts its
calls in ``<counter>``, and writes an answer to ``<out>`` by mode. ``argvdump``
acts as ``codex``: it records its argv, environment, working directory and
prompt in ``<dump>``, writes the prompt into the log and SQLite directories it
was given (to prove they are deleted afterwards), and answers ``same``.
"""

from __future__ import annotations

import json
import os
import sys
import time

if sys.stdin.isatty():
    sys.exit(9)
prompt = sys.stdin.read()
mode = sys.argv[1]
if mode == "argvdump":
    dump, argv = sys.argv[2], sys.argv[3:]
    out = argv[argv.index("-o") + 1]
    log_dir = next(
        a.split("=", 1)[1].strip('"') for a in argv if a.startswith("log_dir=")
    )
    for d in (log_dir, os.environ.get("CODEX_SQLITE_HOME", "")):
        with open(os.path.join(d, "trace.txt"), "w", encoding="utf-8") as fh:
            fh.write(prompt)
    with open(dump, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "argv": argv,
                "env": dict(os.environ),
                "cwd": os.getcwd(),
                "prompt": prompt,
                "logDir": log_dir,
            },
            fh,
        )
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"verdict": "same", "reasons": ["dumped"]}, fh)
    sys.exit(0)
out = sys.argv[2]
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
