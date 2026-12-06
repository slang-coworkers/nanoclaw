"""Record the agent's current high-level phase for a khr job (local only).

    python3 report_status.py --job /workspace/agent/jobs/<job> "Writing spec language"

One line, at most 64 characters (longer text is cut with an ellipsis). The
clipped line must pass the ASD-STE100 check of the ``khr-ste-writing`` skill
(the khrjob adapter, as a title); otherwise nothing is written and the exit code
is 2. It never contacts GitLab; whoever displays status reads
``agent-status.json``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from khrjob import (
    STATUS_MAX,
    JobError,
    load_ste_checker,
    now_iso,
    ste_title_findings,
    truncate_title,
    write_json,
)


def clip(text: str) -> str:
    """One line, cut with an ellipsis at a word boundary, never inside a code span."""
    line = " ".join(text.split())
    return (
        line if len(line) <= STATUS_MAX else truncate_title(line, STATUS_MAX - 1) + "…"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("status")
    args = ap.parse_args(argv)
    job = Path(args.job)
    if not job.is_dir():
        print(f"no such job {job}")
        return 2
    status = clip(args.status)
    try:
        findings = ste_title_findings(load_ste_checker(), "status", status)
    except JobError as exc:
        print(f"KHR_STATUS_REFUSED: {exc}")
        return 2
    if findings:
        print(
            "KHR_STATUS_REFUSED: the status does not follow ASD-STE100 "
            "(see /khr-ste-writing): " + "; ".join(findings)
        )
        return 2
    write_json(job / "agent-status.json", {"status": status, "updatedAt": now_iso()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
