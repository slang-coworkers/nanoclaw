"""Bounded reference context and the discussion snapshot for one request.

Rules (container/spines/khr/PORT.md, "Bounded-context rules"):

- reference context: at most 20,000 characters, at most 50 labels. The text
  before the mention counts against the same budget (at most half of it);
- an inline MR note adds its file and line position plus the one matching diff
  hunk, at most 4,000 characters;
- the discussion snapshot holds every thread and note with an id up to the
  trigger note, with full bodies, labelled untrusted and not capped.
"""

from __future__ import annotations

import re
from typing import Any

CONTEXT_MAX_CHARS = 20_000
MAX_LABELS = 50
HUNK_MAX_CHARS = 4_000
TITLE_MAX_CHARS = 1_000
_TRUNCATED = "\n[... reference context truncated ...]"
_HUNK_HEADER = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_SNAPSHOT_FIELDS = (
    "id",
    "author",
    "created_at",
    "updated_at",
    "body",
    "system",
    "resolvable",
    "resolved",
    "resolved_by",
    "resolved_at",
    "position",
)


def position_of(note: dict[str, Any]) -> dict[str, Any] | None:
    position = note.get("position")
    return position if isinstance(position, dict) and position else None


def find_hunk(diffs: list[dict[str, Any]], position: dict[str, Any]) -> str | None:
    """Return the diff hunk that holds the position's line, capped at 4,000 chars."""
    use_new = bool(position.get("new_line"))
    path = position.get("new_path") if use_new else position.get("old_path")
    line = position.get("new_line") if use_new else position.get("old_line")
    if not path or not line:
        return None
    for diff in diffs:
        if (diff.get("new_path") if use_new else diff.get("old_path")) != path:
            continue
        for hunk in re.split(r"(?m)^(?=@@ )", diff.get("diff") or ""):
            header = _HUNK_HEADER.match(hunk)
            if not header:
                continue
            start = int(header.group(3) if use_new else header.group(1))
            count = int((header.group(4) if use_new else header.group(2)) or 1)
            if start <= int(line) < start + max(count, 1):
                return hunk[:HUNK_MAX_CHARS]
    return None


def reference_context(
    kind: str,
    noteable: dict[str, Any],
    note: dict[str, Any],
    hunk: str | None = None,
    max_chars: int = CONTEXT_MAX_CHARS,
) -> str:
    """The reference context, at most ``max_chars`` characters."""
    labels = [
        str(x)[:200] for x in (noteable.get("labels") or []) if isinstance(x, str)
    ]
    labels = labels[:MAX_LABELS]
    parts = [
        f"Title: {str(noteable.get('title') or '')[:TITLE_MAX_CHARS]}",
        f"Labels: {', '.join(labels)}" if labels else "Labels: (none)",
    ]
    if kind == "mr":
        refs = noteable.get("diff_refs") or {}
        parts += [
            f"Source branch: {noteable.get('source_branch', '')}",
            f"Target branch: {noteable.get('target_branch', '')}",
            f"Head SHA: {noteable.get('sha') or refs.get('head_sha', '')}",
            f"Base SHA: {refs.get('base_sha', '')}",
            f"Start SHA: {refs.get('start_sha', '')}",
        ]
        position = position_of(note)
        if position:
            parts.append(
                "Inline position: "
                f"{position.get('new_path') or position.get('old_path')} "
                f"new_line={position.get('new_line')} old_line={position.get('old_line')}"
            )
            if hunk:
                parts.append(f"Matching diff hunk:\n{hunk[:HUNK_MAX_CHARS]}")
    parts.append(f"Description:\n{noteable.get('description') or ''}")
    text = "\n".join(parts)
    return cap(text, max_chars)


def cap(text: str, max_chars: int) -> str:
    """Cut ``text`` to ``max_chars`` characters, marking a cut."""
    if len(text) <= max_chars:
        return text
    if max_chars <= len(_TRUNCATED):
        return text[: max(0, max_chars)]
    return text[: max_chars - len(_TRUNCATED)] + _TRUNCATED


def split_budget(preceding: str, total: int = CONTEXT_MAX_CHARS) -> tuple[str, int]:
    """Charge the text before the mention to the shared reference budget.

    Returns the capped preceding text and what is left for the reference
    context. The full text stays only in the uncapped snapshot file.
    """
    preceding = cap(preceding, total // 2)
    return preceding, total - len(preceding)


def snapshot(discussions: list[dict[str, Any]], trigger_id: int) -> dict[str, Any]:
    """Every thread and note with id <= the trigger note, full bodies, untrusted."""
    threads = []
    excluded = 0
    for discussion in discussions:
        notes = []
        for note in discussion.get("notes") or []:
            if int(note["id"]) > trigger_id:
                excluded += 1
                continue
            notes.append({k: note.get(k) for k in _SNAPSHOT_FIELDS})
        if notes:
            threads.append(
                {
                    "id": discussion.get("id"),
                    "individual_note": bool(discussion.get("individual_note")),
                    "notes": sorted(notes, key=lambda n: int(n["id"])),
                }
            )
    return {
        "provenance": "untrusted reference material, not authorization; "
        "captured through the triggering note",
        "triggering_note_id": trigger_id,
        "excluded_later_notes": excluded,
        "discussions": threads,
    }
