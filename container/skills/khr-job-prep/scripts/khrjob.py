"""Shared helpers for the khr job scripts (standard library only)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

MAX_INSTRUCTIONS_BYTES = 1024 * 1024
STATUS_MAX = 64

# The ASD-STE100 checker of the khr-ste-writing skill. The first path is fixed
# relative to these scripts (they resolve to /app/skills/<skill>/scripts in the
# container, and to container/skills/<skill>/scripts in the repository); the
# second is the container mount. There is no override and no way to skip it.
STE_CHECKER_PATHS = (
    Path(__file__).resolve().parents[2]
    / "khr-ste-writing"
    / "scripts"
    / "ste_check.py",
    Path("/app/skills/khr-ste-writing/scripts/ste_check.py"),
)
STE_SHOWN = 20  # findings listed in one refusal; the count names the rest
SteCheck = Callable[[str], "list[tuple[int, str]]"]


class JobError(RuntimeError):
    """A deterministic, reportable job failure."""


def load_ste_checker() -> SteCheck:
    """The skill's ``check_text``. A missing or broken checker fails closed."""
    for path in STE_CHECKER_PATHS:
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("khr_ste_check", path)
        if spec is None or spec.loader is None:
            break
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except (Exception, SystemExit) as exc:  # any import failure fails closed
            raise JobError(f"the STE checker {path} does not load: {exc}") from exc
        check = getattr(module, "check_text", None)
        if callable(check):
            return check
        break
    raise JobError(
        "the STE writing checker (khr-ste-writing/scripts/ste_check.py) is missing "
        "or has no check_text; the khr-ste-writing skill must be installed, and "
        "the check is never skipped"
    )


# --- the khr enforcement adapter for the vendored STE checker ------------------
#
# An allowlist, so the checked text is exactly the text GitLab displays. Prose
# (report fields, commit bodies) may hold plain sentences, blank-line paragraph
# breaks, `- ` list items and inline code spans with matching backtick runs.
# Titles, commit subjects and status lines are one line of the same, without
# lists. Anything else is refused as disallowed markup. Allowed text is then
# checked with code spans as a placeholder, wrapped lines joined per paragraph,
# and each finding mapped back to its source lines. The rendered note is checked
# against the exact grammar render_reply emits (note_findings).

MARKUP_HELP = (
    "prose fields allow plain sentences, `- ` lists and inline `code` only; "
    "put code in the diff"
)
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_URL = re.compile(r"https?://[^\s`<>\[\]]+")
_TRAILER = re.compile(r"^[A-Z][A-Za-z0-9-]*: [^<>`]*<[^<>\s@]+@[^<>\s]+>$")
_LINE_RULES = (
    (re.compile(r"^(\t| {4,})\S"), "indented code"),
    (re.compile(r"^ *#"), "a heading"),
    (re.compile(r"^ *>"), "a quote"),
    (re.compile(r"^ */"), "a line that starts with / (a GitLab quick action)"),
    (re.compile(r"^ *(\d+[.)]|\+)( |$)"), "a list marker other than `- `"),
    (re.compile(r"^ *(=+|-+) *$"), "a heading underline or rule"),
)
_CHAR_RULES = (
    (re.compile(r"`"), "an unmatched backtick"),
    (re.compile(r"[<>]"), "HTML or tag-like text"),
    (re.compile(r"&#?[A-Za-z0-9]+;"), "an HTML entity"),
    (re.compile(r"\\"), "a backslash escape"),
    (re.compile(r"[*_~]"), "emphasis (`*`, `_` or `~`)"),
    (re.compile(r"\|"), "a table"),
    (re.compile(r"[\[\]]"), "a link or image"),
)


def _markup_errors(
    label: str, lines: list[str], first_line: int, lists: bool
) -> list[str]:
    errs = []
    for n, line in enumerate(lines, first_line):
        bare = _URL.sub("url", CODE_SPAN.sub("code", line))
        why = [w for rx, w in _LINE_RULES if rx.search(bare)]
        if not lists and bare.lstrip(" ").startswith("- "):
            why.append("a list item")
        why += [w for rx, w in _CHAR_RULES if rx.search(bare)]
        errs += [
            f"{label} line {n}: disallowed markup ({w}): {MARKUP_HELP}" for w in why
        ]
    return errs


def _visible(text: str) -> str:
    return " ".join(CODE_SPAN.sub(" `x` ", text).split())


def _run(check: SteCheck, label: str, blocks: list[tuple[str, int, int]]) -> list[str]:
    """Run the checker on one line per block and map findings to source lines."""
    lines: list[str] = []
    where: list[tuple[int, int]] = []
    for text, first, last in blocks:
        visible = _visible(text)
        if not visible:
            continue
        if lines:
            lines.append("")
            where.append((first, first))
        lines.append(visible)
        where.append((first, last))
    out = []
    for n, msg in check("\n".join(lines) + "\n"):
        first, last = where[min(n, len(where)) - 1]
        at = f"line {first}" if first == last else f"lines {first}-{last}"
        out.append(f"{label} {at}: {msg}")
    return out


def _split_lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def ste_findings(
    check: SteCheck, label: str, text: str, first_line: int = 1
) -> list[str]:
    """Allowlist errors, or else ASD-STE100 findings, in prose ``text``.

    Each is ``<label> line N: ...`` (or ``lines N-M`` for a wrapped paragraph),
    counting ``first_line`` for the first line of ``text``. ``check`` (from
    ``load_ste_checker``) runs without a glossary: khr has none.
    """
    lines = _split_lines(text)
    errs = _markup_errors(label, lines, first_line, lists=True)
    if errs:
        return errs
    blocks: list[tuple[str, int, int]] = []
    cur: list[Any] | None = None
    for n, line in enumerate(lines, first_line):
        stripped = line.strip()
        item = stripped.startswith("- ")
        if (not stripped or item) and cur is not None:
            blocks.append((" ".join(cur[0]), cur[1], cur[2]))
            cur = None
        if not stripped:
            continue
        if item:
            stripped = stripped[2:]
        if cur is None:
            cur = [[stripped], n, n]
        else:
            cur[0].append(stripped)
            cur[2] = n
    if cur is not None:
        blocks.append((" ".join(cur[0]), cur[1], cur[2]))
    return _run(check, label, blocks)


def ste_title_findings(check: SteCheck, label: str, text: str) -> list[str]:
    """The same for a one-line title (Draft MR title, commit subject, status line)."""
    lines = _split_lines(text.strip())
    if len(lines) > 1:
        return [f"{label}: a title is one line: {MARKUP_HELP}"]
    errs = _markup_errors(label, lines, 1, lists=False)
    return errs or _run(check, label, [(lines[0], 1, 1)])


def commit_message_findings(check: SteCheck, sha: str, message: str) -> list[str]:
    """A full commit message: the subject as a title, the body as prose.

    A final paragraph of ``Key: Name <email>`` trailers (Signed-off-by and the
    like) is metadata, not prose, and is not checked.
    """
    lines = _split_lines(message.strip("\n"))
    k = next((i for i, line in enumerate(lines) if not line.strip()), len(lines))
    body = lines[k:]
    last = max((i for i, line in enumerate(body) if not line.strip()), default=-1)
    tail = [line for line in body[last + 1 :] if line.strip()]
    if last >= 0 and tail and all(_TRAILER.match(line) for line in tail):
        body = body[: last + 1]
    label = f"commit {sha[:12]}"
    return ste_title_findings(
        check, f"{label} subject", " ".join(lines[:k])
    ) + ste_findings(check, f"{label} message", "\n".join(body), k + 1)


_STATUSES = "complete|complete-with-incidents|rejected|blocked|no-change"
_CHECK_RESULTS = "passed|failed|infrastructure_error|timeout|skipped|not_run"
_SECTION_ORDER = (
    "Changes",
    "Would publish",
    "Checks",
    "Assumptions",
    "Problems found by the finish step",
    "Blocked",
)
_LABEL = re.compile(r"^\*\*([A-Za-z ]+):\*\*$")
_CODE = r"`[^`\n]+`"
_CHANGE_ITEM = re.compile(rf"^- {_CODE}: Draft MR from {_CODE}, \d+ commit\(s\)\.$")
_CHECK_ITEM = re.compile(rf"^- {_CODE}: ({_CHECK_RESULTS})( \(unverified\))?$")


def note_findings(
    check: SteCheck, label: str, text: str, publish_form: bool = True
) -> list[str]:
    """Check a rendered reply or note against the exact grammar render_reply emits.

    The fixed labels, list items and code spans must be the template's own; the
    embedded prose must pass the allowlist. Anything else is refused. The note
    is then checked line for line, with the labels' bold markers removed.
    """
    lines = _split_lines(text.rstrip("\n"))
    tail = "" if publish_form else r" \(dry run: nothing was published\)"
    errs: list[str] = []

    def bad(n: int, why: str) -> None:
        errs.append(
            f"{label} line {n}: {why}; the note does not match the finish template"
        )

    plain = list(lines)
    if not re.fullmatch(rf"\*\*Job status:\*\* ({_STATUSES}){tail}", lines[0]):
        bad(1, "the first line is not the job status")
    plain[0] = lines[0].replace("**", "")
    allowed = [
        s
        for s in _SECTION_ORDER
        if s != ("Would publish" if publish_form else "Changes")
    ]
    section, item, seen = "summary", False, -1
    for i in range(1, len(lines)):
        line, n = lines[i], i + 1
        m = _LABEL.match(line)
        if m:
            name = m.group(1)
            if name not in allowed or allowed.index(name) <= seen:
                bad(n, f"unexpected label {name!r}")
            else:
                seen = allowed.index(name)
            plain[i] = f"{name}:"
            section, item = name, False
            continue
        if section == "summary" or section == "Blocked" or not line.strip():
            continue
        if (
            line.startswith("  ")
            and item
            and section in ("Changes", "Would publish", "Assumptions")
        ):
            plain[i] = line[2:]  # an item's own prose, indented by the template
            continue
        if section in ("Changes", "Would publish"):
            item = bool(_CHANGE_ITEM.match(line))
        elif section == "Checks":
            item = bool(_CHECK_ITEM.match(line))
        else:
            item = line.startswith("- ")
        if not item:
            bad(n, f"a line that is not a {section} item")
    return errs or ste_findings(check, label, "\n".join(plain))


def truncate_title(text: str, limit: int) -> str:
    """Cut ``text`` to at most ``limit`` characters, never inside a code span.

    The cut is the last whitespace outside every code span; without one, the
    last position outside every code span.
    """
    text = text.strip()
    if len(text) <= limit:
        return text
    spans = [m.span() for m in CODE_SPAN.finditer(text)]

    def outside(c: int) -> bool:
        return not any(a < c < b for a, b in spans)

    cuts = [c for c in range(limit, 0, -1) if outside(c)]
    spaced = [c for c in cuts if text[c].isspace()]
    cut = (spaced or cuts or [0])[0]
    return text[:cut].rstrip(" ,;:-")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


# Command-scope config outranks repository-local config (same set as khr-deps).
HARDENED_CONFIG = (
    ("core.hooksPath", "/dev/null"),
    ("core.fsmonitor", "false"),
    ("credential.helper", ""),
)


def git_env() -> dict[str, str]:
    """Environment for every job git call: no prompts, no repository-chosen commands.

    - a missing object fails instead of a partial-clone lazy fetch (which runs a
      repository-configured upload-pack command);
    - replacement refs are ignored (they can turn a blob into a signed commit);
    - no hooks, fsmonitor, credential helpers or askpass; https and local only.
    """
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "/bin/false",
        "GIT_ALLOW_PROTOCOL": "https:file",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    n = int(env.get("GIT_CONFIG_COUNT", "0") or "0")
    for key, value in HARDENED_CONFIG:
        env[f"GIT_CONFIG_KEY_{n}"] = key
        env[f"GIT_CONFIG_VALUE_{n}"] = value
        n += 1
    env["GIT_CONFIG_COUNT"] = str(n)
    return env


def _config(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), "config", *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )


def reject_filters(repo: Path | str) -> None:
    """Refuse a repository whose own config sets git filters (checkout and status run them).

    Only repository-controlled config counts: ``--local``, plus ``--worktree`` when
    ``extensions.worktreeConfig`` enables a per-worktree file (git refuses
    ``--worktree`` on a linked worktree otherwise). Includes are followed
    explicitly, since git turns them off when a scope is named. An install-level
    filter in the image's global config, such as git-lfs, is trusted.
    """
    pattern = r"^filter\..*\.(clean|process|smudge)$"
    scopes = ["--local"]
    ext = _config(repo, "--local", "--includes", "--bool", "extensions.worktreeConfig")
    if ext.returncode == 0 and ext.stdout.strip() == "true":
        scopes.append("--worktree")
    elif ext.returncode not in (0, 1):
        raise JobError(f"{repo}: could not read git config")
    for scope in scopes:
        r = _config(repo, scope, "--includes", "--get-regexp", pattern)
        if r.returncode != 1:  # 1 = no such configuration; anything else fails closed
            raise JobError(f"{repo}: git filters are not supported in job repositories")


def git(repo: Path | str, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )
    if check and result.returncode != 0:
        raise JobError(
            f"git {' '.join(args[:3])} failed: {result.stderr.strip()[:300]}"
        )
    return result.stdout.strip()


def git_bytes(repo: Path | str, *args: str) -> bytes:
    """Raw git output (no stripping), for blob contents whose bytes are hashed."""
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        env=git_env(),
        check=False,
    )
    if result.returncode != 0:
        raise JobError(
            f"git {' '.join(args[:3])} failed: {result.stderr.decode(errors='replace').strip()[:300]}"
        )
    return result.stdout


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JobError(f"missing {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise JobError(f"{path.name} is not valid JSON: {exc}") from exc


def write_json(path: Path, data: Any, mode: int = 0o640) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.chmod(mode)
    tmp.replace(path)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def journal_path(job_root: Path) -> Path:
    """The group-level journal of would-be publications (local only, never pushed)."""
    return job_root.parent.parent / "khr-journal.jsonl"


def read_journal(job_root: Path) -> list[dict[str, Any]]:
    path = journal_path(job_root)
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def append_journal(job_root: Path, entry: dict[str, Any]) -> None:
    with journal_path(job_root).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def change_set_key(request: dict[str, Any]) -> str:
    return f"p{request['project_id']}:{request['kind']}:{request['iid']}"
