"""Verify a khrbotnv publish package and publish it: non-force push, Draft MR, one note.

    python3 publish.py run --package <tar> --sha256 <hex> [--manifest PATH] [--work DIR] [--execute]

One process does everything, so nothing can change between the checks and the
writes. Without ``--execute`` it stops after writing ``verified.json`` and
``plan.json``. ``--execute`` also needs ``KHR_PUBLISH_ENABLED=1`` in the
environment, which only the operator sets at go-live; without it the result is
``verified`` with the reason, and nothing is written.

Verification trusts nothing in the package:

- the tar's SHA-256 matches the announcing message, and it holds only the known
  members (``outcome.json``, ``request.json``, ``note.md``, ``<repo>.bundle``) as
  regular files, within size limits;
- the outcome is ``complete``, with no problems, for a job and change set whose
  names are well formed;
- every changed repository is in the manifest, under the job's project scope, with
  the topic branch name ``prepare_job.py`` derives; the project and the note's
  project are private on GitLab;
- the project is fetched read-only from GitLab. The bundle names exactly the topic
  branch at the outcome's head; the base is on the remote target or topic branch;
  the head descends from the base and, if the topic already exists, from its tip
  (so the push is a fast-forward);
- the commits between base and head are exactly the outcome's, none is a merge, and
  every author and committer is the manifest's identity;
- a note on an MR is allowed only on an MR this publisher created.

Execution, in order: push ``<head>:refs/heads/<topic>`` without force (aborting if
the remote topic moved since verification); reuse the publisher's own open Draft MR
for that branch, or create one; post ``note.md`` plus the MR links once per package.
Every write is recorded in ``publish-log.jsonl`` so a rerun never repeats one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "khr-job-prep" / "scripts")
)

from khrjob import JobError, git_env, now_iso, read_json, write_json

DEFAULT_MANIFEST = "/workspace/agent/khr-manifest.json"
DEFAULT_ROOT = "/workspace/agent/publish"
MAX_TOTAL = 512 * 1024 * 1024
MAX_SMALL = {"outcome.json": 4 << 20, "request.json": 4096, "note.md": 64 << 10}
_BUNDLE = re.compile(r"^[A-Za-z0-9._-]{1,128}\.bundle$")
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")
_JOB = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_BRANCH = re.compile(r"^(?!-)(?!.*\.\.)(?!.*//)[A-Za-z0-9._/-]{1,200}(?<![/.])$")
_CHANGE_SET = re.compile(r"^p[0-9]+:(issue|mr):[0-9]+$")


class PublishError(Exception):
    pass


# --- GitLab REST (credentials are injected by the gateway, never held here) ---

Api = Callable[[str, str, dict[str, Any] | None], Any]


def gitlab_api(base_url: str) -> Api:
    root = base_url.rstrip("/") + "/api/v4"

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(root + path, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as exc:
            raise PublishError(
                f"GitLab {method} {path.split('?')[0]} -> {exc.code}"
            ) from exc
        except urllib.error.URLError as exc:
            raise PublishError(f"GitLab {method} unreachable: {exc.reason}") from exc

    return call


def _project(path_or_id: str | int) -> str:
    return "/projects/" + urllib.parse.quote(str(path_or_id), safe="")


# --- git, always with the hardened job environment -----------------------------


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )
    if check and result.returncode != 0:
        raise PublishError(
            f"git {' '.join(args[:2])} failed: {result.stderr.strip()[:300]}"
        )
    return result


def _remote_heads(cache: Path, url: str, *branches: str) -> dict[str, str]:
    out = _git(
        cache,
        "ls-remote",
        "--upload-pack=git-upload-pack",
        url,
        *[f"refs/heads/{b}" for b in branches],
    ).stdout
    heads = {}
    for line in out.splitlines():
        sha, ref = line.split("\t", 1)
        heads[ref.removeprefix("refs/heads/")] = sha
    return heads


def _is_ancestor(cache: Path, a: str, b: str) -> bool:
    return _git(cache, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def _clone_url(manifest: dict[str, Any], repo: dict[str, Any]) -> str:
    if repo.get("cloneUrl"):
        return str(repo["cloneUrl"])
    return f"{manifest['gitlabUrl'].rstrip('/')}/{repo['projectPath']}.git"


def _cache(root: Path, name: str) -> Path:
    cache = root / "cache" / f"{name}.git"
    if not (cache / "HEAD").exists():
        cache.mkdir(parents=True, exist_ok=True)
        _git(cache, "init", "--quiet", "--bare")
    return cache


# --- package ---------------------------------------------------------------------


def extract(package: Path, expected_sha: str, dest: Path) -> dict[str, Path]:
    data = package.read_bytes()
    if len(data) > MAX_TOTAL:
        raise PublishError("package is too large")
    if hashlib.sha256(data).hexdigest() != expected_sha.lower():
        raise PublishError("package SHA-256 does not match the message")
    dest.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}
    with tarfile.open(package, mode="r:") as tar:
        for m in tar.getmembers():
            if not m.isreg():
                raise PublishError(f"package member {m.name!r} is not a regular file")
            if m.name not in MAX_SMALL and not _BUNDLE.match(m.name):
                raise PublishError(f"unexpected package member {m.name!r}")
            if m.name in files:
                raise PublishError(f"duplicate package member {m.name!r}")
            if m.size > MAX_SMALL.get(m.name, MAX_TOTAL):
                raise PublishError(f"package member {m.name} is too large")
            src = tar.extractfile(m)
            assert src is not None
            out = dest / m.name
            out.write_bytes(src.read())
            files[m.name] = out
    missing = set(MAX_SMALL) - set(files)
    if missing:
        raise PublishError(f"package is missing {sorted(missing)}")
    return files


# --- log -------------------------------------------------------------------------


def _log_path(root: Path) -> Path:
    return root / "publish-log.jsonl"


def read_log(root: Path) -> list[dict[str, Any]]:
    path = _log_path(root)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_log(root: Path, entry: dict[str, Any]) -> None:
    with _log_path(root).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({**entry, "at": now_iso()}, sort_keys=True) + "\n")


# --- verify ----------------------------------------------------------------------


def verify(
    package: Path,
    expected_sha: str,
    manifest: dict[str, Any],
    work: Path,
    root: Path,
    api: Api,
) -> dict[str, Any]:
    if manifest.get("schema") != 1:
        raise PublishError("unsupported manifest schema")
    files = extract(package, expected_sha, work / "package")
    outcome = read_json(files["outcome.json"])
    request = read_json(files["request.json"])
    if set(request) != {"project_id", "kind", "iid"}:
        raise PublishError("request.json must hold exactly project_id, kind, iid")
    kind, pid, iid = request["kind"], request["project_id"], request["iid"]
    if kind not in ("issue", "mr") or not all(
        isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in (pid, iid)
    ):
        raise PublishError("request.json has an invalid note target")
    job = outcome.get("job", "")
    if not isinstance(job, str) or not _JOB.match(job):
        raise PublishError("outcome job name is malformed")
    if outcome.get("status") != "complete" or outcome.get("incidents"):
        raise PublishError(
            f"outcome status {outcome.get('status')!r} is not publishable"
        )
    change_set = outcome.get("changeSet", "")
    if not isinstance(change_set, str) or not _CHANGE_SET.match(change_set):
        raise PublishError("outcome change set is malformed")
    # An MR follow-up continues the change set of the issue that created the MR.
    if kind == "issue" and change_set != f"p{pid}:issue:{iid}":
        raise PublishError("outcome change set does not match the note target")
    title = outcome.get("draftTitle", "")
    if not (
        isinstance(title, str) and title.startswith("Draft: ") and len(title) <= 255
    ):
        raise PublishError("outcome Draft MR title is malformed")
    scope = manifest.get("jobRepositories", {}).get(str(pid))
    if scope is None:
        raise PublishError(f"project {pid} is not in the manifest's job scope")
    by_name = {r["name"]: r for r in manifest["repositories"]}
    note_project = api("GET", _project(pid), None)
    if note_project.get("visibility") != "private" or note_project.get("id") != pid:
        raise PublishError(f"project {pid} is not a private project")
    log = read_log(root)
    if kind == "mr" and not any(
        e.get("kind") == "mr" and e.get("projectId") == pid and e.get("iid") == iid
        for e in log
    ):
        raise PublishError(
            f"MR !{iid} in project {pid} was not created by this publisher"
        )
    identity = (manifest["identity"]["name"], manifest["identity"]["email"])
    changed = [r for r in outcome.get("repositories", []) if r.get("changed")]
    if not changed:
        raise PublishError("outcome has no changed repository")
    bundles = {n for n in files if n.endswith(".bundle")}
    if bundles != {f"{r['name']}.bundle" for r in changed}:
        raise PublishError("package bundles do not match the changed repositories")
    repos = []
    for r in changed:
        name = r["name"]
        conf = by_name.get(name)
        if (
            conf is None
            or name not in scope
            or conf["projectPath"] != r.get("projectPath")
        ):
            raise PublishError(
                f"repository {name!r} is not in the manifest for project {pid}"
            )
        if r.get("problems"):
            raise PublishError(f"{name} has finish-step problems")
        base, head = r.get("base", ""), r.get("head", "")
        if not (_SHA.match(base) and _SHA.match(head)) or base == head:
            raise PublishError(f"{name} base/head are malformed")
        topic = f"khr/{_SAFE.sub('-', job)}/{_SAFE.sub('-', name)}"
        target = r.get("targetBranch", "")
        if (
            r.get("topicBranch") != topic
            or not isinstance(target, str)
            or not _BRANCH.match(target)
        ):
            raise PublishError(f"{name} topic or target branch is malformed")
        project = api("GET", _project(conf["projectPath"]), None)
        if (
            project.get("visibility") != "private"
            or project.get("path_with_namespace") != conf["projectPath"]
        ):
            raise PublishError(f"{conf['projectPath']} is not a private project")
        url = _clone_url(manifest, conf)
        cache = _cache(root, name)
        remote = _remote_heads(cache, url, target, topic)
        if target not in remote:
            raise PublishError(f"{name}: target branch {target} is not on the remote")
        specs = [f"+refs/heads/{target}:refs/khr/remote/target"]
        if topic in remote:
            specs.append(f"+refs/heads/{topic}:refs/khr/remote/topic")
        _git(
            cache,
            "fetch",
            "--quiet",
            "--no-tags",
            "--upload-pack=git-upload-pack",
            url,
            *specs,
        )
        bundle = files[f"{name}.bundle"]
        _git(cache, "bundle", "verify", "--quiet", str(bundle))
        heads = _git(cache, "bundle", "list-heads", str(bundle)).stdout.split("\n")
        if [h for h in heads if h] != [f"{head} refs/heads/{topic}"]:
            raise PublishError(
                f"{name}: bundle must name exactly {topic} at the outcome head"
            )
        _git(
            cache,
            "fetch",
            "--quiet",
            "--no-tags",
            "--upload-pack=git-upload-pack",
            str(bundle),
            f"+refs/heads/{topic}:refs/khr/bundle/head",
        )
        if _git(cache, "rev-parse", "refs/khr/bundle/head").stdout.strip() != head:
            raise PublishError(f"{name}: bundle head differs from the outcome")
        on_remote = _is_ancestor(cache, base, "refs/khr/remote/target") or (
            topic in remote and _is_ancestor(cache, base, "refs/khr/remote/topic")
        )
        if not on_remote:
            raise PublishError(
                f"{name}: base {base[:12]} is not on the remote target or topic"
            )
        if not _is_ancestor(cache, base, head):
            raise PublishError(f"{name}: head does not descend from the base")
        if topic in remote and not _is_ancestor(cache, remote[topic], head):
            raise PublishError(
                f"{name}: remote {topic} has commits the package lacks (not a fast-forward)"
            )
        log_lines = _git(
            cache,
            "log",
            "--no-show-signature",
            "--encoding=UTF-8",
            "--format=%H%x00%P%x00%an%x00%ae%x00%cn%x00%ce",
            f"{base}..{head}",
        ).stdout.splitlines()
        shas = []
        for line in log_lines:
            sha, parents, an, ae, cn, ce = line.split("\0")
            if " " in parents:
                raise PublishError(f"{name}: commit {sha[:12]} is a merge")
            if (an, ae) != identity or (cn, ce) != identity:
                raise PublishError(
                    f"{name}: commit {sha[:12]} is not by the configured identity"
                )
            shas.append(sha)
        if shas != [c.get("sha") for c in r.get("commits", [])]:
            raise PublishError(f"{name}: commits differ from the outcome")
        repos.append(
            {
                "repository": name,
                "projectId": project["id"],
                "projectPath": conf["projectPath"],
                "url": url,
                "base": base,
                "head": head,
                "topicBranch": topic,
                "targetBranch": target,
                "remoteTopic": remote.get(topic),
                "commits": len(shas),
            }
        )
    verified = {
        "schema": 1,
        "packageSha256": expected_sha.lower(),
        "job": job,
        "changeSet": outcome["changeSet"],
        "draftTitle": title,
        "note": {"projectId": pid, "kind": kind, "iid": iid},
        "repositories": repos,
        "verifiedAt": now_iso(),
    }
    write_json(work / "verified.json", verified)
    return verified


def plan(verified: dict[str, Any], note_body: str, work: Path) -> dict[str, Any]:
    p = {
        "schema": 1,
        "packageSha256": verified["packageSha256"],
        "pushes": [
            {
                k: r[k]
                for k in (
                    "repository",
                    "projectId",
                    "url",
                    "head",
                    "topicBranch",
                    "remoteTopic",
                )
            }
            for r in verified["repositories"]
        ],
        "mergeRequests": [
            {
                "repository": r["repository"],
                "projectId": r["projectId"],
                "sourceBranch": r["topicBranch"],
                "targetBranch": r["targetBranch"],
                "title": verified["draftTitle"],
            }
            for r in verified["repositories"]
        ],
        "note": {**verified["note"], "body": note_body},
    }
    write_json(work / "plan.json", p)
    return p


# --- execute (operator-enabled only) ---------------------------------------------


def execute(p: dict[str, Any], root: Path, api: Api) -> dict[str, Any]:
    if os.environ.get("KHR_PUBLISH_ENABLED") != "1":
        raise PublishError(
            "publishing is not enabled on this install (KHR_PUBLISH_ENABLED)"
        )
    sha = p["packageSha256"]
    for push in p["pushes"]:
        cache = _cache(root, push["repository"])
        now = _remote_heads(cache, push["url"], push["topicBranch"]).get(
            push["topicBranch"]
        )
        if now == push["head"]:
            continue
        if now != push["remoteTopic"]:
            raise PublishError(
                f"{push['repository']}: remote topic moved since verification"
            )
        _git(
            cache,
            "push",
            "--porcelain",
            "--no-verify",
            "--receive-pack=git-receive-pack",
            push["url"],
            f"{push['head']}:refs/heads/{push['topicBranch']}",
        )
        append_log(
            root,
            {
                "kind": "push",
                "packageSha256": sha,
                **{k: push[k] for k in ("projectId", "topicBranch", "head")},
            },
        )
    me = api("GET", "/user", None)["id"]
    links = []
    for mr in p["mergeRequests"]:
        q = urllib.parse.urlencode(
            {
                "source_branch": mr["sourceBranch"],
                "target_branch": mr["targetBranch"],
                "state": "opened",
            }
        )
        found = api("GET", f"{_project(mr['projectId'])}/merge_requests?{q}", None)
        if any(m.get("author", {}).get("id") != me for m in found):
            raise PublishError(
                f"an MR from {mr['sourceBranch']} exists that this publisher does not own"
            )
        if found:
            m = found[0]
            if not m.get("draft"):
                raise PublishError(
                    f"MR !{m['iid']} is no longer a draft; not updating it"
                )
        else:
            m = api(
                "POST",
                f"{_project(mr['projectId'])}/merge_requests",
                {
                    "source_branch": mr["sourceBranch"],
                    "target_branch": mr["targetBranch"],
                    "title": mr["title"],
                    "remove_source_branch": False,
                    "squash": False,
                },
            )
            append_log(
                root,
                {
                    "kind": "mr",
                    "packageSha256": sha,
                    "projectId": mr["projectId"],
                    "iid": m["iid"],
                    "sourceBranch": mr["sourceBranch"],
                    "webUrl": m["web_url"],
                },
            )
        links.append(
            {"repository": mr["repository"], "iid": m["iid"], "webUrl": m["web_url"]}
        )
    note = p["note"]
    noted = any(
        e.get("kind") == "note" and e.get("packageSha256") == sha
        for e in read_log(root)
    )
    if not noted:
        body = (
            note["body"].rstrip()
            + "\n\n**Draft merge requests:**\n"
            + "".join(f"- {link['webUrl']}\n" for link in links)
        )
        coll = "issues" if note["kind"] == "issue" else "merge_requests"
        api(
            "POST",
            f"{_project(note['projectId'])}/{coll}/{note['iid']}/notes",
            {"body": body},
        )
        append_log(
            root,
            {
                "kind": "note",
                "packageSha256": sha,
                "projectId": note["projectId"],
                "target": f"{note['kind']}:{note['iid']}",
            },
        )
    return {"mergeRequests": links, "noted": True}


# --- CLI -------------------------------------------------------------------------


def run(args: argparse.Namespace, api: Api | None = None) -> dict[str, Any]:
    manifest = read_json(Path(args.manifest))
    root = Path(manifest.get("publishRoot", DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
        raise PublishError("--sha256 must be 64 hex digits")
    work = Path(args.work) if args.work else root / "jobs" / args.sha256.lower()[:16]
    api = api or gitlab_api(manifest["gitlabUrl"])
    verified = verify(Path(args.package), args.sha256, manifest, work, root, api)
    p = plan(verified, (work / "package" / "note.md").read_text(encoding="utf-8"), work)
    summary: dict[str, Any] = {
        "job": verified["job"],
        "packageSha256": verified["packageSha256"],
        "repositories": [
            {
                "projectPath": r["projectPath"],
                "topicBranch": r["topicBranch"],
                "commits": r["commits"],
            }
            for r in verified["repositories"]
        ],
    }
    if not args.execute:
        return {**summary, "status": "verified", "published": False}
    if os.environ.get("KHR_PUBLISH_ENABLED") != "1":
        return {
            **summary,
            "status": "verified",
            "published": False,
            "reason": "publishing is not enabled on this install",
        }
    return {
        **summary,
        "status": "published",
        "published": True,
        **execute(p, root, api),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--package", required=True)
    r.add_argument("--sha256", required=True)
    r.add_argument("--manifest", default=DEFAULT_MANIFEST)
    r.add_argument("--work")
    r.add_argument("--execute", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = run(args)
    except (
        PublishError,
        JobError,
        OSError,
        KeyError,
        ValueError,
        tarfile.TarError,
    ) as exc:
        print(
            "KHR_PUBLISH=" + json.dumps({"status": "refused", "error": str(exc)[:500]})
        )
        return 2
    print("KHR_PUBLISH=" + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
