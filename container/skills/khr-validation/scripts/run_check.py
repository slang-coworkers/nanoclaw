"""Run one setup or validation command and record objective evidence for a khr job.

    python3 run_check.py --job <JOB_ROOT> --kind setup|validation --name <stable-name> \\
        --repository <WORKTREE> [--resource build|gpu] [--gpu-layer-path DIR] [--profile ID] \\
        [--test-framework gtest|ctest|deqp --expect-test NAME ...] [--timeout SECONDS] -- <command...>

Each run gets a ``checkId`` and its own log, and appends one record to
``<JOB_ROOT>/.khr-validation/checks.jsonl``. It prints ``KHR_CHECK_RESULT={...}``.
The finish step treats these records as authoritative.

Classification:

- exit 0 is ``passed``; a non-zero exit is ``failed``, unless the output shows a
  setup or tool or network problem, which is ``infrastructure_error``;
- the time limit gives ``timeout``;
- gtest/ctest/deqp: zero tests is ``not_run``; all skipped (deqp: NotSupported)
  is ``skipped``; an expected test that did not pass is ``failed``, or
  ``skipped`` when deqp reports it NotSupported.
- deqp-vk exits 0 even when cases fail: its "Test run totals" are authoritative,
  and any failed, crashed or timed-out case is ``failed``. A run interrupted
  before its totals (a crash) is ``failed``, never ``not_run``.

``--resource build`` takes the shared build lease, one heavy build at a time,
and sets ``KHR_BUILD_JOBS`` and ``CMAKE_BUILD_PARALLEL_LEVEL``.

``--resource gpu`` takes the GPU lease, one GPU check at a time across every KHR
coworker. The lock is ``/workspace/shared/.khr-gpu.lock``, which all of them
mount, and the check fails closed without it. The command runs under exactly
the probed GPU profile (``gpu_profile.py``): the NVIDIA ICD only, no implicit
layers, headless, a hash-verified loader, and explicit layers only from
``--gpu-layer-path`` inside the job. Without a probe it is an
``infrastructure_error``. The record carries the GPU identity.

Lease time doesn't count against the timeout. A leased check can't start
another leased check (that could deadlock the two leases). Each command runs in
its own process group, and the whole group is stopped before a lease is
released.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Self

sys.path.insert(0, str(Path(__file__).resolve().parent))

INFRA_PATTERNS = [
    r"ModuleNotFoundError",
    r"ImportError",
    r"command not found",
    r"No such file or directory: '[^']*(python|node|npm|cmake|ninja)",
    r"Could not resolve host",
    r"Temporary failure in name resolution",
    r"Network is unreachable",
    r"Connection refused",
    r"npm ERR! code E(NOTCACHED|AI_AGAIN|CONNREFUSED)",
    r"Could NOT find",
]
DEFAULT_BUILD_JOBS = int(os.environ.get("KHR_BUILD_JOBS_DEFAULT", "6"))
DEFAULT_GPU_LEASE = "/workspace/shared/.khr-gpu.lock"
LEASE_HELD = "KHR_LEASE_HELD"
# deqp-vk per-case verdicts (tcu::TestResult) and how a check counts them.
DEQP_PASS = {"Pass", "QualityWarning", "CompatibilityWarning", "Waiver"}
DEQP_SKIP = {"NotSupported"}
DEQP_FAIL = {"Fail", "Crash", "Timeout", "InternalError", "ResourceError"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def classify(code: int | None, output: str, timed_out: bool) -> tuple[str, str | None]:
    if timed_out:
        return "timeout", "timeout"
    if code == 0:
        return "passed", None
    if any(re.search(p, output) for p in INFRA_PATTERNS):
        return "infrastructure_error", "setup"
    return "failed", "validation"


def deqp_cases(output: str) -> dict[str, str | None]:
    """Case name -> verdict; ``None`` when a case started but never got one."""
    cases: dict[str, str | None] = {}
    for m in re.finditer(
        r"^Test case '([^']+)'\.\.\s*\n(?:\s+(\w+)\b)?", output, re.MULTILINE
    ):
        cases[m.group(1)] = m.group(2) if m.group(2) else None
    return cases


def _deqp_counts(output: str) -> dict[str, int]:
    def total(label: str) -> tuple[int, int] | None:
        m = re.search(rf"^\s*{label}:\s+(\d+)/(\d+)", output, re.MULTILINE)
        return (int(m.group(1)), int(m.group(2))) if m else None

    cases = deqp_cases(output)
    passed, failed, ns = total("Passed"), total("Failed"), total("Not supported")
    complete = (
        passed is not None
        and failed is not None
        and ns is not None
        and passed[1] == failed[1] == ns[1]
        and passed[0] + failed[0] + ns[0] <= passed[1]
    )
    if complete:  # a complete summary is authoritative (no double counting)
        return {
            "run": passed[1],
            "passed": passed[0],
            "skipped": ns[0],
            "failed": failed[0],
            "interrupted": 0,
        }
    verdicts = list(cases.values())
    return {
        "run": len(verdicts),
        "passed": sum(v in DEQP_PASS for v in verdicts),
        "skipped": sum(v in DEQP_SKIP for v in verdicts),
        "failed": sum(v in DEQP_FAIL for v in verdicts),
        # No complete summary but cases started: the run was cut short.
        "interrupted": int(bool(verdicts)),
    }


def test_counts(framework: str | None, output: str) -> dict[str, int] | None:
    if framework == "deqp":
        return _deqp_counts(output)
    if framework == "gtest":
        ran = re.search(
            r"\[=+\] (\d+) tests? from \d+ test (?:suites?|cases?) ran", output
        )
        passed = re.search(r"\[  PASSED  \] (\d+) tests?", output)
        skipped = re.search(r"\[  SKIPPED \] (\d+) tests?", output)
        return {
            "run": int(ran.group(1)) if ran else 0,
            "passed": int(passed.group(1)) if passed else 0,
            "skipped": int(skipped.group(1)) if skipped else 0,
        }
    if framework == "ctest":
        m = re.search(r"(\d+)% tests passed, (\d+) tests failed out of (\d+)", output)
        # Only real skips count: "Not Run" is CTest's word for a test that
        # couldn't start (a missing executable), which is a failure.
        skipped = len(
            re.findall(
                r"^\s*\d+/\d+ Test\s+#\d+: \S+ \.+\s*\*\*\*Skipped",
                output,
                re.MULTILINE,
            )
        )
        if not m:
            return {"run": 0, "passed": 0, "skipped": skipped, "failed": 0}
        total, failed = int(m.group(3)), int(m.group(2))
        return {
            "run": total,
            "passed": total - failed - skipped,
            "skipped": skipped,
            "failed": failed,
        }
    return None


def apply_test_rules(
    result: str,
    counts: dict[str, int] | None,
    expected: list[str],
    output: str,
    framework: str | None = None,
) -> tuple[str, str | None]:
    if counts is None:
        return result, None
    if counts.get("failed"):
        return "failed", "test-failures"
    if counts.get("interrupted"):
        return "failed", "interrupted"
    if counts["run"] == 0 and result == "failed":
        return "failed", "no-tests-ran"  # it exited non-zero before any test (a crash)
    if counts["run"] == 0:
        return "not_run", "no-tests"
    if counts["skipped"] >= counts["run"]:
        return "skipped", "all-skipped"
    if framework == "deqp":
        cases = deqp_cases(output)
        unsupported = False
        for name in expected:
            verdict = cases.get(name)
            if verdict in DEQP_SKIP:
                unsupported = True
            elif verdict not in DEQP_PASS:
                return "failed", "expected-test-not-passed"
        return ("skipped", "expected-not-supported") if unsupported else (result, None)
    passed_names = set(
        re.findall(r"^\[\s+OK \]\s+(\S+)", output, re.MULTILINE)
    )  # gtest
    passed_names |= set(re.findall(r"Test\s+#\d+: (\S+) \.+\s+Passed", output))  # ctest
    for name in expected:
        if name not in passed_names:  # exact names, never a prefix or suffix
            return "failed", "expected-test-not-passed"
    return result, None


class Lease:
    """An exclusive ``flock`` on ``path``. ``readonly`` locks an existing file."""

    def __init__(self, path: Path, readonly: bool = False):
        self.path = path
        self.readonly = readonly
        self.fh = None

    def __enter__(self) -> float:
        return self.acquire()

    def acquire(self, cancel: _Cancellation | None = None) -> float:
        """Take the lock; with ``cancel``, give up (return ``-1``) once cancelled."""
        if self.readonly:
            self.fh = self.path.open("r")  # flock works on a read-only descriptor
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.fh = self.path.open("a+")
        start = time.monotonic()
        while True:
            try:
                fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return time.monotonic() - start
            except BlockingIOError:
                if cancel is not None and cancel.pending is not None:
                    self.fh.close()
                    self.fh = None
                    return -1.0
                time.sleep(0.2)

    def __exit__(self, *exc: object) -> None:
        if self.fh:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
            self.fh.close()


BuildLease = Lease  # kept for callers of the old name


class _Interrupted(KeyboardInterrupt):
    """A cancelled check (TERM/HUP/INT to the wrapper), raised after cleanup."""


class _Cancellation:
    """Cancellation for one invocation of ``run()``.

    While the wrapper owns a command, its TERM/HUP/INT handlers only record the
    signal; nothing is raised asynchronously. The wait loop checks for it at
    each poll, the command's group is then stopped and reaped (cleanup has no
    cancellation point), and only after that, with the lease released and the
    record written, is it raised. The handlers are installed and restored around
    ``run()``, so importing callers are covered too, and nothing carries over to
    the next invocation.
    """

    SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)

    def __init__(self) -> None:
        self.pending: int | None = None
        self._old: dict = {}

    def _record(self, signum, _frame) -> None:
        if self.pending is None:
            self.pending = signum

    def __enter__(self) -> Self:
        old = {
            sig: signal.getsignal(sig) for sig in self.SIGNALS
        }  # before changing any
        try:
            for sig in self.SIGNALS:
                signal.signal(sig, self._record)
        except BaseException:
            for sig, handler in old.items():
                signal.signal(sig, handler)
            raise
        self._old = old
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        for sig, old in self._old.items():
            signal.signal(sig, old)
        self._old.clear()
        # A signal recorded while the handlers were being restored would
        # otherwise be lost: deliver it now, unless something else is raising.
        if exc_type is None and self.pending is not None:
            raise _Interrupted(self.pending)


def _exit_code(info) -> int:
    if info.si_code == os.CLD_EXITED:
        return info.si_status
    return -info.si_status


def _peek_exit(proc: subprocess.Popen):
    """The leader's exit status without reaping it, so its PGID can't be reused."""
    try:
        return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError:
        return None


def _wait_exit(
    proc: subprocess.Popen, timeout: float, cancel: _Cancellation
) -> tuple[int | None, str | None]:
    """Wait for the leader, leaving it unreaped. Returns (code, None), or
    (None, "timeout"), or (None, "cancelled") when a signal was recorded."""
    deadline = time.monotonic() + timeout
    while True:
        if cancel.pending is not None:  # the only cancellation point
            return None, "cancelled"
        info = _peek_exit(proc)
        if info is not None:
            return _exit_code(info), None
        if time.monotonic() >= deadline:
            return None, "timeout"
        time.sleep(0.05)


def _members(pgid: int) -> list[int]:
    """Live processes in group ``pgid`` other than its leader (Linux /proc)."""
    out = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == pgid:
            continue
        try:
            stat = (entry / "stat").read_text()
        except OSError:
            continue
        fields = stat[stat.rindex(")") + 2 :].split()
        if fields and fields[0] != "Z" and int(fields[2]) == pgid:
            out.append(int(entry.name))
    return out


def _group_done(proc: subprocess.Popen, linux: bool) -> bool:
    if _peek_exit(proc) is None:
        return False
    if linux:
        return not _members(proc.pid)
    try:  # no /proc: the leader is unreaped, so the probe is about this group
        os.killpg(proc.pid, 0)
    except (ProcessLookupError, PermissionError):
        return True  # macOS: EPERM when only the exited leader remains
    return False


def _stop_group(proc: subprocess.Popen, grace: float = 10.0) -> None:
    """Stop every process in the command's group, then reap the leader.

    The leader stays unreaped until the end, so its PGID can't be reused by an
    unrelated process while the group is being signalled.
    """
    linux = Path("/proc/self/stat").exists()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            break
        except PermissionError:
            if _group_done(proc, linux):
                break
            raise
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline and not _group_done(proc, linux):
            time.sleep(0.05)
        if _group_done(proc, linux):
            break
    proc.wait()


def _execute(
    command: list[str],
    repo: Path,
    env: dict,
    log,
    timeout: int,
    stop_descendants: bool,
    cancel: _Cancellation,
) -> tuple[int | None, str | None]:
    """Run ``command`` in its own session. Returns (exit code, None | "timeout" |
    "cancelled"). The command's group is always stopped before this returns,
    except that a successful setup/build command may leave a service running."""
    try:
        proc = subprocess.Popen(
            command,
            cwd=repo,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        log.write(f"command not found: {exc}\n")
        return 127, None
    code, stopped = None, "cancelled"  # if anything unexpected escapes, clean up fully
    try:
        code, stopped = _wait_exit(proc, timeout, cancel)
    finally:
        # No cancellation point here: the handlers only record.
        if stopped or code != 0 or stop_descendants:
            _stop_group(proc)
        else:
            proc.wait()
    return code, stopped


def ensure_lock(lock: Path) -> None:
    """Create the shared GPU lock if this coworker may write there; never replace it."""
    if lock.parent.is_dir() and os.access(lock.parent, os.W_OK):
        fd = os.open(lock, os.O_CREAT | os.O_WRONLY, 0o644)  # no O_TRUNC: same inode
        os.close(fd)


def _gpu_setup(args, job: Path, env: dict) -> tuple[dict, dict, Lease]:
    import gpu_profile

    for a in args.command:
        if a.startswith("--deqp-vk-library-path"):
            raise gpu_profile.GpuError(
                "--deqp-vk-library-path is not allowed: the GPU profile pins the loader"
            )
    layer = None
    if args.gpu_layer_path:
        layer = Path(args.gpu_layer_path).resolve()
        if not layer.is_dir() or not layer.is_relative_to(job):
            raise gpu_profile.GpuError(
                "--gpu-layer-path must be a directory inside the job"
            )
    env = gpu_profile.env_for(job, env, layer_path=str(layer) if layer else None)
    ident = gpu_profile.load_identity(job)
    gpu = {
        "devices": [d.get("deviceName") for d in ident.get("devices", [])],
        "driver": [d.get("driver") for d in ident.get("devices", [])],
        "loader": ident.get("loaderVersion"),
        "loaderPath": ident.get("loader", {}).get("path"),
        "loaderSha256": ident.get("loader", {}).get("sha256"),
        "layerPath": str(layer) if layer else None,
    }
    lock = Path(os.environ.get("KHR_GPU_LEASE", DEFAULT_GPU_LEASE))
    if not lock.is_file():
        ensure_lock(lock)
    if not lock.is_file():
        raise gpu_profile.GpuError(
            f"no shared GPU lock at {lock}; khr-deps (the orchestrator) creates it, or the operator: touch {lock}"
        )
    return env, gpu, Lease(lock, readonly=True)


#: Held (shared) by every run of this wrapper in a job, from before a lease wait
#: to the record. khr-intake's stalled-job watchdog probes it without blocking:
#: a held lock means the job is busy (a silent build, a lease wait), not stalled.
ACTIVITY_LOCK = "activity.lock"


def run(args: argparse.Namespace) -> dict:
    """Run one check while holding the job's activity lock (``ACTIVITY_LOCK``)."""
    job = Path(args.job).resolve()
    if not job.is_dir():
        return _run(args)
    evidence = job / ".khr-validation"
    evidence.mkdir(exist_ok=True)
    fd = os.open(
        evidence / ACTIVITY_LOCK,
        os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
        0o600,
    )
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        return _run(args)
    finally:
        os.close(fd)  # releases the lock


def _run(args: argparse.Namespace) -> dict:
    job = Path(args.job).resolve()
    repo = Path(args.repository).resolve()
    if not repo.is_dir() or job not in repo.parents:
        raise SystemExit("--repository must be a worktree inside the job")
    evidence = job / ".khr-validation"
    (evidence / "outputs").mkdir(parents=True, exist_ok=True)
    check_id = uuid.uuid4().hex[:16]
    log_path = evidence / "outputs" / f"{check_id}.log"
    env = dict(os.environ)
    waited = 0.0
    lease = None
    gpu = None
    if args.resource and os.environ.get(LEASE_HELD):
        return _record(
            args,
            repo,
            evidence,
            check_id,
            log_path,
            "infrastructure_error",
            "nested-lease",
            f"a {args.resource} check can't run inside a {os.environ[LEASE_HELD]} check; run them separately",
        )
    if args.resource == "gpu":
        import gpu_profile

        try:
            env, gpu, lease = _gpu_setup(args, job, env)
        except gpu_profile.GpuError as exc:
            return _record(
                args,
                repo,
                evidence,
                check_id,
                log_path,
                "infrastructure_error",
                "gpu-profile",
                str(exc),
            )
    if args.resource == "build":
        env["KHR_BUILD_JOBS"] = env["CMAKE_BUILD_PARALLEL_LEVEL"] = str(
            DEFAULT_BUILD_JOBS
        )
        lease = Lease(
            Path(
                os.environ.get(
                    "KHR_BUILD_LEASE", str(job.parent.parent / ".khr-build.lock")
                )
            )
        )
    if args.resource:
        env[LEASE_HELD] = args.resource
    if threading.current_thread() is not threading.main_thread():
        return _record(
            args,
            repo,
            evidence,
            check_id,
            log_path,
            "infrastructure_error",
            "not-main-thread",
            "run_check must run on the main thread: only there can it hold off cancellation safely",
        )
    if not (hasattr(os, "waitid") and hasattr(os, "WNOWAIT")):
        return _record(
            args,
            repo,
            evidence,
            check_id,
            log_path,
            "infrastructure_error",
            "unsupported-platform",
            "this platform has no waitid(WNOWAIT); run_check needs it to stop a command's group safely",
        )
    started = _now()
    t0 = time.monotonic()
    code, stopped = None, None
    with _Cancellation() as cancel:
        try:
            if lease:
                waited = lease.acquire(cancel)
            if waited >= 0 and cancel.pending is None:
                with log_path.open("w", encoding="utf-8") as log:
                    code, stopped = _execute(
                        args.command,
                        repo,
                        env,
                        log,
                        args.timeout,
                        stop_descendants=args.resource == "gpu",
                        cancel=cancel,
                    )
            else:
                stopped = "cancelled"
                log_path.write_text(
                    "cancelled before the command started\n", encoding="utf-8"
                )
        finally:
            # Reached only after _execute has stopped the command's group.
            if lease and waited >= 0:
                lease.__exit__(None, None, None)
        if stopped == "cancelled":
            record = _base(args, repo, check_id, log_path) | {
                "gpu": gpu,
                "startedAt": started,
                "durationSeconds": round(time.monotonic() - t0, 2),
                "leaseWaitSeconds": round(max(waited, 0.0), 2),
                "exitCode": code,
                "result": "not_run",
                "failureKind": "cancelled",
                "testCounts": None,
            }
            _append(evidence, record)
            raise _Interrupted(cancel.pending or signal.SIGTERM)
        timed_out = stopped == "timeout"
        output = log_path.read_text(encoding="utf-8", errors="replace")
        result, kind = classify(code, output, timed_out)
        counts = test_counts(args.test_framework, output)
        if result in {"passed", "failed"}:
            result, test_kind = apply_test_rules(
                result, counts, args.expect_test, output, args.test_framework
            )
            kind = test_kind or kind
        record = _base(args, repo, check_id, log_path) | {
            "gpu": gpu,
            "startedAt": started,
            "durationSeconds": round(time.monotonic() - t0 - waited, 2),
            "leaseWaitSeconds": round(waited, 2),
            "exitCode": code,
            "result": result,
            "failureKind": kind,
            "testCounts": counts,
        }
        _append(evidence, record)
        if cancel.pending is not None:
            # The command finished (its real result is on record) but the wrapper
            # was cancelled meanwhile: stop the caller too, after cleanup.
            raise _Interrupted(cancel.pending)
        return record


def _base(args, repo: Path, check_id: str, log_path: Path) -> dict:
    return {
        "schema": 1,
        "checkId": check_id,
        "kind": args.kind,
        "name": args.name,
        "repository": str(repo),
        "command": args.command,
        "resource": args.resource,
        "profile": args.profile,
        "log": str(log_path),
    }


def _append(evidence: Path, record: dict) -> None:
    with (evidence / "checks.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def _record(args, repo, evidence, check_id, log_path, result, kind, message) -> dict:
    """A check that never started (no GPU profile, a nested lease): still on the record."""
    log_path.write_text(message + "\n", encoding="utf-8")
    record = _base(args, repo, check_id, log_path) | {
        "gpu": None,
        "startedAt": _now(),
        "durationSeconds": 0.0,
        "leaseWaitSeconds": 0.0,
        "exitCode": None,
        "result": result,
        "failureKind": kind,
        "testCounts": None,
    }
    _append(evidence, record)
    return record


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        print("usage: run_check.py [options] -- <command...>")
        return 2
    split = argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--kind", required=True, choices=["setup", "validation"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--repository", required=True)
    ap.add_argument("--resource", choices=["build", "gpu"])
    ap.add_argument(
        "--gpu-layer-path",
        help="explicit Vulkan layers for a GPU check (inside the job)",
    )
    ap.add_argument("--profile")
    ap.add_argument("--test-framework", choices=["gtest", "ctest", "deqp"])
    ap.add_argument("--expect-test", action="append", default=[])
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args(argv[:split])
    args.command = argv[split + 1 :]
    if not args.command:
        print("no command given after --")
        return 2
    if args.gpu_layer_path and args.resource != "gpu":
        print("--gpu-layer-path needs --resource gpu")
        return 2
    if re.search(r"-(final|fixed|retry\d*|attempt\d*)$", args.name):
        print(
            "--name must be stable across retries (no final/fixed/retry/attempt suffix)"
        )
        return 2
    try:
        record = run(args)  # installs and restores its own cancellation handlers
    except _Interrupted:
        print(
            "KHR_CHECK_RESULT="
            + json.dumps(
                {"name": args.name, "result": "not_run", "failureKind": "cancelled"}
            )
        )
        return 130
    print(
        "KHR_CHECK_RESULT="
        + json.dumps(
            {
                k: record[k]
                for k in ("checkId", "name", "result", "exitCode", "failureKind")
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
