"""A stand-in for the ``docker`` CLI in tests. Never runs a container or a model.

    fake_docker.py <mode> <record dir> run|kill <docker argv...>

``run`` records its argv, its own environment, the ``--env-file`` contents
and stdin (when ``-i``) as ``<record>/run-<n>.json``. The command after the
image must be ``/bin/sh -c <script> khr-shadow-judge codex ...``: the gate's
probes (``features list``, ``debug prompt-input``) are answered by the fake
codex in ``fake_judge.py``; ``exec`` answers by mode on stdout, the way the
container's wrapper prints the verdict file. Mode ``sleep`` hangs until
``kill <name>`` (recorded in ``<record>/kills``) kills it.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE_JUDGE = os.path.join(HERE, "fake_judge.py")
ANSWERS = {
    "same": {"verdict": "same", "reasons": ["same files and identifiers"]},
    "different": {"verdict": "different", "reasons": ["result B adds a requirement"]},
}


def value(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


def main() -> None:
    mode, record, verb, argv = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    if verb == "kill":
        name = argv[0]
        with open(os.path.join(record, "kills"), "a", encoding="utf-8") as fh:
            fh.write(name + "\n")
        pid_file = os.path.join(record, f"pid-{name}")
        if os.path.exists(pid_file):
            with open(pid_file, encoding="utf-8") as fh:
                os.kill(int(fh.read()), signal.SIGKILL)
        return
    if verb != "run":
        sys.exit(2)
    with open(value(argv, "--env-file"), encoding="utf-8") as fh:
        env_file = fh.read()
    data = sys.stdin.read() if "-i" in argv else None
    n = len([f for f in os.listdir(record) if f.startswith("run-")])
    with open(os.path.join(record, f"run-{n}.json"), "w", encoding="utf-8") as fh:
        json.dump(
            {
                "argv": [verb, *argv],
                "env": dict(os.environ),
                "envFile": env_file,
                "stdin": data,
            },
            fh,
        )
    inner = argv[argv.index("khr-shadow-judge") + 1 :]
    if inner[0] != "codex":
        sys.exit(127)
    if inner[1] in ("features", "debug"):
        mode_for_probe = (
            mode if mode in ("leakyfeature", "leakytools", "nodev") else "same"
        )
        done = subprocess.run(
            [sys.executable, FAKE_JUDGE, "codex", mode_for_probe, "-", "-", *inner[1:]],
            capture_output=True,
            text=True,
            check=False,
        )
        sys.stdout.write(done.stdout)
        sys.exit(done.returncode)
    if mode == "sleep":
        with open(
            os.path.join(record, f"pid-{value(argv, '--name')}"), "w", encoding="utf-8"
        ) as fh:
            fh.write(str(os.getpid()))
        time.sleep(60)
    if mode == "exit1":
        sys.exit(1)
    if mode == "noout":
        return
    if mode == "badjson":
        sys.stdout.write("{not json")
        return
    sys.stdout.write(json.dumps(ANSWERS.get(mode, ANSWERS["same"])))


main()
