"""The deterministic comparison of one pair.

``decide`` returns ``(status, dimensions, reasons)``:

- one-sided or unfinished pairs: ``ours-pending``, ``eric-pending``,
  ``eric-only``, ``ours-only``;
- ``match``: the script is sure both results are the same in substance;
- ``mismatch``: the script is sure they differ; ``dimensions["decidedBy"]``
  names the first differing dimension in the fixed order outcome, repos,
  files, identifiers, tests;
- ``undecided``: neither; these go to the judge.

Rules (thresholds are config values, see SKILL.md):

1. **Outcome.** Categories: ``changed``, ``no-change``, ``failed``,
   ``rejected``, ``superseded``. Equal and not ``changed``: match. ``changed``
   against anything else, or ``rejected``/``superseded`` against anything
   else: mismatch. ``no-change`` against ``failed``: undecided (a blocked job
   and a job that found nothing to do can be the same answer).
2. **Repos.** The set of changed projects (by project path) must be equal,
   else mismatch.
3. **Files.** Changed files, after dropping whitespace- and wrap-only files.
   Jaccard below ``fileJaccardMismatchBelow``: mismatch.
4. **Identifiers.** Vulkan identifiers and VUIDs in the net change. Jaccard
   below ``identifierJaccardMismatchBelow``: mismatch.
5. **Tests.** Aggregate category (``pass``, ``fail``, ``infra``, ``none``).
   ``pass`` against ``fail``: mismatch. Other differences are reported only.
6. **Match** needs: equal files, equal identifiers, no opaque (binary or
   too-large) file, both diffs available, and content similarity at least
   ``contentMatch``. Anything between: undecided.
"""

from __future__ import annotations

from typing import Any

from diffnorm import FileChange, SideSummary, jaccard, similarity, summarize

DEFAULT_THRESHOLDS = {
    "contentMatch": 0.9,
    "fileJaccardMismatchBelow": 0.5,
    "identifierJaccardMismatchBelow": 0.5,
}
ORDER = ("outcome", "repos", "files", "identifiers", "tests")


def side_files(side: dict[str, Any]) -> dict[str, dict[str, FileChange]]:
    return {
        repo: {p: FileChange.from_json(c) for p, c in files.items()}
        for repo, files in (side.get("repos") or {}).items()
    }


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
    ours: dict | None, eric: dict | None, thresholds: dict[str, float], prose: list[str]
) -> tuple[str, dict[str, Any], list[str]]:
    pending = _pending_status(ours, eric)
    if pending:
        return pending, {}, []
    assert ours is not None and eric is not None
    dims: dict[str, Any] = {
        "outcome": {"ours": ours["outcome"], "eric": eric["outcome"]}
    }
    oo, eo = ours["outcome"], eric["outcome"]
    if oo != eo:
        if {oo, eo} == {"no-change", "failed"}:
            return "undecided", dims, ["outcome: no-change against failed"]
        dims["decidedBy"] = "outcome"
        return "mismatch", dims, [f"outcome: ours {oo}, eric {eo}"]
    if oo != "changed":
        return "match", dims, [f"outcome: both {oo}"]

    a: SideSummary = summarize(side_files(ours), prose)
    b: SideSummary = summarize(side_files(eric), prose)
    repos_a = {r for r, _ in a.files} | set(ours.get("repos") or {})
    repos_b = {r for r, _ in b.files} | set(eric.get("repos") or {})
    files_a, files_b = set(a.files), set(b.files)
    fj, ij = jaccard(files_a, files_b), jaccard(a.identifiers, b.identifiers)
    sim = similarity(a, b)
    unavailable = sorted(
        f"{name}:{repo}"
        for name, side in (("ours", ours), ("eric", eric))
        for repo, src in (side.get("diffSource") or {}).items()
        if src == "unavailable"
    )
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
        tests={"ours": ours.get("tests"), "eric": eric.get("tests")},
        content={"similarity": round(sim, 4), "opaque": a.opaque or b.opaque},
        unavailable=unavailable,
    )
    mismatches: list[tuple[str, str]] = []
    if repos_a != repos_b:
        mismatches.append(("repos", "changed repositories differ"))
    if fj < thresholds["fileJaccardMismatchBelow"]:
        mismatches.append(("files", f"changed files overlap {fj:.2f}"))
    if ij < thresholds["identifierJaccardMismatchBelow"]:
        mismatches.append(("identifiers", f"touched identifiers overlap {ij:.2f}"))
    if {ours.get("tests"), eric.get("tests")} == {"pass", "fail"}:
        mismatches.append(
            ("tests", f"tests: ours {ours.get('tests')}, eric {eric.get('tests')}")
        )
    if mismatches and not unavailable:
        mismatches.sort(key=lambda m: ORDER.index(m[0]))
        dims["decidedBy"] = mismatches[0][0]
        return "mismatch", dims, [m[1] for m in mismatches]
    reasons = []
    if unavailable:
        reasons.append("diff unavailable: " + ", ".join(unavailable))
    if files_a != files_b:
        reasons.append(f"changed files overlap {fj:.2f}")
    if a.identifiers != b.identifiers:
        reasons.append(f"touched identifiers overlap {ij:.2f}")
    if a.opaque or b.opaque:
        reasons.append("a binary or too-large file")
    if sim < thresholds["contentMatch"]:
        reasons.append(f"content similarity {sim:.2f}")
    if reasons:
        return "undecided", dims, reasons
    return "match", dims, [f"same files and identifiers, content similarity {sim:.2f}"]
