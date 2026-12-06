"""Check a draft exactly as the khr scripts do (finish, publish, status).

    python3 khr_ste_check.py draft.md            # Markdown prose
    python3 khr_ste_check.py --title "Add it"    # a title, subject or status
    cat draft.md | python3 khr_ste_check.py --stdin

It runs the vendored ``ste_check.py`` through the khr adapter in
``khr-job-prep/scripts/khrjob.py``: headings, quotes, table cells and HTML text
are checked, wrapped lines are joined, and code is exempt. Prints one finding
per line; exits 1 on findings and 2 if the checker is missing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "khr-job-prep" / "scripts")
)

from khrjob import JobError, load_ste_checker, ste_findings, ste_title_findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("path", nargs="?")
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--title", help="check this one-line text as a title")
    args = ap.parse_args(argv)
    try:
        check = load_ste_checker()
    except JobError as exc:
        print(exc)
        return 2
    if args.title is not None:
        findings = ste_title_findings(check, "title", args.title)
    else:
        if args.stdin or not args.path:
            text = sys.stdin.read()
        else:
            text = Path(args.path).read_text(encoding="utf-8")
        findings = ste_findings(check, "draft", text)
    print("\n".join(findings) if findings else "STE: no findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
