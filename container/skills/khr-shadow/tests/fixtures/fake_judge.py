"""A stand-in for ``codex`` in tests. Never calls a model.

    fake_judge.py <mode> <out> [<counter>]
    fake_judge.py codex <mode> <counter|-> <dump|-> <codex argv...>

The first form answers one judgment by mode. The second acts as the ``codex``
executable: ``features list`` and ``debug prompt-input`` emulate codex 0.170.0
(every DISABLED_FEATURES flag on until ``--disable``d, ``unified_exec`` and a
removed flag stuck on, one ``functions.exec`` tool while ``shell_tool`` is on,
the ``developer_instructions`` value as a developer message). ``exec`` reads
the data from stdin (failing if stdin is a terminal), counts the call, writes
the data into the log and SQLite directories it was given (to prove they are
deleted afterwards), records argv/env/cwd/data in ``<dump>``, and answers by
mode. Modes ``leakyfeature``, ``leakytools`` and ``nodev`` break the probes.
"""

from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))

ANSWERS = {
    "same": {
        "verdict": "same",
        "reasons": ["same files and identifiers; wording differs"],
    },
    "different": {"verdict": "different", "reasons": ["result B adds a requirement"]},
    "unsure": {"verdict": "unsure", "reasons": ["not enough context"]},
    "extra": {"verdict": "same", "reasons": ["x"], "confidence": 1},
    "badverdict": {"verdict": "maybe", "reasons": ["x"]},
}


def answer(mode: str, out: str) -> None:
    if mode == "sleep":
        time.sleep(60)
    if mode == "exit1":
        sys.exit(1)
    if mode == "noout":
        sys.exit(0)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(
            "{not json"
            if mode == "badjson"
            else json.dumps(ANSWERS.get(mode, ANSWERS["same"]))
        )


def config_value(argv: list[str], key: str) -> str | None:
    for i, a in enumerate(argv[:-1]):
        if a == "-c" and argv[i + 1].startswith(key + "="):
            return argv[i + 1].split("=", 1)[1]
    return None


def fake_codex(mode: str, counter: str, dump: str, argv: list[str]) -> None:
    from judge import DISABLED_FEATURES

    disabled = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--disable"}
    features = {f: f not in disabled for f in DISABLED_FEATURES}
    features.update(unified_exec=True, item_ids=True, enable_request_compression=True)
    if mode == "leakyfeature":
        features["brand_new_tool"] = True
    if argv[:2] == ["features", "list"]:
        for name, on in sorted(features.items()):
            print(f"{name:40} stable {'true' if on else 'false'}")
        return
    if argv[:2] == ["debug", "prompt-input"]:
        tools = []
        if features["shell_tool"] or mode == "leakytools":
            tools = [
                {
                    "type": "namespace",
                    "name": "functions",
                    "tools": [{"type": "function", "name": "exec"}],
                }
            ]
        items: list[dict] = [
            {"type": "additional_tools", "role": "developer", "tools": tools}
        ]
        dev = config_value(argv, "developer_instructions")
        if dev is not None and mode != "nodev":
            items.append(
                {
                    "type": "message",
                    "role": "developer",
                    "content": [{"type": "input_text", "text": json.loads(dev)}],
                }
            )
        items.append(
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": argv[-1]}],
            }
        )
        print(json.dumps(items))
        return
    if argv[:1] != ["exec"]:
        sys.exit(2)
    if sys.stdin.isatty():
        sys.exit(9)
    data = sys.stdin.read()
    if counter != "-":
        with open(counter, "a", encoding="utf-8") as fh:
            fh.write("x")
    log_dir = json.loads(config_value(argv, "log_dir") or '""')
    for d in (log_dir, os.environ.get("CODEX_SQLITE_HOME", "")):
        if d:
            with open(os.path.join(d, "trace.txt"), "w", encoding="utf-8") as fh:
                fh.write(data)
    if dump != "-":
        with open(dump, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "argv": argv,
                    "env": dict(os.environ),
                    "cwd": os.getcwd(),
                    "cwdEntries": sorted(os.listdir(".")),
                    "data": data,
                    "developer": json.loads(
                        config_value(argv, "developer_instructions") or '""'
                    ),
                },
                fh,
            )
    answer(mode, argv[argv.index("-o") + 1])


if sys.argv[1] == "codex":
    fake_codex(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
else:
    if sys.stdin.isatty():
        sys.exit(9)
    sys.stdin.read()
    if len(sys.argv) > 3:
        with open(sys.argv[3], "a", encoding="utf-8") as fh:
            fh.write("x")
    answer(sys.argv[1], sys.argv[2])
