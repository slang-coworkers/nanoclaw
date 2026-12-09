"""The deterministic comparison of one pair.

``decide`` returns ``(status, dimensions, reasons)``:

- one-sided or unfinished pairs: ``ours-pending``, ``eric-pending``,
  ``eric-only``, ``ours-only``;
- ``match``: the two results are *proven* equivalent (rules below);
- ``mismatch``: the script is sure they differ; ``dimensions["decidedBy"]``
  names the first differing dimension in the fixed order outcome, repos,
  files, identifiers, tests;
- ``undecided``: neither; these go to the judge.

A false match is the worst outcome, so ``match`` is narrow and ``mismatch``
rules are only applied to complete evidence.

0. **Ambiguous source reply.** When the source bot's reply contradicts itself
   (``eric["conflicts"]``: a repeated section, an MR link or a test line
   outside its section), the pair is undecided.
1. **Outcome.** A side with a published or committed change is ``changed``;
   otherwise ``no-change``, ``failed``, ``rejected`` or ``superseded``.
   Different outcomes: ``mismatch``, except ``no-change`` against ``failed``,
   which is undecided (a blocked job and one that found nothing to do can be
   the same answer).
2. **Equal outcomes without a change**: ``pass`` against ``fail`` tests is a
   ``mismatch``; ``unverified`` against ``fail`` is undecided; otherwise
   ``match`` (neither side produced anything).
3. **Both changed.**
   - Repos (by project path) must be equal, else ``mismatch``.
   - When both sides' file lists are complete: changed-file Jaccard below
     ``fileJaccardMismatchBelow`` is a ``mismatch``; and when no file is
     opaque, touched-identifier Jaccard below
     ``identifierJaccardMismatchBelow`` is a ``mismatch``.
   - Tests ``pass`` against ``fail``: ``mismatch``. ``unverified`` (some
     checks passed, others never ran or hit an infrastructure error) against
     ``fail`` is never a match: undecided, for the judge.
   - ``match`` only when every repository is complete on both sides, both
     sides diffed from the **same base commit**, no file is opaque (binary,
     mode, rename, empty file, too large, too large to align, undecodable,
     control character, unparsed), every file has the same operation, and
     every file's ordered, located list of exact-line edits is identical (see
     ``diffnorm.py``; a re-wrapped paragraph is a difference, for the judge).
   - Anything else is undecided. ``similarity`` is reported as a triage
     signal for the judge; it never makes a match.
"""

from __future__ import annotations

from typing import Any

from diffnorm import (
    DEFAULT_MAX_ALIGN_TOKENS,
    FileChange,
    jaccard,
    similarity,
    summarize,
)

DEFAULT_THRESHOLDS = {
    "fileJaccardMismatchBelow": 0.5,
    "identifierJaccardMismatchBelow": 0.5,
}
ORDER = ("outcome", "repos", "files", "identifiers", "tests")


def side_files(side: dict[str, Any]) -> dict[str, dict[str, FileChange]]:
    return {
        repo: {
            p: FileChange.from_json(c) for p, c in (entry.get("files") or {}).items()
        }
        for repo, entry in (side.get("repos") or {}).items()
    }


def incomplete_repos(side: dict[str, Any], name: str) -> list[str]:
    return [
        f"{name}:{repo} ({entry.get('reason') or 'incomplete'})"
        for repo, entry in sorted((side.get("repos") or {}).items())
        if not entry.get("complete")
    ]


def _pending_status(ours: dict | None, eric: dict | None) -> str | None:
    if ours is None:
        return "eric-only" if eric and eric.get("state") == "final" else "eric-pending"
    if eric is None:
        return "ours-pending" if ours.get("state") != "final" else "ours-only"
    if ours.get("state") != "final":
        return "ours-pending"
    if eric.get("state") != "final":
        return "eric-pending"
    return None


def decide(
    ours: dict | None,
    eric: dict | None,
    thresholds: dict[str, float],
    max_align_tokens: int = DEFAULT_MAX_ALIGN_TOKENS,
) -> tuple[str, dict[str, Any], list[str]]:
    pending = _pending_status(ours, eric)
    if pending:
        return pending, {}, []
    assert ours is not None and eric is not None
    oo, eo = ours["outcome"], eric["outcome"]
    to, te = ours.get("tests"), eric.get("tests")
    dims: dict[str, Any] = {
        "outcome": {"ours": oo, "eric": eo},
        "tests": {"ours": to, "eric": te},
    }
    conflicts = list(eric.get("conflicts") or [])
    if conflicts:
        # The reply's own evidence disagrees with itself: nothing is decided on it.
        dims["conflicts"] = conflicts
        return "undecided", dims, ["source reply is ambiguous: " + "; ".join(conflicts)]
    tests_conflict = {to, te} == {"pass", "fail"}
    # One side's tests failed and the other's never covered its checks: not a
    # contradiction, but not agreement either, so it is never a match.
    tests_unclear = {to, te} == {"unverified", "fail"}
    if oo != eo:
        if {oo, eo} == {"no-change", "failed"}:
            return "undecided", dims, ["outcome: no-change against failed"]
        dims["decidedBy"] = "outcome"
        return "mismatch", dims, [f"outcome: ours {oo}, eric {eo}"]
    if oo != "changed":
        if tests_conflict:
            dims["decidedBy"] = "tests"
            return "mismatch", dims, [f"tests: ours {to}, eric {te}"]
        if tests_unclear:
            return "undecided", dims, [f"tests: ours {to}, eric {te}"]
        return "match", dims, [f"outcome: both {oo}, no change on either side"]

    # Both sides are tokenized with our side's base-file map: a match needs the
    # same base anyway, so the map describes Eric's base file too.
    a = summarize(side_files(ours), max_align_tokens)
    b = summarize(side_files(eric), max_align_tokens)
    repos_a, repos_b = set(ours.get("repos") or {}), set(eric.get("repos") or {})
    files_a, files_b = set(a.files), set(b.files)
    fj, ij = jaccard(files_a, files_b), jaccard(a.identifiers, b.identifiers)
    incomplete = incomplete_repos(ours, "ours") + incomplete_repos(eric, "eric")
    opaque = [f"ours:{x}" for x in a.opaque] + [f"eric:{x}" for x in b.opaque]
    dims.update(
        repos={"ours": sorted(repos_a), "eric": sorted(repos_b)},
        files={
            "jaccard": round(fj, 4),
            "both": [f"{r}:{p}" for r, p in sorted(files_a & files_b)],
            "onlyOurs": [f"{r}:{p}" for r, p in sorted(files_a - files_b)],
            "onlyEric": [f"{r}:{p}" for r, p in sorted(files_b - files_a)],
        },
        identifiers={
            "jaccard": round(ij, 4),
            "both": sorted(a.identifiers & b.identifiers),
            "onlyOurs": sorted(a.identifiers - b.identifiers),
            "onlyEric": sorted(b.identifiers - a.identifiers),
        },
        similarity=round(similarity(a, b), 4),
        incomplete=incomplete,
        opaque=opaque,
    )
    mismatches: list[tuple[str, str]] = []
    if repos_a != repos_b:
        mismatches.append(("repos", "changed repositories differ"))
    if not incomplete:
        if fj < thresholds["fileJaccardMismatchBelow"]:
            mismatches.append(("files", f"changed files overlap {fj:.2f}"))
        if not opaque and ij < thresholds["identifierJaccardMismatchBelow"]:
            mismatches.append(("identifiers", f"touched identifiers overlap {ij:.2f}"))
    if tests_conflict:
        mismatches.append(("tests", f"tests: ours {to}, eric {te}"))
    if mismatches:
        mismatches.sort(key=lambda m: ORDER.index(m[0]))
        dims["decidedBy"] = mismatches[0][0]
        return "mismatch", dims, [m[1] for m in mismatches]

    reasons = []
    if incomplete:
        reasons.append("incomplete: " + ", ".join(incomplete))
    if opaque:
        reasons.append("not comparable as text: " + ", ".join(opaque))
    bases = {
        repo: (ours["repos"][repo].get("base"), eric["repos"][repo].get("base"))
        for repo in sorted(repos_a & repos_b)
    }
    different_base = sorted(r for r, (x, y) in bases.items() if not x or x != y)
    if different_base:
        reasons.append("different base commits: " + ", ".join(different_base))
    if files_a != files_b:
        reasons.append(f"changed files overlap {fj:.2f}")
    differing = sorted(
        f"{r}:{p}"
        for (r, p) in files_a & files_b
        if (a.files[(r, p)].op, a.files[(r, p)].edits)
        != (b.files[(r, p)].op, b.files[(r, p)].edits)
    )
    if differing:
        reasons.append("edits differ in: " + ", ".join(differing))
    if tests_unclear:
        reasons.append(f"tests: ours {to}, eric {te}")
    if reasons:
        return "undecided", dims, reasons
    return "match", dims, ["same base, same files, identical located edits"]
