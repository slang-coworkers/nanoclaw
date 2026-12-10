"""Prepare a khr job: pin bases, create worktrees, write targets.json and trusted-instructions.json.

    python3 prepare_job.py --job /workspace/agent/jobs/<job> [--manifest PATH]

Inputs: ``request.json`` in the job root (written by the replay injector or the
host), and the install's repository manifest (default
``/workspace/agent/khr-manifest.json``, install-local, never committed)::

    {"schema": 1, "gitlabUrl": "https://<host>",
     "identity": {"name": "<commit name>", "email": "<commit email>"},
     "deploymentId": "khrbot-production",
     "cacheRoot": "/workspace/agent/khr-cache",
     "repositories": [{"name": "vulkan-docs", "projectPath": "<group>/<project>",
                       "targetBranch": "newer-of-main-master"}],
     "jobRepositories": {"<project id>": ["vulkan-docs", "..."]}}

``identity`` is the bot account's commit identity, the one the source bot used
(its account name and email). ``deploymentId`` (default ``khrbot-production``)
is the source deployment's id: it is part of every branch name.

Rules (parity with the source harness):

- Target branch: an explicit branch name, or ``newer-of-main-master``: of the
  existing ``main``/``master`` the descendant wins, else the newer committer
  date, ties go to ``main``.
- Base: replay jobs pin the target as it was when the request was posted (the
  last first-parent commit before the note's timestamp); live jobs pin its tip.
- Branch: new work goes to ``codex/khrbot-<deployment>-<short id>-<digest>``
  (``khrjob.topic_branch``), the source bot's name for the request, the same in
  every repository. The worktree itself is on a job-local branch; the finish
  step names the bundle's branch.
- A follow-up continues its thread's change set, as the source bot did ("it
  will only add commits to an MR that it owns"). GitLab is only read (GET),
  through the gateway, as the bot account (``GET /user``):

  - an MR request on an MR the bot account owns (its author): that MR, which
    must then be continuable (same project, open, no auto-merge; draft or ready
    does not matter, and neither does which bot opened it);
  - an MR request on a person's MR: never that MR or its branch. The request
    starts a new change set from the target, as an issue request does;
  - the other open MRs of the change set, all opened by the bot account: those
    from a branch of a job made on this thread (``khrjob.branch_thread``), and
    for an owned MR on the thread that made it or from its own branch. As the
    source bot keeps one change set for an issue and every MR of it, an MR
    made for a request on any of those MRs belongs too
    (``khrjob.change_set_threads``).

  Per repository the MR the request was made on wins, then the newest. Such a
  repository starts from the MR's source branch as it is now (people push to
  it too), which must be the MR head, and ``targets.json`` records
  ``continues``; the publisher fast-forwards that branch after its own checks.
  Every other repository starts from its target, as for a new request.
- A replay continues the change set as the source bot had it when the request
  was posted, found by the same rules on GitLab (read only): only an MR that
  was open at the note (created before it, not yet merged or closed) and made
  for an earlier request counts, and each starts at the newest MR version at or
  before the note. The source bot's MR for the request itself was opened after
  the note, so it never counts, and a job sent again starts where its first run
  did. The local journal is never a base: it holds our own earlier replies,
  which can differ from the ones the person was answering.
- A job id that runs again (its old directory moved away) gets fresh
  worktrees: the earlier run's job-local branch is archived under
  ``refs/khr-archive/<job>-<time>/<repo>``, and its missing worktree
  registration for the same path is replaced (``clear_earlier_run``). The
  shared cache is never pruned as a whole. A prepare that stopped part way (no
  ``targets.json`` yet) runs again the same way: the worktrees it made in this
  job directory are removed and made again.
- Pushing is disabled in every cache repository. Worktrees share the commit identity
  from the manifest.
- Trusted instructions are read from the pinned target revision's objects, never
  from a job or MR branch and never from the work tree.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from khrjob import (
    BRANCH,
    MAX_INSTRUCTIONS_BYTES,
    JobError,
    branch_thread,
    change_set_threads,
    deployment_id,
    git,
    git_bytes,
    now_iso,
    read_json,
    reject_filters,
    sha256,
    topic_branch,
    write_json,
)
from khrjob import git_env as khrjob_git_env

# The read-only GitLab client of the intake skill (GET only, no credentials).
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "khr-intake" / "scripts"))
from gitlab_read import GitLabError, ReadOnlyError, ReadOnlyGitLab, Transport

DEFAULT_MANIFEST = "/workspace/agent/khr-manifest.json"
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")
_SHA = re.compile(r"^[0-9a-f]{40}$")
#: GitLab reads one job may make to find its change set (user, projects, the
#: MR, its versions, the bot account's open MRs per job repository).
MR_READ_BUDGET = 64


def _clone_url(manifest: dict[str, Any], repo: dict[str, Any]) -> str:
    if repo.get("cloneUrl"):
        return str(repo["cloneUrl"])
    return f"{manifest['gitlabUrl'].rstrip('/')}/{repo['projectPath']}.git"


def ensure_cache(manifest: dict[str, Any], repo: dict[str, Any]) -> Path:
    cache = Path(manifest.get("cacheRoot", "/workspace/agent/khr-cache")) / repo["name"]
    if not (cache / "HEAD").exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        git(
            cache.parent,
            "clone",
            "--bare",
            "--quiet",
            _clone_url(manifest, repo),
            str(cache),
        )
    git(cache, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
    # An explicit --upload-pack ignores a repository-configured one.
    git(cache, "fetch", "--quiet", "--prune", "--upload-pack=git-upload-pack", "origin")
    # Pushing is impossible from here: unsupported push scheme, nothing pushed by default.
    git(cache, "config", "remote.origin.pushurl", "no-push://disabled")
    git(cache, "config", "push.default", "nothing")
    ident = manifest["identity"]
    git(cache, "config", "user.name", ident["name"])
    git(cache, "config", "user.email", ident["email"])
    return cache


def select_target_branch(cache: Path, policy: str) -> str:
    if policy != "newer-of-main-master":
        if not git(
            cache,
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/remotes/origin/{policy}",
            check=False,
        ):
            raise JobError(f"target branch {policy} does not exist")
        return policy
    present = [
        b
        for b in ("main", "master")
        if git(
            cache,
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/remotes/origin/{b}",
            check=False,
        )
    ]
    if not present:
        raise JobError("neither main nor master exists")
    if len(present) == 1:
        return present[0]
    main, master = (f"refs/remotes/origin/{b}" for b in ("main", "master"))
    if _is_ancestor(cache, master, main):
        return "main"
    if _is_ancestor(cache, main, master):
        return "master"
    # --no-show-signature: a repository's log.showSignature would run gpg.program.
    t_main = int(
        git(
            cache,
            "log",
            "--no-show-signature",
            "--encoding=UTF-8",
            "-1",
            "--format=%ct",
            main,
        )
    )
    t_master = int(
        git(
            cache,
            "log",
            "--no-show-signature",
            "--encoding=UTF-8",
            "-1",
            "--format=%ct",
            master,
        )
    )
    return "master" if t_master > t_main else "main"


def _is_ancestor(repo: Path, a: str, b: str) -> bool:
    return (
        subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", a, b],
            env=khrjob_git_env(),
            check=False,
        ).returncode
        == 0
    )


def pin_base(cache: Path, branch: str, request: dict[str, Any]) -> str:
    ref = f"refs/remotes/origin/{branch}"
    if request.get("mode") == "replay-dry-run" and request.get("note_created_at"):
        sha = git(
            cache,
            "rev-list",
            "-1",
            "--first-parent",
            f"--before={request['note_created_at']}",
            ref,
        )
        if not sha:
            raise JobError(
                f"{branch} has no commit before {request['note_created_at']}"
            )
        return sha
    return git(cache, "rev-parse", ref)


def trusted_instructions(
    cache: Path, base: str, repo_name: str, worktree: Path
) -> list[dict[str, Any]]:
    entries, total = [], 0
    listing = git(cache, "ls-tree", "-r", "-z", base)
    for item in listing.split("\0"):
        if not item:
            continue
        meta, path = item.split("\t", 1)
        if Path(path).name not in {"AGENTS.md", "AGENTS.override.md"}:
            continue
        mode, kind, blob = meta.split()
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise JobError(f"trusted instruction {path} is not a regular file")
        content = git_bytes(cache, "cat-file", "blob", blob)
        total += len(content)
        if total > MAX_INSTRUCTIONS_BYTES:
            raise JobError("trusted instructions exceed 1 MiB")
        entries.append(
            {
                "repository": repo_name,
                "worktree": str(worktree),
                "targetCommit": base,
                "path": path,
                "sha256": sha256(content),
                "instructions": content.decode("utf-8"),
            }
        )
    return entries


def _when(value: Any) -> datetime:
    when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("timestamp without a time zone")
    return when


def _version_head(
    gl: ReadOnlyGitLab, base: str, iid: int, note_created_at: Any
) -> str:
    """The head of the newest MR version created at or before the note (a replay)."""
    try:
        cutoff = _when(note_created_at)
        best: tuple[datetime, str] | None = None
        for v in gl.paged(f"{base}/versions"):
            when, sha = _when(v.get("created_at")), str(v.get("head_commit_sha", ""))
            if when <= cutoff and _SHA.match(sha) and (best is None or when > best[0]):
                best = (when, sha)
    except (TypeError, ValueError) as exc:
        raise JobError(f"MR !{iid} versions are malformed") from exc
    if best is None:
        raise JobError(f"MR !{iid} had no version before the request")
    return best[1]


def _open_at(mr: dict[str, Any], cutoff: datetime) -> bool:
    """Whether an MR was open at ``cutoff``: created by then, not yet merged or closed."""
    try:
        if _when(mr.get("created_at")) > cutoff:
            return False
        for key in ("merged_at", "closed_at"):
            if mr.get(key) and _when(mr[key]) <= cutoff:
                return False
    except (TypeError, ValueError):
        return False  # an MR of unknown age is never continued
    return True


_BRANCH_NOTE = re.compile(r"-note-([0-9]+)-[0-9a-f]{12}$")


def _earlier_branch(branch: Any, note: Any) -> bool:
    """Whether a source-bot branch was made for a request before trigger note ``note``."""
    m = _BRANCH_NOTE.search(branch) if isinstance(branch, str) else None
    return m is not None and _positive(note) and int(m.group(1)) < note


def _positive(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _target_allowed(policy: str, target: str) -> bool:
    """The publisher's target rule: ``newer-of-main-master`` allows main or master."""
    if policy == "newer-of-main-master":
        return target in ("main", "master")
    return target == policy


def _continues(
    mr: dict[str, Any], project_id: int, repo: dict[str, Any], replay: bool
) -> dict[str, Any]:
    """Check an MR of the change set the way the publisher will, and describe it."""
    iid = mr.get("iid")
    source, target = mr.get("source_branch"), mr.get("target_branch")
    if mr.get("source_project_id") != project_id or mr.get(
        "target_project_id"
    ) != project_id:
        raise JobError(f"MR !{iid} comes from another project")
    if not replay and mr.get("state") != "opened":
        raise JobError(f"MR !{iid} is {mr.get('state')}; only an open MR is continued")
    if not replay and mr.get("merge_when_pipeline_succeeds"):
        raise JobError(f"MR !{iid} is set to merge when its pipeline succeeds")
    if (
        not isinstance(source, str)
        or not isinstance(target, str)
        or source == target
        or source in ("main", "master", "HEAD")
    ):
        raise JobError(f"MR !{iid}: its source branch is never continued")
    if not _target_allowed(repo.get("targetBranch", "newer-of-main-master"), target):
        raise JobError(
            f"MR !{iid} targets {target}, which the manifest does not allow for "
            f"{repo['name']}"
        )
    return {"mergeRequestIid": iid, "sourceBranch": source, "targetBranch": target}


def change_set_mrs(
    request: dict[str, Any],
    manifest: dict[str, Any],
    repos: list[dict[str, Any]],
    transport: Transport | None = None,
) -> dict[str, dict[str, Any]]:
    """The existing MRs the job continues, by repository name (module docstring).

    GitLab is read through the gateway (GET only). The publisher checks each MR
    again against its own record of the change set, with more rules (protected
    branches, the MR head at push time), before any write; this only pins the
    bases and refuses early.
    """
    kind, pid, iid = request["kind"], request["project_id"], request["iid"]
    replay = request.get("mode") == "replay-dry-run"
    cutoff: datetime | None = None
    if replay:
        try:
            cutoff = _when(request.get("note_created_at"))
        except (TypeError, ValueError):
            raise JobError("a replayed request has no valid note time") from None
    dep = deployment_id(manifest)
    found: dict[str, dict[str, Any]] = {}
    try:
        gl = ReadOnlyGitLab(str(manifest["gitlabUrl"]), transport=transport)
        gl.set_budget(MR_READ_BUDGET)
        me = gl.get("/api/v4/user")
        if not isinstance(me, dict) or not _positive(me.get("id")):
            raise JobError("the bot account cannot be read")
        ids: dict[str, int] = {}
        for r in repos:
            project = gl.get(
                "/api/v4/projects/" + urllib.parse.quote(r["projectPath"], safe="")
            )
            if (
                not isinstance(project, dict)
                or project.get("path_with_namespace") != r["projectPath"]
                or not _positive(project.get("id"))
            ):
                raise JobError(f"project {r['projectPath']} cannot be read")
            ids[r["name"]] = project["id"]
        by_name = {r["name"]: r for r in repos}
        same_branch = None
        mr: Any = None
        if kind == "mr":
            base = f"/api/v4/projects/{int(pid)}/merge_requests/{int(iid)}"
            mr = gl.get(base)
            if not isinstance(mr, dict) or mr.get("iid") != iid:
                raise JobError(f"MR !{iid} cannot be read")
        # A person's MR is never continued: the request starts a new change set,
        # as an issue request does, and its branch is never touched.
        if mr is not None and (mr.get("author") or {}).get("id") == me["id"]:
            # A replay refuses what live refused then: an MR no longer open.
            if cutoff is not None and not _open_at(mr, cutoff):
                raise JobError(
                    f"MR !{iid} was not open when the request was made; "
                    "only an open MR is continued"
                )
            names = [n for n, q in ids.items() if q == pid]
            if len(names) != 1:
                raise JobError(f"MR !{iid} is not in a repository of this job")
            found[names[0]] = {
                **_continues(mr, pid, by_name[names[0]], replay),
                "head": (
                    _version_head(gl, base, iid, request.get("note_created_at"))
                    if replay
                    else str(mr.get("sha", ""))
                ),
            }
            # Siblings in other repositories share a source-bot branch name only.
            if BRANCH.fullmatch(str(mr.get("source_branch", ""))):
                same_branch = mr["source_branch"]
        # The request's thread, and for an owned MR the thread that made it.
        start = {f"p{pid}:{kind}:{iid}"}
        if found:
            made = branch_thread(mr.get("source_branch"), dep)
            if made is not None:
                start.add(made)
        # Every MR of the bot account links its threads, merged or closed ones
        # too: a merged MR still joins the MRs made on it to its change set. A
        # replay sees only MRs made before the note, for an earlier request.
        params: dict[str, Any] = {"state": "all", "author_id": me["id"]}
        if replay:
            params["created_before"] = request["note_created_at"]
        pool = [
            (name, q, m, branch_thread(m.get("source_branch"), dep))
            for name, q in ids.items()
            for m in gl.paged(f"/api/v4/projects/{q}/merge_requests", params)
            if isinstance(m, dict)
            and (m.get("author") or {}).get("id") == me["id"]
            and _positive(m.get("iid"))
            and (
                cutoff is None
                or _earlier_branch(m.get("source_branch"), request.get("note_id"))
            )
        ]
        threads = change_set_threads(start, [(t, q, m["iid"]) for _, q, m, t in pool])
        for name, q in ids.items():
            if name in found:
                continue
            # Only an open MR is continued: open now, or in a replay open at the note.
            mine = [
                m
                for n, _, m, t in pool
                if n == name
                and (
                    _open_at(m, cutoff)
                    if cutoff is not None
                    else m.get("state") == "opened"
                )
                and (
                    t in threads
                    or (same_branch is not None and m.get("source_branch") == same_branch)
                )
            ]
            if mine:
                m = max(mine, key=lambda m: m["iid"])
                found[name] = {
                    **_continues(m, q, by_name[name], replay),
                    "head": (
                        _version_head(
                            gl,
                            f"/api/v4/projects/{q}/merge_requests/{int(m['iid'])}",
                            m["iid"],
                            request.get("note_created_at"),
                        )
                        if replay
                        else str(m.get("sha", ""))
                    ),
                }
    except (GitLabError, ReadOnlyError) as exc:
        raise JobError(f"the change set cannot be read from GitLab: {exc}") from None
    for c in found.values():
        if not _SHA.match(c["head"]):
            raise JobError(f"MR !{c['mergeRequestIid']} has no head commit")
    return found


def _mr_head_commit(cache: Path, cont: dict[str, Any], replay: bool) -> str:
    """The continued MR's head commit, present in the cache; live: still the branch tip."""
    head, iid = cont["head"], cont["mergeRequestIid"]
    present = git(cache, "cat-file", "-t", head, check=False) == "commit"
    if not present:
        # A replayed version can be older than every branch; GitLab keeps the MR's own ref.
        git(
            cache,
            "fetch",
            "--quiet",
            "--no-tags",
            "--upload-pack=git-upload-pack",
            "origin",
            f"+refs/merge-requests/{iid}/head:refs/khr/mr/{iid}",
            check=False,
        )
        if replay and git(cache, "cat-file", "-t", head, check=False) != "commit":
            # A version from before a rebase is not in the MR's current history;
            # GitLab keeps it, so ask for the commit itself.
            git(
                cache,
                "fetch",
                "--quiet",
                "--no-tags",
                "--upload-pack=git-upload-pack",
                "origin",
                f"+{head}:refs/khr/mr/{iid}-{head[:12]}",
                check=False,
            )
        if git(cache, "cat-file", "-t", head, check=False) != "commit":
            raise JobError(f"MR !{iid} head {head[:12]} is not in the repository")
    if not replay:
        tip = git(
            cache,
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/remotes/origin/{cont['sourceBranch']}",
            check=False,
        )
        if tip != head:
            raise JobError(f"MR !{iid} moved while the job was prepared; ask again")
    return head


def _registrations(cache: Path) -> list[dict[str, str]]:
    """The cache's worktree registrations, from ``git worktree list --porcelain``."""
    out: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    for line in git(cache, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
            continue
        key, _, value = line.partition(" ")
        cur[key] = value
    return out


def clear_earlier_run(
    cache: Path, worktree: Path, local: str, job: str, repo: str
) -> bool:
    """Clear what an earlier run of this job id left in the shared cache.

    A job id runs again after its old directory was moved away. Its worktree
    registration and its job-local branch are still in the cache. A prepare that
    stopped part way (a turn that ended during it) is run again in the same
    directory: its worktrees are there, but ``targets.json`` is not.

    - The branch holds the earlier run's commits. It is never reused or deleted:
      it is kept as ``refs/khr-archive/<job>-<UTC time>/<repo>``, then removed
      from ``refs/heads``. A branch that a worktree at another existing path
      holds is refused (another run of this job id is still there).
    - This job's own worktree path that still exists comes from a prepare that
      stopped part way. ``prepare`` refuses once ``targets.json`` exists, so no
      job work is in it yet: that one worktree is removed and made again.
    - This job's own worktree path, registered but missing, is replaced: the
      return value True asks for ``worktree add -f``, which drops that one
      registration and no other. Never a cache-wide ``worktree prune``: other
      jobs add worktrees to the same cache at the same time.
    """
    regs = _registrations(cache)
    # git records the real path; the job path may run through a symlink.
    paths = {str(worktree), os.path.realpath(worktree)}
    ref = f"refs/heads/{local}"
    sha = git(
        cache, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False
    )
    if sha:
        for r in regs:
            path = r.get("worktree", "")
            if r.get("branch") != ref or not path or not os.path.lexists(path):
                continue
            if path not in paths:
                raise JobError(
                    f"the work branch {local} is checked out at {path}: an earlier "
                    "run of this job is still there; move its job directory away first"
                )
            git(cache, "worktree", "remove", "--force", path)  # this path only
            regs = _registrations(cache)
            break
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive = (
            f"refs/khr-archive/{_SAFE.sub('-', job)}-{stamp}/{_SAFE.sub('-', repo)}"
        )
        git(cache, "update-ref", archive, sha, "")  # create only
        git(cache, "update-ref", "-d", ref, sha)  # only if it still points there
    mine = [r for r in regs if r.get("worktree") in paths]
    return bool(mine) and not os.path.lexists(worktree)


def prepare(
    job_root: Path, manifest_path: Path, transport: Transport | None = None
) -> dict[str, Any]:
    request = read_json(job_root / "request.json")
    manifest = read_json(manifest_path)
    if manifest.get("schema") != 1:
        raise JobError("unsupported manifest schema")
    if (job_root / "targets.json").exists():
        raise JobError("job already prepared (targets.json exists)")
    in_scope = manifest.get("jobRepositories", {}).get(str(request["project_id"]))
    repos = [
        r for r in manifest["repositories"] if in_scope is None or r["name"] in in_scope
    ]
    if not repos:
        raise JobError(
            f"no repositories configured for project {request['project_id']}"
        )
    found = change_set_mrs(request, manifest, repos, transport)
    replay = request.get("mode") == "replay-dry-run"
    job = job_root.name
    # The public branch name: the same in every repository the job changes.
    topic = topic_branch(request, deployment_id(manifest))
    targets, instructions = [], []
    (job_root / "repos").mkdir(exist_ok=True)
    for repo in repos:
        cache = ensure_cache(manifest, repo)
        continues = found.get(repo["name"])
        if continues is not None:
            branch = continues["targetBranch"]
            if not git(
                cache,
                "rev-parse",
                "--verify",
                "--quiet",
                f"refs/remotes/origin/{branch}",
                check=False,
            ):
                raise JobError(f"target branch {branch} does not exist")
        else:
            branch = select_target_branch(
                cache, repo.get("targetBranch", "newer-of-main-master")
            )
        # Trusted instructions always come from the target, never a topic or MR branch.
        pinned = pin_base(cache, branch, request)
        continued = continues is not None
        if continues is not None:
            base = _mr_head_commit(cache, continues, replay)
        else:
            base = pinned
        worktree = job_root / "repos" / repo["name"]
        # The worktree's own branch is job-local, so a second job of the same
        # request never meets a branch another worktree holds. finish_job.py
        # names the bundle's branch ``topic``.
        local = f"khr/{_SAFE.sub('-', job)}/{_SAFE.sub('-', repo['name'])}"
        # Filters run on checkout. Check the cache, then the new worktree itself
        # before any file is written: a conditional include (includeIf gitdir)
        # can switch on a filter only inside the worktree's own git dir.
        reject_filters(cache)
        force = clear_earlier_run(cache, worktree, local, job, repo["name"])
        git(
            cache,
            "worktree",
            "add",
            "--quiet",
            "--no-checkout",
            *(["-f"] if force else []),
            "-b",
            local,
            str(worktree),
            base,
        )
        reject_filters(worktree)
        git(worktree, "reset", "--hard", "--quiet", "--no-recurse-submodules", base)
        entry = {
            "name": repo["name"],
            "projectPath": repo["projectPath"],
            "path": str(worktree),
            "targetBranch": branch,
            "base": base,
            "topicBranch": topic,
            "workBranch": local,
            "continuesChangeSet": continued,
        }
        if continues is not None:
            # The publisher adds this job's commits to the MR's own branch.
            entry["continues"] = {
                k: continues[k] for k in ("mergeRequestIid", "sourceBranch", "head")
            }
        targets.append(entry)
        instructions.extend(
            trusted_instructions(cache, pinned, repo["name"], worktree)
        )
    write_json(
        job_root / "targets.json",
        {
            "job": job,
            "preparedAt": now_iso(),
            "identity": manifest["identity"],
            "repositories": targets,
        },
        0o444,
    )
    write_json(
        job_root / "trusted-instructions.json",
        {
            "provenance": "pinned target revision (never the topic branch)",
            "repositories": instructions,
        },
        0o444,
    )
    for name in (
        "request.json",
        "reference-context.md",
        "issue-discussions.json",
        "mr-discussions.json",
    ):
        if (job_root / name).exists():
            (job_root / name).chmod(0o444)
    inv = inventory(job_root, manifest)
    return {
        "job": job,
        "repositories": [t["name"] for t in targets],
        "dependencies": inv["summary"],
    }


def _deps_modules():
    """The shared pin model lives in the khr-deps skill next to this one (read-only mount)."""
    deps_scripts = Path(__file__).resolve().parents[2] / "khr-deps" / "scripts"
    if str(deps_scripts) not in sys.path:
        sys.path.insert(0, str(deps_scripts))
    import khrdeps
    import pins

    return khrdeps, pins


def inventory(job_root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Write dependency-inventory.json (and pin-request.json when pins are missing).

    Pins come from each repository's declaration at its pinned base. Each reviewed
    pin is re-verified against the shared cache from its bytes; ``ready`` means
    every reviewed pin is present, never that anything was configured, built or
    tested.
    """
    khrdeps, pins = _deps_modules()
    allow = khrdeps.load_allowlist()
    root = khrdeps.deps_root()
    targets = read_json(job_root / "targets.json")["repositories"]
    by_name = {r["name"]: r for r in manifest["repositories"]}
    cache_root = Path(manifest.get("cacheRoot", "/workspace/agent/khr-cache"))
    repos_out, missing, seen = [], [], set()
    for t in targets:
        profile = by_name.get(t["name"], {}).get("dependencies")
        try:
            got = pins.extract(profile, cache_root / t["name"], t["base"], allow)
        except (khrdeps.PinError, ValueError) as exc:
            repos_out.append(
                {
                    "name": t["name"],
                    "status": "infrastructure_error",
                    "reason": str(exc),
                }
            )
            continue
        entries = []
        for p in got["pins"]:
            if p["kind"] == "unavailable":
                entries.append(p)
                continue
            present = khrdeps.pin_present(root, p)
            entries.append({**p, "present": present})
            key = khrdeps.request_key(p)
            if not present and key not in seen:
                seen.add(key)
                missing.append(
                    {
                        k: p[k]
                        for k in ("kind", "url", "ref", "sha512", "sha256")
                        if k in p
                    }
                )
        reviewed = [e for e in entries if e["kind"] != "unavailable"]
        if got["profile"] == "toolchain-only":
            status = "toolchain-only"
        elif any(not e["present"] for e in reviewed):
            status = "missing"
        else:
            status = "ready"
        repos_out.append(
            {
                "name": t["name"],
                "profile": got["profile"],
                "declaration": got.get("declaration"),
                "declarationSha256": got.get("declarationSha256"),
                "status": status,
                "unavailable": sum(1 for e in entries if e["kind"] == "unavailable"),
                "pins": entries,
            }
        )
    summary = {
        s: sum(1 for r in repos_out if r["status"] == s)
        for s in ("ready", "missing", "toolchain-only", "infrastructure_error")
    }
    write_json(
        job_root / "dependency-inventory.json",
        {
            "generatedAt": now_iso(),
            "cacheRoot": str(root),
            "summary": summary,
            "repositories": repos_out,
        },
        0o444 if not missing else 0o644,
    )
    req = job_root / "pin-request.json"
    if missing:
        write_json(req, {"job": job_root.name, "pins": missing})
    elif req.exists():
        req.unlink()
    return {"summary": summary, "missing": len(missing)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--job", required=True)
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument(
        "--inventory-only",
        action="store_true",
        help="recompute dependency-inventory.json after the cache changed",
    )
    args = ap.parse_args(argv)
    try:
        if args.inventory_only:
            job = Path(args.job).resolve()
            if (job / "dependency-inventory.json").exists():
                (job / "dependency-inventory.json").chmod(0o644)
            result = inventory(job, read_json(Path(args.manifest)))
        else:
            result = prepare(Path(args.job).resolve(), Path(args.manifest))
    except JobError as exc:
        print(f"KHR_PREPARE_FAILED: {exc}")
        return 2
    print(f"KHR_PREPARED: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
