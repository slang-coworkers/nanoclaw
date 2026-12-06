"""Shared helpers for the khr job scripts (standard library only)."""

from __future__ import annotations

import hashlib
import html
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
# ``check_text`` skips headings, quotes, table rows and HTML lines, counts words
# per source line, and knows only ``` fences and single-backtick code. Text that
# GitLab shows must not hide from it, so every khr check (finish, publish,
# status) goes through ``ste_findings`` / ``ste_title_findings``. They turn the
# text into what a reader sees, one paragraph per line, then call ``check_text``
# on that and map each finding back to the source lines:
#
# - fenced code (``` or ~~~, any length) is dropped; inline code with any number
#   of backticks becomes a placeholder code span;
# - a heading, a table cell, and a ``>`` quote block are checked as text, each as
#   its own paragraph;
# - HTML tags are removed and the text of an HTML comment is kept; entities and
#   Markdown backslash escapes are decoded (so ``safe_note`` output checks the
#   same as its input);
# - soft line breaks are joined, so a wrapped sentence counts as one sentence.

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^ {0,3}#{1,6}(?:\s+|$)")
_HEADING_CLOSE = re.compile(r"\s+#+\s*$")
_RULE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
_SETEXT = re.compile(r"^ {0,3}=+\s*$")
_QUOTE = re.compile(r"^ {0,3}>\s?")
_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_CELL_SPLIT = re.compile(r"(?<!\\)\|")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_COMMENT = re.compile(r"<!--(.*?)(?:-->|$)", re.DOTALL)
_TAG = re.compile(r"</?[A-Za-z][^<>]*>")
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_LEAD = re.compile(r"^[\s#|><]+")


def _visible(text: str) -> str:
    """One block's text as a reader sees it, on one line, in check_text's terms."""
    text = INLINE_CODE.sub(" `x` ", text)
    text = html.unescape(text)
    text = _COMMENT.sub(lambda m: " " + m.group(1) + " ", text)
    text = _TAG.sub(" ", text)
    text = _ESCAPE.sub(r"\1", text)
    text = _LEAD.sub("", " ".join(text.split()))
    return "" if _RULE.match(text) else text


def _blocks(text: str) -> list[tuple[str, int, int]]:
    """(visible text, first line, last line) for each paragraph-like block."""
    blocks: list[tuple[str, int, int]] = []
    cur: list[Any] | None = None  # [parts, first, last, quoted]
    fence = ""

    def flush() -> None:
        nonlocal cur
        if cur is not None:
            blocks.append((" ".join(cur[0]), cur[1], cur[2]))
            cur = None

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for n, raw in enumerate(lines, 1):
        if fence:
            m = _FENCE.match(raw)
            if (
                m
                and m.group(1)[0] == fence[0]
                and len(m.group(1)) >= len(fence)
                and not m.group(2).strip()
            ):
                fence = ""
            continue
        line, quoted = raw, False
        m = _QUOTE.match(line)
        while m:
            line, quoted = line[m.end() :], True
            m = _QUOTE.match(line)
        m = _FENCE.match(line)
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            flush()
            fence = m.group(1)
            continue
        if not line.strip() or _RULE.match(line) or _SETEXT.match(line):
            flush()
            continue
        if "|" in line and "-" in line and _TABLE_SEP.match(line):
            flush()
            continue
        if _HEADING.match(line):
            flush()
            heading = _HEADING_CLOSE.sub("", _HEADING.sub("", line, count=1))
            blocks.append((heading, n, n))
            continue
        if line.lstrip().startswith("|"):
            flush()
            row = INLINE_CODE.sub(" `x` ", line)
            blocks += [(cell, n, n) for cell in _CELL_SPLIT.split(row) if cell.strip()]
            continue
        item = _ITEM.match(line)
        if item or (cur is not None and cur[3] != quoted):
            flush()
        if item:
            line = line[item.end() :]
        if cur is None:
            cur = [[line.strip()], n, n, quoted]
        else:
            cur[0].append(line.strip())
            cur[2] = n
    flush()
    return blocks


def _run(check: SteCheck, label: str, blocks: list[tuple[str, int, int]]) -> list[str]:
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


def ste_findings(
    check: SteCheck, label: str, text: str, first_line: int = 1
) -> list[str]:
    """ASD-STE100 findings in Markdown ``text`` as ``<label> line N: <rule>: <fix>``.

    Line numbers count from ``first_line`` for the first line of ``text``.
    ``check`` (from ``load_ste_checker``) runs without a glossary: khr has none.
    """
    shift = first_line - 1
    return _run(check, label, [(t, a + shift, b + shift) for t, a, b in _blocks(text)])


def ste_title_findings(check: SteCheck, label: str, text: str) -> list[str]:
    """Findings in a one-line plain-text title (Draft MR title, commit subject, status)."""
    return _run(check, label, [(" ".join(text.split()), 1, 1)])


def commit_message_findings(check: SteCheck, sha: str, message: str) -> list[str]:
    """Findings in a full commit message: the subject as a title, the body as Markdown."""
    lines = message.strip("\n").split("\n")
    k = next((i for i, line in enumerate(lines) if not line.strip()), len(lines))
    label = f"commit {sha[:12]}"
    return ste_title_findings(
        check, f"{label} subject", " ".join(lines[:k])
    ) + ste_findings(check, f"{label} message", "\n".join(lines[k:]), k + 1)


def truncate_title(text: str, limit: int) -> str:
    """Cut ``text`` to at most ``limit`` characters, never inside a code span.

    The cut is the last whitespace outside every code span; without one, the
    last position outside every code span.
    """
    text = text.strip()
    if len(text) <= limit:
        return text
    spans = [m.span() for m in INLINE_CODE.finditer(text)]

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
