#!/usr/bin/env python3
"""Emit NanoClaw coworker-fleet metrics as InfluxDB line protocol on stdout.

Run by telegraf's inputs.exec. Every data source is opened READ-ONLY:
SQLite uses `file:...?mode=ro` + `PRAGMA query_only`, logs are read with 'rb'.
Nothing here ever writes to the nanoclaw prod data directory.

Failures are contained: any section that throws is skipped and counted in
nanoclaw_collector.errors, so telegraf keeps getting the sections that work.
"""

from __future__ import annotations

import glob
import json
import os
import re
import socket
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timezone

NC = os.environ.get("NANOCLAW_DIR", "/home/ubuntu/slang-coworkers-prod/nanoclaw")
DB = os.path.join(NC, "data", "v2.db")
LOG = os.path.join(NC, "logs", "nanoclaw.log")
ERRLOG = os.path.join(NC, "logs", "nanoclaw.error.log")
FUNNEL = os.path.join(NC, "reports", "funnel.json")
SESSIONS_DIR = os.path.join(NC, "data", "v2-sessions")
BREAKER = os.path.join(NC, "data", "circuit-breaker.json")
PIDFILE = os.path.join(NC, "data", "nanoclaw.pid")

WINDOW_MS = 300_000          # 5m rolling window for hook_events
STALE_SEC = 3600             # running container silent this long = stale
CEILING_SEC = 10800          # container absolute ceiling (container-runner.ts)
CEILING_WARN_SEC = 1800      # warn once within this much of the ceiling
APPROVAL_WINDOW_H = 24
TOP_TOOLS = 25
MAX_LOG_SCAN = 8 * 1024 * 1024   # cap a single incremental log read

# Cost feed: the dashboard's /api/sessions is backed by sessionCostCache, which
# refreshes unconditionally every 60s (dashboard/server.ts) -- unlike the
# ccusage-backed endpoints, it is never stale without a browser open. period=1d
# = cost accrued so far TODAY, priced from the transcript JSONL (Claude + Codex).
DASH_URL = "http://127.0.0.1:3737"
COST_TOP_SESSIONS = 100      # per-session cardinality cap; overflow is emitted, never silent

# Failed turns. A turn that ends on a model error (for example a 429 "Model capacity reached") is acked
# 'failed' in its session's outbound.db processing_ack, and the runner sends the user the notice in
# container/agent-runner/src/formatter.ts. A failure writes the outbound.db, so a session whose file is
# older than the window cannot hold one, and only recently written files are opened.
TURN_FAIL_WINDOW_S = 3600
FAILURE_NOTICE = "couldn't answer"

# The issue supervisor (container/skills/supervise-issues): a tick saves supervisor-state.json `_meta`
# (`savedAt`) as its last step; the hourly gate writes .supervise-gate/last-run.json on every run.
SUPERVISOR_DIR = os.path.join(NC, "groups", os.environ.get("NANOCLAW_SUPERVISOR_FOLDER", "main"))

_errors = []
_out = []


# ---------- line protocol ----------

def _esc_tag(s):
    return (str(s).replace("\\", "\\\\").replace(" ", "\\ ")
            .replace(",", "\\,").replace("=", "\\="))


def emit(measurement, fields, tags=None):
    """Append one line-protocol point. Ints get the 'i' suffix."""
    if not fields:
        return
    line = _esc_tag(measurement)
    for k, v in sorted((tags or {}).items()):
        if v is None or v == "":
            continue
        line += f",{_esc_tag(k)}={_esc_tag(v)}"
    parts = []
    for k, v in sorted(fields.items()):
        if v is None:
            continue
        if isinstance(v, bool):
            parts.append(f"{_esc_tag(k)}={'true' if v else 'false'}")
        elif isinstance(v, int):
            parts.append(f"{_esc_tag(k)}={v:d}i")  # trailing i = influx integer type
        elif isinstance(v, float):
            parts.append(f"{_esc_tag(k)}={v:g}")
        else:
            _sv = str(v).replace('"', '\\"')
            parts.append(f'{_esc_tag(k)}="{_sv}"')
    if parts:
        _out.append(line + " " + ",".join(parts))


# ---------- incremental log state ----------

def _state_path():
    for d in ("/var/lib/telegraf", "/tmp"):
        if os.path.isdir(d) and os.access(d, os.W_OK):
            return os.path.join(d, "nanoclaw-metrics-state.json")
    return "/tmp/nanoclaw-metrics-state.json"


def load_state():
    try:
        with open(_state_path()) as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001 - a collector must never crash the metrics pipeline
        return {}


def save_state(st):
    try:
        p = _state_path()
        tmp = p + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(st, fh)
        os.replace(tmp, p)
    except Exception as exc:  # noqa: BLE001 - a collector must never crash the metrics pipeline
        _errors.append(f"state:{exc}")


def read_new_bytes(path, state, key):
    """Return bytes appended to `path` since the last run (handles rotation)."""
    size = os.path.getsize(path)
    prev = state.get(key, None)
    if prev is None or prev > size:      # first run, or file rotated/truncated
        state[key] = size
        return b""
    if prev == size:
        return b""
    start = prev
    if size - prev > MAX_LOG_SCAN:       # huge gap: only scan the tail
        start = size - MAX_LOG_SCAN
    with open(path, "rb") as fh:
        fh.seek(start)
        data = fh.read(size - start)
    state[key] = size
    return data


# ---------- helpers ----------

def parse_iso(s):
    if not s:
        return None
    try:
        t = str(s).replace("Z", "+00:00")
        dt = datetime.fromisoformat(t)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:  # noqa: BLE001 - a collector must never crash the metrics pipeline
        return None


OPEN_WEIGHTS_MARKERS = ("glm", "kimi", "deepseek", "moonshot", "zai-org")


def effective_provider(group_provider, config_provider):
    """The provider a group's sessions run on, in the host's own order (src/providers/provider-name.ts):
    agent_groups.agent_provider, then container_configs.provider, then 'claude'. A per-session pin is not
    a group property, so it is not shown here. Reading only container_configs labelled every group that was
    moved with `ncl groups update --agent-provider` as 'claude'.
    """
    return (group_provider or config_provider or "claude").lower()


def model_tier(model, weights=None):
    """Coarse model tier for the per-coworker wire-mix panel.

    Collapses an alias ('opus'/'sonnet'/'haiku') or a full model id
    (e.g. 'claude-sonnet-5-...', 'bedrock/anthropic.claude-opus-...') to a
    single tier so coworkers group cleanly, while the raw model id is emitted
    as its own tag for the detail column. An UNSET model means the group
    inherits the host/provider default rather than an explicit tier, so it is
    labelled 'default' -- never guessed. Asserting a tier the config does not
    state would be exactly the kind of plausible-but-wrong value this
    collector is written to avoid.
    """
    if not model:
        # weights=open is stated in the config: the model policy picks an open-weights model for every role.
        return "open-default" if str(weights or "").lower() == "open" else "default"
    m = str(model).lower()
    if "opus" in m:
        return "opus"
    if "sonnet" in m:
        return "sonnet"
    if "haiku" in m:
        return "haiku"
    if any(k in m for k in OPEN_WEIGHTS_MARKERS):
        return "open"
    return "other"


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            return 1
    except Exception:  # noqa: BLE001 - a collector must never crash the metrics pipeline
        return 0


def connect_ro():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5.0)
    con.execute("PRAGMA query_only = 1")
    return con


# ---------- collectors ----------

def collect_db(now_ms):
    con = connect_ro()
    cur = con.cursor()
    try:
        groups = {}   # gid -> (name, coworker_type, folder)
        group_provider = {}   # gid -> agent_groups.agent_provider (first in the host's provider order)
        try:
            rows = cur.execute("SELECT id, name, coworker_type, folder, agent_provider FROM agent_groups").fetchall()
        except Exception:  # noqa: BLE001 - an older schema has no agent_provider column
            rows = [r + (None,) for r in cur.execute("SELECT id, name, coworker_type, folder FROM agent_groups").fetchall()]
        for gid, name, ctype, folder, gprov in rows:
            groups[gid] = (name or gid, ctype or "unknown", folder or "")
            group_provider[gid] = gprov or ""

        # --- per-group provider/model tier (wire-mix) ---
        # container_configs is the source of truth for a coworker's model
        # tier: `ncl groups config update --model` writes here, it is
        # materialized to groups/<folder>/container.json, and the agent-runner
        # passes it to the SDK as the query model. Read read-only from the same
        # v2.db connection. Wrapped on its own so a schema surprise degrades to
        # "no model tag" instead of taking down every db metric below.
        cfgs = {}   # gid -> (provider, model, weights)
        try:
            try:
                rows = cur.execute("SELECT agent_group_id, provider, model, weights FROM container_configs").fetchall()
            except Exception:  # noqa: BLE001 - an older schema has no weights column
                rows = [r + (None,) for r in cur.execute(
                    "SELECT agent_group_id, provider, model FROM container_configs").fetchall()]
            for gid, provider, model, weights in rows:
                cfgs[gid] = (provider or "", model or "", weights or "")
        except Exception as exc:  # noqa: BLE001 - degrade, never crash the pipeline
            _errors.append(f"cfgs:{exc}")

        # --- sessions, per group and fleet-wide ---
        now = time.time()
        per = {}
        fleet = {"sessions_running": 0, "sessions_active": 0,
                 "sessions_total": 0, "stale_running": 0}
        max_silence = 0.0
        near_ceiling = 0
        for gid, status, cstatus, last_active in cur.execute(
                "SELECT agent_group_id, status, container_status, last_active "
                "FROM sessions"):
            d = per.setdefault(gid, {"running": 0, "active": 0,
                                     "total": 0, "stale": 0})
            d["total"] += 1
            fleet["sessions_total"] += 1
            if status == "active":
                d["active"] += 1
                fleet["sessions_active"] += 1
            if cstatus == "running":
                d["running"] += 1
                fleet["sessions_running"] += 1
                ts = parse_iso(last_active)
                if ts is not None:
                    silence = now - ts
                    max_silence = max(max_silence, silence)
                    if silence > STALE_SEC:
                        d["stale"] += 1
                        fleet["stale_running"] += 1
                    if silence > CEILING_SEC - CEILING_WARN_SEC:
                        near_ceiling += 1
        fleet["max_silence_sec"] = int(max_silence)
        # Running sessions whose last_active is older than
        # CEILING_SEC - CEILING_WARN_SEC.
        #
        # NAMED FOR WHAT IT MEASURES, which is SILENCE, not container age. On
        # prod max_silence_sec reads ~59800s against a 10800s container ceiling,
        # so sessions.last_active plainly does not track the container heartbeat
        # that container-runner.ts kills on. Calling this "near_ceiling" would
        # assert a relationship to that kill that the data does not support.
        # It is still a useful signal on its own terms: a running session nobody
        # has heard from in over two and a half hours.
        fleet["silent_beyond_warn"] = int(near_ceiling)
        # Collector heartbeat. Every other panel on the dashboard is only as
        # trustworthy as this number: if the collector stops, InfluxDB simply
        # stops gaining points and `last()` keeps serving the final value
        # forever -- which is how a dead metric reads as a healthy one. A panel
        # of `now() - heartbeat_unixtime` is the watchdog for the whole board.
        fleet["heartbeat_unixtime"] = int(now)

        # --- hook_events in the rolling window (idx_he_ts) ---
        since = now_ms - WINDOW_MS
        ev_total = 0
        for event, n in cur.execute(
                "SELECT event, COUNT(*) FROM hook_events WHERE timestamp > ? "
                "GROUP BY event", (since,)):
            emit("nanoclaw_hook_event", {"count": n}, {"event": event or "unknown"})
            ev_total += n
        fleet["hook_events"] = ev_total

        for tool, n in cur.execute(
                "SELECT tool, COUNT(*) FROM hook_events WHERE timestamp > ? "
                "AND tool IS NOT NULL GROUP BY tool ORDER BY 2 DESC LIMIT ?",
                (since, TOP_TOOLS)):
            emit("nanoclaw_tool", {"calls": n}, {"tool": tool})

        by_folder, fail_by_folder = {}, {}
        for folder, n in cur.execute(
                "SELECT group_folder, COUNT(*) FROM hook_events "
                "WHERE timestamp > ? GROUP BY group_folder", (since,)):
            by_folder[folder or ""] = n
        for folder, n in cur.execute(
                "SELECT group_folder, COUNT(*) FROM hook_events "
                "WHERE timestamp > ? AND event = 'PostToolUseFailure' "
                "GROUP BY group_folder", (since,)):
            fail_by_folder[folder or ""] = n
        fleet["tool_failures"] = sum(fail_by_folder.values())

        tier_agg = {}   # tier -> {"events", "coworkers", "running"}
        for gid, d in per.items():
            name, ctype, folder = groups.get(gid, (gid, "unknown", ""))
            cfg_provider, model, weights = cfgs.get(gid, ("", "", ""))
            provider = effective_provider(group_provider.get(gid), cfg_provider)
            tier = model_tier(model, weights)
            ev = by_folder.get(folder, 0)
            # provider/model/tier tags feed the wire-mix panels. emit() drops
            # empty tag values, so an unset model simply omits the model tag;
            # provider follows the host's order (effective_provider) and tier
            # is always a groupable label ('open-default' or 'default' when the model is unset).
            emit("nanoclaw_group",
                 {"running": d["running"], "active": d["active"],
                  "total": d["total"], "stale": d["stale"],
                  "events": ev,
                  "tool_failures": fail_by_folder.get(folder, 0)},
                 {"group": name, "coworker_type": ctype,
                  "provider": provider, "model": model,
                  "tier": tier, "weights": weights})
            a = tier_agg.setdefault(tier, {"events": 0, "coworkers": 0,
                                           "running": 0})
            a["events"] += ev
            a["coworkers"] += 1
            a["running"] += d["running"]

        # Per-tier rollup for the wire-mix share panels. Pre-aggregated here
        # (not via an InfluxQL subquery) so the panel is the same trivial
        # `last() ... GROUP BY "tier"` idiom as every other bargauge, and so
        # the arithmetic is done where all the inputs are already in hand.
        # `events` is the same 5m rolling hook-event count the fleet uses as
        # its activity proxy -- a stand-in for turns, not billed cost.
        for tier, a in tier_agg.items():
            emit("nanoclaw_tier",
                 {"events": a["events"], "coworkers": a["coworkers"],
                  "running": a["running"]},
                 {"tier": tier})

        fleet["groups_total"] = len(groups)
        emit("nanoclaw_fleet", fleet)

        # --- approvals ---
        cutoff = datetime.fromtimestamp(
            now - APPROVAL_WINDOW_H * 3600, timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        appr = {}
        for decision, n in cur.execute(
                "SELECT decision, COUNT(*) FROM approval_decisions "
                "WHERE decided_at > ? GROUP BY decision", (cutoff,)):
            appr[(decision or "unknown").lower()] = n
        appr_total = {}
        for decision, n in cur.execute(
                "SELECT decision, COUNT(*) FROM approval_decisions GROUP BY decision"):
            appr_total[(decision or "unknown").lower() + "_all"] = n
        merged = dict(appr)
        merged.update(appr_total)
        merged["window_hours"] = APPROVAL_WINDOW_H
        emit("nanoclaw_approvals", merged)

        for reason, n in cur.execute(
                "SELECT reason_code, COUNT(*) FROM approval_decisions "
                "GROUP BY reason_code ORDER BY 2 DESC LIMIT 15"):
            emit("nanoclaw_approval_reason", {"count": n},
                 {"reason": reason or "unknown"})

        for mode, n in cur.execute(
                "SELECT mode, COUNT(*) FROM approval_decisions GROUP BY mode"):
            emit("nanoclaw_approval_mode", {"count": n}, {"mode": mode or "unknown"})

        # --- queues / backlog ---
        def count(tbl, where="1"):
            try:
                return cur.execute(f"SELECT COUNT(*) FROM [{tbl}] WHERE {where}").fetchone()[0]
            except Exception:  # noqa: BLE001 - a collector must never crash the metrics pipeline
                return None
        emit("nanoclaw_queue", {
            # A released park keeps its row until the PR closes (migration 951),
            # so the gauge counts only the PRs still waiting for CI.
            "pending_reviewable_prs": count("pending_reviewable_prs", "released_at IS NULL"),
            "pending_questions": count("pending_questions"),
            "pending_approvals": count("pending_approvals"),
            "pr_session_mappings": count("pr_session_mappings"),
            "unregistered_senders": count("unregistered_senders"),
            "a2a_session_sources": count("a2a_session_sources"),
        })
    finally:
        con.close()


def collect_logs(state):
    # webhook routing outcomes, counted incrementally from the tail
    data = read_new_bytes(LOG, state, "nanoclaw_log_off")
    if data:
        text = data.decode("utf-8", "replace")
        emit("nanoclaw_webhook", {
            "delivered_agent_group": text.count("delivered to agent group"),
            "delivered_pr_mapping": text.count("delivered via PR mapping"),
            "dropped_no_mapping": text.count("no mapping"),
            "forwarded_foreign": text.count("forwarded to foreign owner"),
            "delivered_peer": text.count("delivered to peer"),
            "duplicate": text.count("duplicate delivery"),
            "bytes": len(data),
        })
    else:
        emit("nanoclaw_webhook", {"delivered_agent_group": 0,
                                  "delivered_pr_mapping": 0,
                                  "dropped_no_mapping": 0,
                                  "forwarded_foreign": 0,
                                  "delivered_peer": 0,
                                  "duplicate": 0, "bytes": 0})

    data = read_new_bytes(ERRLOG, state, "nanoclaw_errlog_off")
    text = data.decode("utf-8", "replace") if data else ""
    emit("nanoclaw_errors", {
        "warn": text.count("WARN"),
        "error": text.count("ERROR"),
        "bytes": len(data),
    })


def collect_funnel():
    st = os.stat(FUNNEL)
    with open(FUNNEL) as fh:
        d = json.load(fh)
    fields = {"age_sec": int(time.time() - st.st_mtime)}

    def _num(x):
        """A number we can store, or None.

        FLOATS COUNT. They did not used to, and that silently dropped
        issuePartition.winRate the moment it stopped being a whole number:
        the last point written was 2026-08-03T13:09Z with value 0, and every
        dashboard kept rendering that stale 0 as the current win rate for the
        following week. bool is excluded deliberately -- in Python
        isinstance(True, int) is True, and a flag stored as 1 is not a metric.
        """
        if isinstance(x, bool):
            return None
        return x if isinstance(x, (int, float)) else None

    for k, v in d.items():
        if isinstance(v, bool):
            continue
        n = _num(v)
        if n is not None:
            fields[k] = n
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                n2 = _num(v2)
                if n2 is not None:
                    fields[f"{k}_{k2}"] = n2
        elif isinstance(v, list):
            fields[k + "_count"] = len(v)
    emit("nanoclaw_funnel", fields)


def collect_health():
    emit("nanoclaw_health", {
        "webhook_port": port_open(3841),
        "dashboard_port": port_open(3737),
        "influx_port": port_open(8086),
        "db_bytes": os.path.getsize(DB),
    })


# ---------- host health: the 2026-09-26 outage signals ----------
#
# Every field here is a leading indicator of the incident in
# reports/prod-outage-2026-09-26-postmortem.html. None was measured before:
#   sweep_tick_ms      synchronous work per 60 s sweep (19 s during the stall, 1-3 s healthy)
#   spawns / wake_failed   0 spawns + rising wake failures = the event loop is frozen
#   quarantined        #1733 fired: a system action that killed the host was parked
#   stale_restarts     containers respawned because their composed CLAUDE.md changed (a deploy side effect)
#   host_up_n          1/0 integer twin of the boolean host_up (alerts must use host_up_n, see collect_host)
#   host_restart / host_uptime_s   the crash loop showed as a pid that never got old
#   breaker_attempt    data/circuit-breaker.json: attempt 1 is written at EVERY start and removed on clean shutdown,
#                      and the count only carries over when the previous start was < 1 h ago. So 1 = normal;
#                      2 = ONE unclean exit (a SIGKILL'd restart also leaves 2, and it stays 2 while the healthy
#                      host runs on); >= 3 = repeated unclean starts within the hour = a crash loop.
#   inbox_*            webhook_inbox rows by state; parked > 0 = a GitHub delivery needs an operator
#   mailbox_bytes_*    session DB growth (2.6 GB in one session was the root cause)
# The log-derived counters are per collector run (60 s); the rest are gauges.

_SWEEP_RE = None


def _sweep_re():
    global _SWEEP_RE
    if _SWEEP_RE is None:
        import re
        _SWEEP_RE = re.compile(r'Sweep tick.*?sessions=(\d+).*?fullPasses=(\d+).*?quietSkips=(\d+).*?ms=(\d+)')
    return _SWEEP_RE


def _host_pid():
    """PID of the host process: the pidfile it writes at startup, verified live."""
    try:
        with open(PIDFILE) as fh:
            pid = int(fh.read().strip())
        # /proc, not kill(2): the collector runs as `telegraf`, and kill(pid, 0) on ubuntu's
        # process is EPERM — which read as "host down" on the first prod run (2026-09-28).
        return pid if os.path.isdir(f"/proc/{pid}") else None
    except Exception:  # noqa: BLE001 - absent pidfile = host down or restarting
        return None


def _pid_uptime_s(pid):
    with open("/proc/uptime") as fh:
        up = float(fh.read().split()[0])
    with open(f"/proc/{pid}/stat") as fh:
        fields = fh.read().rsplit(")", 1)[1].split()
    start_ticks = int(fields[19])  # field 22 (starttime), 0-based after comm
    hz = os.sysconf(os.sysconf_names.get("SC_CLK_TCK", 2))
    return max(0, int(up - start_ticks / hz))


def _mailbox_sizes():
    total = 0; biggest = 0; biggest_name = ""; over_500mb = 0; files = 0
    with os.scandir(SESSIONS_DIR) as groups:
        for g in groups:
            if not g.is_dir(follow_symlinks=False):
                continue
            try:
                sessions = os.scandir(g.path)
            except OSError:
                continue
            with sessions:
                for sdir in sessions:
                    if not sdir.is_dir(follow_symlinks=False):
                        continue
                    for name in ("inbound.db", "outbound.db"):
                        try:
                            sz = os.stat(os.path.join(sdir.path, name)).st_size
                        except OSError:
                            continue
                        files += 1; total += sz
                        if sz > 500 * 1024 * 1024:
                            over_500mb += 1
                        if sz > biggest:
                            biggest = sz; biggest_name = f"{sdir.name}/{name}"
    return total, biggest, biggest_name, over_500mb, files


def collect_host(state):
    fields = {}
    # -- host process liveness / restarts
    pid = _host_pid()
    # host_up is a BOOLEAN field (the shard's type is fixed; InfluxDB rejects a type change), and
    # Grafana's alerting expressions cannot reduce or threshold a boolean: every rule on it sat in
    # NoData and could never fire (found 2026-10-16). host_up_n is the same fact as an integer 1/0;
    # alerts and panels read host_up_n. host_up stays for anything that still queries it.
    fields["host_up"] = pid is not None
    fields["host_up_n"] = 1 if pid is not None else 0
    # host_crash_loop_uptime_s is the crash-loop rule's uptime input and is written on EVERY run: the rule
    # combines it with the breaker attempt, and one absent input turns a Grafana math expression into NoData.
    # 0 = no live process. A live pid whose age cannot be read counts as old (1200 = outside the rule's
    # "young" window): unknown uptime is not evidence of a restart, and the down branch does not need it.
    # host_uptime_s keeps its meaning for the dashboard: present only when the age was read.
    fields["host_crash_loop_uptime_s"] = 0
    if pid is not None:
        fields["host_crash_loop_uptime_s"] = 1200
        try:
            fields["host_uptime_s"] = _pid_uptime_s(pid)
            fields["host_crash_loop_uptime_s"] = fields["host_uptime_s"]
        except Exception as exc:  # noqa: BLE001 - /proc shape; the gauge is just absent this run
            _errors.append(f"host.uptime:{exc}")
        prev = state.get("host_pid")
        restarted = prev is not None and prev != pid
        fields["host_restart"] = 1 if restarted else 0
        if restarted:
            state["host_restarts_total"] = int(state.get("host_restarts_total", 0)) + 1
        state["host_pid"] = pid
    else:
        fields["host_restart"] = 0
    fields["host_restarts_total"] = int(state.get("host_restarts_total", 0))
    # -- circuit breaker: the file exists only during a crash loop
    try:
        with open(BREAKER) as fh:
            fields["breaker_attempt"] = int(json.load(fh).get("attempt", 0))
    except Exception:  # noqa: BLE001 - no file = no crash loop
        fields["breaker_attempt"] = 0
    # -- log-derived counters for this run (the main/error log offsets are advanced by collect_logs, so
    #    keep our own offsets: same file, separate keys).
    # The host log is ANSI-coloured (`\x1b[35msessions\x1b[39m=2676`): strip escapes before matching
    # key=value pairs, or the sweep regex never matches (first prod run, 2026-09-28).
    import re
    ansi = re.compile(r"\x1b\[[0-9;]*m")
    main = ansi.sub("", read_new_bytes(LOG, state, "host_log_off").decode("utf-8", "replace"))
    err = ansi.sub("", read_new_bytes(ERRLOG, state, "host_errlog_off").decode("utf-8", "replace"))
    ticks = _sweep_re().findall(main)
    if ticks:
        sessions, full, quiet, ms = ticks[-1]
        fields.update({"sweep_tick_ms": int(ms), "sweep_full_passes": int(full),
                       "sweep_quiet_skips": int(quiet), "sweep_sessions": int(sessions),
                       "sweep_tick_ms_max": max(int(t[3]) for t in ticks), "sweep_ticks": len(ticks)})
    else:
        fields["sweep_ticks"] = 0
    fields["spawns"] = main.count("Spawning session")
    fields["wakes"] = main.count("Waking container for due")
    fields["inbox_replays"] = main.count("webhook-inbox: replaying delivery")
    fields["wake_failed"] = err.count("wakeContainer failed")
    fields["quarantined"] = err.count("System action quarantined")
    fields["stale_restarts"] = err.count("CLAUDE.md stale")
    fields["inbox_parked_events"] = err.count("webhook-inbox: delivery parked")
    fields["fatal"] = err.count("FATAL")
    fields["heap_oom"] = err.count("heap out of memory")
    # Gateway-driven stops (a lease declared unavailable kills running sessions) and the
    # tolerated health-probe misses that precede one (#1801). 2026-09-28..30: 435 false
    # stops from single slow probes went unnoticed — neither signal was collected.
    fields["gateway_stops"] = err.count("Gateway session became unavailable") + err.count("Gateway unavailable; stopping active sessions")
    fields["gateway_probe_misses"] = err.count("OneCLI health probe failed; tolerating")
    # -- webhook inbox states (central DB, read-only)
    try:
        con = connect_ro()
        rows = con.execute(
            "SELECT status, CASE WHEN status='failed' AND next_attempt_at IS NULL THEN 1 ELSE 0 END AS parked, COUNT(*) "
            "FROM webhook_inbox GROUP BY 1, 2").fetchall()
        con.close()
        inbox = {"inbox_pending": 0, "inbox_done": 0, "inbox_failed": 0, "inbox_parked": 0}
        for status, parked, n in rows:
            inbox[f"inbox_{status}"] = inbox.get(f"inbox_{status}", 0) + n
            if parked:
                inbox["inbox_parked"] += n
        fields.update(inbox)
    except Exception as exc:  # noqa: BLE001 - table appears with migration 945
        _errors.append(f"host.inbox:{exc}")
    # -- mailbox growth (disk only after #1731-#1735, but it is still the root cause's fuel)
    try:
        total, biggest, biggest_name, over_500mb, files = _mailbox_sizes()
        fields.update({"mailbox_bytes_total": total, "mailbox_bytes_max": biggest,
                       "mailbox_files": files, "mailbox_over_500mb": over_500mb})
        emit("nanoclaw_host_mailbox", {"bytes": biggest}, {"session_db": biggest_name or "none"})
    except Exception as exc:  # noqa: BLE001
        _errors.append(f"host.mailbox:{exc}")
    emit("nanoclaw_host", fields)


def cost_points(d):
    """Turn one `/api/sessions?period=1d` answer into `nanoclaw_cost` points, as (fields, tags) pairs.

    Pure, so the split can be tested. Each session's `cost` is `claudeUsd + codexUsd + openUsd`:
    Claude models, GPT (the codex critic), and open-weights models (GLM, Kimi, DeepSeek). A dashboard
    older than the open-weights split sends no `openUsd`, which reads as 0.
    Points:
      scope=fleet                     -> whole-fleet usd today + active sessions
      scope=group   group=<name>      -> one point per coworker (zero-cost skipped)
      scope=session session=<id>      -> one point per costing session, top-N by usd
    A coworker or session that spent $0 today emits no point ("no data" is not "spent zero"), and
    when more sessions cost money than the cardinality cap allows, the overflow COUNT is emitted.
    """
    sessions = d.get("sessions", []) or []
    fleet = {"usd": 0.0, "claude": 0.0, "codex": 0.0, "open": 0.0}
    active = 0
    per = {}          # folder -> {"name", "usd", "claude", "codex", "open", "sessions"}
    costed = []       # (usd, claude, codex, open, session_id, name, folder)
    for s in sessions:
        usd = float(s.get("cost") or 0)
        claude = float(s.get("claudeUsd") or 0)
        codex = float(s.get("codexUsd") or 0)
        opn = float(s.get("openUsd") or 0)
        folder = s.get("group_folder") or ""
        name = s.get("group_name") or folder or "unknown"
        if (s.get("container_status") or "") == "running":
            active += 1
        for k, v in (("usd", usd), ("claude", claude), ("codex", codex), ("open", opn)):
            fleet[k] += v
        g = per.setdefault(folder, {"name": name, "usd": 0.0, "claude": 0.0, "codex": 0.0, "open": 0.0, "sessions": 0})
        for k, v in (("usd", usd), ("claude", claude), ("codex", codex), ("open", opn)):
            g[k] += v
        g["sessions"] += 1
        if usd > 0:
            costed.append((usd, claude, codex, opn, s.get("session_id") or "", name, folder))

    def money(usd, claude, codex, opn):
        return {"usd": round(usd, 6), "claude_usd": round(claude, 6), "codex_usd": round(codex, 6),
                "open_usd": round(opn, 6)}

    points = [(dict(money(fleet["usd"], fleet["claude"], fleet["codex"], fleet["open"]),
                    active_sessions=active, sessions_total=len(sessions)), {"scope": "fleet"})]
    for folder, g in per.items():
        if g["usd"] <= 0:      # a coworker that spent nothing today emits nothing
            continue
        points.append((dict(money(g["usd"], g["claude"], g["codex"], g["open"]), sessions=g["sessions"]),
                       {"scope": "group", "group": g["name"], "folder": folder}))
    costed.sort(reverse=True)
    for usd, claude, codex, opn, sid, name, folder in costed[:COST_TOP_SESSIONS]:
        points.append((money(usd, claude, codex, opn),
                       {"scope": "session", "session": sid, "group": name, "folder": folder}))
    overflow = len(costed) - COST_TOP_SESSIONS
    if overflow > 0:
        # never silently truncate: how many costing sessions we could not emit
        points.append(({"dropped_sessions": overflow}, {"scope": "session_overflow"}))
    return points


def collect_cost():
    """Fleet / per-coworker / per-session USD accrued TODAY, from the dashboard's /api/sessions?period=1d
    (the always-fresh 60s sessionCostCache). See cost_points for the split and the honesty rules."""
    req = urllib.request.Request(DASH_URL + "/api/sessions?period=1d")
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.load(resp)
    if d.get("costUnavailable"):
        _errors.append("cost:costUnavailable")
        return
    for fields, tags in cost_points(d):
        emit("nanoclaw_cost", fields, tags)


def collect_codex():
    """Codex tool availability across LIVE sessions (the 2026-09-25..28 blind spot).

    A session is live when its `.heartbeat` was touched in the last 3 minutes.
    Each runner publishes its startup probe of the codex MCP child as
    `session_state.codex_child` in outbound.db (JSON {ok, version, detail});
    a live session without the row runs a runner older than that change.
    Emits nanoclaw_codex: live, ok, missing, unknown (+ the codex version mix).
    """
    live = ok = missing = unknown = 0
    versions = {}
    cutoff = time.time() - 180
    for hb in glob.glob(os.path.join(NC, "data", "v2-sessions", "*", "sess-*", ".heartbeat")):
        try:
            if os.path.getmtime(hb) < cutoff:
                continue
        except OSError:
            continue
        live += 1
        db = os.path.join(os.path.dirname(hb), "outbound.db")
        row = None
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
            row = con.execute("SELECT value FROM session_state WHERE key='codex_child'").fetchone()
            con.close()
        except Exception as exc:  # noqa: BLE001 - a busy or legacy mailbox is just 'unknown'
            _errors.append(f"codex.{os.path.basename(os.path.dirname(hb))}:{exc}")
        if not row:
            unknown += 1
            continue
        try:
            st = json.loads(row[0])
        except Exception:  # noqa: BLE001
            unknown += 1
            continue
        if st.get("ok"):
            ok += 1
        else:
            missing += 1
        v = str(st.get("version") or "?").replace("codex-cli ", "")
        versions[v] = versions.get(v, 0) + 1
    fields = {"live": live, "ok": ok, "missing": missing, "unknown": unknown}
    for v, n in versions.items():
        fields["v_" + v.replace(".", "_")] = n
    emit("nanoclaw_codex", fields)


PRACTICES = os.path.join(NC, "data", "shared", "practices-check", "latest.json")


def collect_practices():
    """Finding counts from the practices check's last run (ops/practices-check/).

    The checks themselves run on their own hourly timer and write latest.json; this
    collector only re-emits what that file says, so there is exactly one place that
    decides what a finding is. Emits nanoclaw_practices with the actionable total,
    the number of checks that could not run, one `c_<check>` field per check, the
    branch-drift commit count, and the report's age -- a panel of age_sec is the
    watchdog for the practices timer, the same way heartbeat_unixtime is for this
    collector. A missing file is reported through nanoclaw_collector.errors rather
    than as zero findings, because "the check never ran" must not read as "clean".
    """
    st = os.stat(PRACTICES)
    with open(PRACTICES) as fh:
        d = json.load(fh)
    counts = d.get("counts") or {}
    fields = {
        "age_sec": int(time.time() - st.st_mtime),
        "findings": int(counts.get("findings") or 0),
        "unknown": int(counts.get("unknown") or 0),
        "ok": int(counts.get("ok") or 0),
        "exit_code": int(d.get("exitCode") or 0),
        "complete": bool(d.get("complete", False)),
    }
    for check, n in (counts.get("perCheck") or {}).items():
        fields["c_" + str(check).replace("-", "_")] = int(n)
    for c in d.get("checks") or []:
        if c.get("check") == "branch-drift" and isinstance(c.get("value"), int):
            fields["branch_ahead_commits"] = c["value"]
    emit("nanoclaw_practices", fields, {"status": d.get("status") or "unknown"})


# The compliance check runs inside the eval-compliance coworker's container and writes
# into its group directory, which the host sees under groups/<folder>/. The directory is
# configurable because the group folder is an operator choice.
COMPLIANCE = os.path.join(
    os.environ.get("COMPLIANCE_REPORT_DIR") or os.path.join(NC, "groups", "eval-compliance", "reports", "compliance"),
    "latest.json",
)

# The PR volume section of the compliance report as nanoclaw_compliance_volume fields:
# (field, section, key, type). Counts are ints and medians and rates floats, so each
# field keeps one InfluxDB type from run to run.
COMPLIANCE_VOLUME_FIELDS = (
    ("prs_opened", "backlog", "opened", int),
    ("prs_per_week", "backlog", "perWeekAverage", float),
    ("open_now", "backlog", "openNow", int),
    ("size_median_non_test", "size", "medianNonTest", float),
    ("size_p90_non_test", "size", "p90NonTest", float),
    ("size_share_over_100", "size", "shareOver100", float),
    ("size_median_with_tests", "size", "medianWithTests", float),
    ("req_requested", "requests", "requested", int),
    ("req_unrequested", "requests", "unrequested", int),
    ("req_no_issue", "requests", "noLinkedIssue", int),
    ("merge_rate", "merges", "mergeRate", float),
    ("median_hours_to_merge", "merges", "medianHoursToMerge", float),
    ("scope_prs", "scope", "withScopeComment", int),
)


def collect_compliance():
    """Per-rule pass rates from the compliance check's last run
    (container/skills/compliance-check/).

    The check runs as a weekly task of the eval-compliance coworker and writes latest.json; this collector only
    re-emits what that file says, so there is exactly one place that decides what a
    rule failure is. Emits nanoclaw_compliance with the failing-item total, the number
    of rules that could not be scored, the item count, and per rule `r_<check>_pass`,
    `r_<check>_fail`, `r_<check>_total` and `r_<check>_rate` (the rate is left out
    when the rule had no items, so an empty week never reads as 0%). `age_sec` is the
    watchdog for the weekly task. A missing file is reported through
    nanoclaw_collector.errors rather than as zero findings, because "the check never
    ran" must not read as "compliant". The report's PR volume section becomes
    nanoclaw_compliance_volume, one point per repo and one tagged `repo=all`, with the
    COMPLIANCE_VOLUME_FIELDS; a metric with no value (a median over no PRs) is left out.
    """
    st = os.stat(COMPLIANCE)
    with open(COMPLIANCE) as fh:
        d = json.load(fh)
    counts = d.get("counts") or {}
    fields = {
        "age_sec": int(time.time() - st.st_mtime),
        "findings": int(counts.get("findings") or 0),
        "unknown": int(counts.get("unknown") or 0),
        "ok": int(counts.get("ok") or 0),
        "drift": int(counts.get("drift") or 0),
        "items": int(counts.get("items") or 0),
        "exit_code": int(d.get("exitCode") or 0),
        "complete": bool(d.get("complete", False)),
    }
    for check, c in (counts.get("perRule") or {}).items():
        key = "r_" + str(check).replace("-", "_").replace("/", "_")
        fields[key + "_pass"] = int(c.get("pass") or 0)
        fields[key + "_fail"] = int(c.get("fail") or 0)
        fields[key + "_total"] = int(c.get("total") or 0)
        if c.get("rate") is not None:
            fields[key + "_rate"] = float(c["rate"])
    emit("nanoclaw_compliance", fields, {
        "status": d.get("status") or "unknown",
        "judge": (d.get("judge") or {}).get("impl") or "unknown",
    })
    volume = d.get("volume") or {}
    scopes = dict(volume.get("repos") or {}, all=volume["all"]) if volume.get("all") else {}
    for repo, m in scopes.items():
        emit("nanoclaw_compliance_volume", {
            name: cast(m[section][key])
            for name, section, key, cast in COMPLIANCE_VOLUME_FIELDS
            if (m.get(section) or {}).get(key) is not None
        }, {"repo": repo})


# The eval runner (container/skills/eval-runner/) runs inside the eval-compliance
# coworker's container too and writes its job summary beside the compliance report.
EVALS = os.path.join(
    os.environ.get("EVALS_REPORT_DIR") or os.path.join(NC, "groups", "eval-compliance", "reports", "evals"),
    "latest.json",
)


def collect_evals():
    """Summary of the last coworker evaluation job (container/skills/eval-runner/).

    The runner scores each task and writes latest.json; this collector only re-emits
    what that file says, so the runner is the one place that decides what a reward is.
    Emits nanoclaw_evals tagged by kind / variant / status / resolved model id with the
    task and trial counts (every task runs several repeats), the mean of the per-task
    mean rewards, pass@k and pass rate (left out when no task was scored, so an empty
    job never reads as 0), the number of low-signal tasks, the cost when the cost
    signal was available, the budget, and the job id as a string field. `age_sec` is the watchdog for the eval cadence. A missing file
    is reported through nanoclaw_collector.errors rather than as zero tasks, because
    "no eval ran" must not read as "all tasks passed".
    """
    st = os.stat(EVALS)
    with open(EVALS) as fh:
        d = json.load(fh)
    fields = {
        "age_sec": int(time.time() - st.st_mtime),
        "job_id": str(d.get("job_id") or ""),
        "tasks": int(d.get("tasks") or 0),
        "trials": int(d.get("trials") or 0),
        "repeats": int(d.get("repeats") or 0),
        "low_signal_tasks": int(d.get("low_signal_tasks") or 0),
        "dispatched": int(d.get("dispatched") or 0),
        "scored": int(d.get("scored") or 0),
        "unknown": int(d.get("unknown") or 0),
        "timeouts": int(d.get("timeouts") or 0),
        "errors": int(d.get("errors") or 0),
        "skipped": int(d.get("skipped") or 0),
        "duration_sec": int(d.get("duration_sec") or 0),
        "cost_known_sessions": int(d.get("cost_known_sessions") or 0),
        "stopped_for_budget": bool(d.get("stopped_for_budget", False)),
    }
    for key in ("mean_reward", "pass_at_k", "pass_rate", "cost_usd", "budget_usd"):
        if isinstance(d.get(key), (int, float)):
            fields[key] = float(d[key])
    model = (((d.get("frozen") or {}).get("group") or {}).get("model") or {}).get("model_id")
    emit("nanoclaw_evals", fields, {
        "kind": d.get("kind") or "unknown",
        "model": model or "unresolved",
        "variant": d.get("variant") or "unknown",
        "status": d.get("status") or "unknown",
    })


def _iso_utc(ts):
    """Return `ts` (epoch seconds) in the ISO form the session DBs store, e.g. 2026-12-08T16:05:31.000Z."""
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def collect_turn_failures(now_s=None):
    """Emit nanoclaw_turn_failures: turns acked 'failed' and failure notices sent in the last hour, per
    coworker and for the fleet. Consider a fleet whose main model is out of capacity: every turn ends on
    a 429, so failed_turns and failure_notices climb in every group while containers keep running and
    look healthy on the activity panels.

    Only sessions whose outbound.db changed within the window are opened (read-only), so the scan costs
    about 0.2 s for 50 recent sessions out of 1,100.
    """
    now = now_s if now_s is not None else time.time()
    since = _iso_utc(now - TURN_FAIL_WINDOW_S)
    names = {}
    try:
        con = connect_ro()
        try:
            names = {gid: (name or gid) for gid, name in con.execute("SELECT id, name FROM agent_groups")}
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001 - group names are labels only; ids still identify the group
        _errors.append(f"turn_failures:names:{exc}")
    per = {}
    fleet = {"failed_turns": 0, "failure_notices": 0, "sessions_failed": 0, "sessions_scanned": 0, "scan_errors": 0}
    for path in glob.glob(os.path.join(SESSIONS_DIR, "*", "*", "outbound.db")):
        try:
            if now - os.path.getmtime(path) > TURN_FAIL_WINDOW_S:
                continue
        except OSError:
            continue
        gid = os.path.basename(os.path.dirname(os.path.dirname(path)))
        fleet["sessions_scanned"] += 1
        try:
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=1.0)
            try:
                con.execute("PRAGMA query_only = 1")
                failed = con.execute(
                    "SELECT count(*) FROM processing_ack WHERE status = 'failed' AND status_changed >= ?",
                    (since,)).fetchone()[0]
                notices = con.execute(
                    "SELECT count(*) FROM messages_out WHERE timestamp >= ? AND instr(content, ?) > 0",
                    (since, FAILURE_NOTICE)).fetchone()[0]
            finally:
                con.close()
        except Exception:  # noqa: BLE001 - one locked or half-created session DB must not hide the rest
            fleet["scan_errors"] += 1
            continue
        g = per.setdefault(gid, {"failed_turns": 0, "failure_notices": 0, "sessions_failed": 0})
        g["failed_turns"] += failed
        g["failure_notices"] += notices
        if failed or notices:
            g["sessions_failed"] += 1
    for gid, g in sorted(per.items()):
        emit("nanoclaw_turn_failures", g, {"scope": "group", "group": names.get(gid, gid)})
        for k in ("failed_turns", "failure_notices", "sessions_failed"):
            fleet[k] += g[k]
    emit("nanoclaw_turn_failures", fleet, {"scope": "fleet"})


def oldest_unanswered_wake(history_lines, tick_at):
    """Return the epoch time of the oldest gate run that woke the supervisor (`wake=true`) after the
    last completed tick, or None when every wake has been answered.

    Consider a tick that saved at 17:26 and gate runs at 18:00 (wake=true) and 19:00 (wake=false):
    the 18:00 wake is unanswered until a tick saves after it, so this returns 18:00. Each history
    line starts with the run's ISO time, for example "2026-12-08T18:00:00Z wake=true reasons=nudge".
    """
    for line in history_lines:
        stamp, _, rest = line.partition(" ")
        at = parse_iso(stamp)
        if at is None or "wake=true" not in rest:
            continue
        if tick_at is None or at > tick_at:
            return at
    return None


def collect_supervisor(now_s=None):
    """Emit nanoclaw_supervisor: how long ago a supervise-issues tick last completed, what the hourly
    gate decided last, and how long the oldest gate wake has waited for a tick.

    A tick stamps `_meta` with some of savedAt / ran_at / at, so the newest of them is when it
    completed. A tick that dies before it saves (for example on a 429) stamps none, so
    last_tick_age_s keeps growing even while the gate wakes the agent every hour, and
    unanswered_wake_age_s grows from the first wake that no tick answered.
    """
    now = now_s if now_s is not None else time.time()
    fields = {}
    tick_at = None
    try:
        with open(os.path.join(SUPERVISOR_DIR, "memory", "supervisor-state.json")) as fh:
            meta = (json.load(fh) or {}).get("_meta") or {}
        stamps = [t for t in (parse_iso(meta.get(k)) for k in ("savedAt", "ran_at", "at")) if t is not None]
        if stamps:
            tick_at = max(stamps)
            fields["last_tick_age_s"] = int(now - tick_at)
        if isinstance(meta.get("tick"), int):
            fields["last_tick"] = meta["tick"]
    except FileNotFoundError:
        pass
    try:
        with open(os.path.join(SUPERVISOR_DIR, ".supervise-gate", "history.log")) as fh:
            wake_at = oldest_unanswered_wake(fh.read().splitlines()[-200:], tick_at)
        fields["unanswered_wake_age_s"] = int(now - wake_at) if wake_at is not None else 0
    except FileNotFoundError:
        pass
    try:
        with open(os.path.join(SUPERVISOR_DIR, ".supervise-gate", "last-run.json")) as fh:
            run = json.load(fh) or {}
        at = parse_iso(run.get("at"))
        if at is not None:
            fields["gate_age_s"] = int(now - at)
        fields["gate_wake"] = 1 if run.get("wake") else 0
        fields["gate_flags"] = len(run.get("flags") or [])
        fields["gate_new_flags"] = len(run.get("new_flags") or [])
        fields["gate_degraded"] = 1 if run.get("degraded") else 0
        fields["gate_failures"] = int(run.get("failures") or 0)
    except FileNotFoundError:
        pass
    emit("nanoclaw_supervisor", fields)


# ---------- reply latency ----------

# The bot acts through two GitHub identities: the App (nv-slang-bot[bot]) comments, reviews and opens PRs,
# and the nv-slang-bot user account pushes to some PR branches with its own token. Both are the bot.
BOT_LOGINS = frozenset(x.strip() for x in os.environ.get("NANOCLAW_BOT_LOGINS",
                                                         "nv-slang-bot[bot],nv-slang-bot").split(",")
                       if x.strip())
# People address the bot by its user login; the App's "[bot]" login cannot be mentioned.
_HANDLES = "|".join(re.escape(x) for x in sorted({x.removesuffix("[bot]") for x in BOT_LOGINS}))
REPLY_MENTION = re.compile(rf"(?<![\w./-])@(?:{_HANDLES})(?![\w-])", re.IGNORECASE)
# An issue opened with one of these labels is not for the bot, so its first-reply clock never starts.
REPLY_SKIP_LABELS = frozenset(x.strip().lower() for x in
                              os.environ.get("NANOCLAW_REPLY_SKIP_LABELS", "no-bot,GoodFirstBug,HelpWanted").split(",")
                              if x.strip())
REPLY_KEEP_S = 8 * 86400
REPLY_WINDOWS = (("1d", 86400), ("7d", 7 * 86400))
REPLY_LATE_S = 86400
REPLY_REREAD_S = 300
# A state of another version is read again from webhook_inbox, so that a rule change covers the whole window.
REPLY_STATE_VERSION = 2
REPLY_EVENT_TYPES = ("issues", "issue_comment", "pull_request", "pull_request_review", "pull_request_review_comment")
# The metric a person's event starts, and the bot events that stop its clock.
REPLY_METRIC = {"issue_open": "L1", "issue_comment": "L2", "review": "L3", "pr_comment": "L4"}
REPLY_ANSWERS = {"L1": ("bot_comment",),
                 "L2": ("bot_comment",),
                 "L3": ("bot_comment", "bot_review", "bot_review_comment", "bot_push"),
                 "L4": ("bot_comment", "bot_review_comment")}


def _login(user):
    return (user or {}).get("login") or ""


def _is_ours(user):
    return _login(user) in BOT_LOGINS


def _is_other_bot(user):
    return not _is_ours(user) and ((user or {}).get("type") == "Bot" or _login(user).endswith("[bot]"))


def _mentions_bot(text):
    """Return whether the prose of a comment @-mentions the bot, as the webhook's mention gate reads it.

    Fenced blocks, quoted lines and code spans do not count: quoting "@nv-slang-bot please fix" asks nothing.
    """
    text = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[ \t]*$", "", text or "")
    text = re.sub(r"(?m)^ {0,3}>.*$", "", text)
    return bool(REPLY_MENTION.search(re.sub(r"`[^`\n]*`", "", text)))


def reply_event(event_type, body):
    """Return (time, repo, number, kind, key) for a delivery that starts or stops a reply clock, else None.

    The time is GitHub's own (created_at, submitted_at, updated_at), not the receive time. A person's
    kinds are issue_open, issue_comment (only one that @-mentions the bot), review and pr_comment (the last
    two only on a PR the bot opened);
    the bot's kinds are bot_open, bot_comment, bot_review, bot_review_comment and bot_push, and `closed`
    marks an issue or PR that anyone closed, which ends every wait on it. `key` is set
    for a person's review and its inline comments, so that one review counts once: consider a reviewer who
    drafts three inline comments in the morning and submits the review at noon. GitHub sends one
    pull_request_review (submitted_at noon) and three pull_request_review_comment deliveries (created_at in
    the morning); all four share the review id, and the clock starts at noon.

    Edits never count: the bot rewrites its status comments in place, and an edit would read as an instant
    reply. Other bots (CodeRabbit, Copilot, Actions) are ignored on both sides.
    """
    repository = body.get("repository") or {}
    repo, action = repository.get("full_name"), body.get("action")
    # A fork is where we run evals and try the bot out, so nobody there is a user waiting for it.
    if not repo or repository.get("fork"):
        return None
    if event_type in ("issues", "pull_request") and action == "closed":
        thread = body.get("issue" if event_type == "issues" else "pull_request") or {}
        return (parse_iso(thread.get("closed_at")), repo, thread.get("number"), "closed", None)
    if event_type == "issues" and action == "opened":
        issue = body.get("issue") or {}
        t, num, user = parse_iso(issue.get("created_at")), issue.get("number"), issue.get("user")
        if _is_ours(user):
            return (t, repo, num, "bot_open", None)
        labels = {(lb.get("name") or "").lower() for lb in issue.get("labels") or []}
        if _is_other_bot(user) or labels & REPLY_SKIP_LABELS:
            return None
        return (t, repo, num, "issue_open", None)
    if event_type == "issue_comment" and action == "created":
        issue, comment = body.get("issue") or {}, body.get("comment") or {}
        t, num, user = parse_iso(comment.get("created_at")), issue.get("number"), comment.get("user")
        if _is_ours(user):
            return (t, repo, num, "bot_comment", None)
        if _is_other_bot(user):
            return None
        if issue.get("pull_request") is not None:
            return (t, repo, num, "pr_comment", None) if _is_ours(issue.get("user")) else None
        return (t, repo, num, "issue_comment", None) if _mentions_bot(comment.get("body")) else None
    if event_type == "pull_request_review" and action == "submitted":
        pr, review = body.get("pull_request") or {}, body.get("review") or {}
        t, num, user = parse_iso(review.get("submitted_at")), pr.get("number"), review.get("user")
        if _is_ours(user):
            return (t, repo, num, "bot_review", None)
        if _is_other_bot(user) or not _is_ours(pr.get("user")):
            return None
        # A bare approval asks nothing; an approval with inline comments still arrives as their deliveries.
        if (review.get("state") or "").lower() == "approved" and not (review.get("body") or "").strip():
            return None
        return (t, repo, num, "review", f"review:{repo}:{review.get('id')}")
    if event_type == "pull_request_review_comment" and action == "created":
        pr, comment = body.get("pull_request") or {}, body.get("comment") or {}
        t, num, user = parse_iso(comment.get("created_at")), pr.get("number"), comment.get("user")
        if _is_ours(user):
            return (t, repo, num, "bot_review_comment", None)
        if _is_other_bot(user) or not _is_ours(pr.get("user")):
            return None
        rid = comment.get("pull_request_review_id")
        return (t, repo, num, "review", f"review:{repo}:{rid}" if rid else None)
    if event_type == "pull_request" and action == "synchronize" and _is_ours(body.get("sender")):
        pr = body.get("pull_request") or {}
        return (parse_iso(pr.get("updated_at")), repo, pr.get("number"), "bot_push", None)
    return None


def _nearest_rank(sorted_vals, q):
    """Return the q-th percentile (nearest rank) of an ascending, non-empty list."""
    return sorted_vals[max(0, -(-len(sorted_vals) * q // 100) - 1)]


def _ingest_reply_events(state, now):
    """Read the webhook deliveries processed since the last run into state['reply_latency'].

    The state holds the parsed events of the last 8 days keyed by delivery id (or review key), a
    processed_at cursor and the state version.
    The query uses idx_webhook_inbox_processed, so a normal run reads only the last minute of deliveries;
    the first run reads 8 days (about 5,000 rows, 155 MB of JSON on prod).
    """
    st = state.setdefault("reply_latency", {})
    if st.get("version") != REPLY_STATE_VERSION:
        st.clear()
        st["version"] = REPLY_STATE_VERSION
    ev = st.setdefault("events", {})
    cursor = st.get("cursor") or _iso_utc(now - REPLY_KEEP_S)
    # Deliveries are processed concurrently, so one can commit with a processed_at a moment older than the
    # cursor; re-reading the last few minutes catches it, and the event keys make the re-read a no-op.
    since = _iso_utc(parse_iso(cursor) - REPLY_REREAD_S)
    con = connect_ro()
    try:
        rows = con.execute(
            "SELECT delivery_id, event_type, raw_body, processed_at FROM webhook_inbox WHERE processed_at >= ? "
            f"AND event_type IN ({','.join('?' * len(REPLY_EVENT_TYPES))})",
            (since, *REPLY_EVENT_TYPES)).fetchall()
    finally:
        con.close()
    for did, event_type, raw, processed_at in rows:
        cursor = max(cursor, processed_at)
        try:
            e = reply_event(event_type, json.loads(raw))
        except (ValueError, TypeError, AttributeError):
            continue
        if not e or e[0] is None or e[2] is None:
            continue
        t, repo, num, kind, key = e
        key = key or did
        # A review's own delivery carries the submit time, so it replaces an inline comment's draft time.
        if key not in ev or event_type == "pull_request_review":
            ev[key] = [t, repo, num, kind]
    st["cursor"] = cursor
    for key in [k for k, e in ev.items() if e[0] < now - REPLY_KEEP_S]:
        del ev[key]
    return list(ev.values())


def collect_reply_latency(state, now_s=None):
    """Emit nanoclaw_reply_latency: how long a person waits for the bot, per metric, window and repo.

    L1: a person opens an issue -> the bot's first comment.
    L2: a person @-mentions the bot in an issue comment -> the bot's next comment.
    L3: a person reviews a bot PR -> the bot's next comment, review, review reply or push.
    L4: a person comments in a bot PR's conversation -> the bot's next comment or review reply.

    Over the person's events of the last 1d and 7d (by event time) the point carries p50_s, p90_s and
    p99_s of the answered waits, answered, late_24h (no reply within 24 h) and waiting (younger than 24 h,
    no reply yet). The percentiles leave out unanswered events, so late_24h and waiting go with them.
    Closing the issue or PR ends the wait: consider a maintainer who comments "Closing in favor of #12"
    on a bot PR and closes it. The comment asks nothing, so it is neither answered nor waiting. A question
    that waited more than 24 h before its close still counts as late.
    """
    now = now_s if now_s is not None else time.time()
    events = _ingest_reply_events(state, now)
    answers = {}
    asks = []
    closes = {}
    for t, repo, num, kind in events:
        if kind == "closed":
            closes.setdefault((repo, num), []).append(t)
        elif kind.startswith("bot_"):
            answers.setdefault((repo, num, kind), []).append(t)
        else:
            asks.append((t, repo, num, REPLY_METRIC[kind]))
    # Every repo of the last 8 days gets a point, so a quiet repo reads 0 answered instead of its last value.
    repos = {"all"} | {e[1] for e in events}
    stats = {(m, w, r): {"lat": [], "late_24h": 0, "waiting": 0}
             for m in REPLY_ANSWERS for w, _ in REPLY_WINDOWS for r in repos}
    for t, repo, num, metric in asks:
        closed = min((c for c in closes.get((repo, num), ()) if c >= t), default=None)
        end = now if closed is None else closed
        replies = [x for kind in REPLY_ANSWERS[metric] for x in answers.get((repo, num, kind), ())
                   if t <= x <= end]
        wait = min(replies) - t if replies else None
        for wname, wsec in REPLY_WINDOWS:
            if now - t > wsec:
                continue
            for r in (repo, "all"):
                s = stats[(metric, wname, r)]
                if wait is not None:
                    s["lat"].append(wait)
                if (wait if wait is not None else end - t) > REPLY_LATE_S:
                    s["late_24h"] += 1
                elif wait is None and closed is None:
                    s["waiting"] += 1
    for (metric, wname, repo), s in sorted(stats.items()):
        lat = sorted(s["lat"])
        fields = {"answered": len(lat), "late_24h": s["late_24h"], "waiting": s["waiting"]}
        if lat:
            fields.update(p50_s=int(_nearest_rank(lat, 50)), p90_s=int(_nearest_rank(lat, 90)),
                          p99_s=int(_nearest_rank(lat, 99)))
        emit("nanoclaw_reply_latency", fields, {"metric": metric, "window": wname, "repo": repo})


# ---------- PR review flow ----------

# Repos whose released PRs the Orchestrator routes to the reviewer (slang-github-webhook, "Reviewable PR
# events"). A released PR of another repo is never reviewed, so it is not counted as overdue.
REVIEW_REPOS = frozenset(x.strip() for x in os.environ.get("NANOCLAW_REVIEW_REPOS",
                                                           "shader-slang/slang,shader-slang/slang-rhi").split(",")
                         if x.strip())
# A review runs for at most 2 h once it starts, so a release with no bot review after 3 h is overdue,
# unless its review still waits in the run queue (review_runs_in_flight).
REVIEW_OVERDUE_S = 3 * 3600
# The reviewer's run directories (A-<pr>-r<k>, C-<pr>-r<k>), as the host sees them.
REVIEW_RUNS_DIR = os.environ.get("REVIEW_RUNS_DIR") or os.path.join(NC, "groups", "slang-reviewer", "runs")
# The queue moves while some run's run.log changed in this time.
REVIEW_QUEUE_STALL_S = 30 * 60
# A run that started longer ago than this no longer counts: its container can die without an exit-status.
REVIEW_RUN_MAX_S = 12 * 3600
_REVIEW_RUN_RE = re.compile(r"^[AC]-(\d+)-r\S*$")


def review_runs_in_flight(runs_dir, now):
    """Return {PR number: start time} of the review runs under `runs_dir` that are queued or running.

    The A and C runs of every PR take turns on one lock (slang-pr-review-runner detach.sh). detach.sh
    writes <run>/pid when the run is started, before it waits for the lock, and <run>/exit-status when
    it ends. Consider five PRs released at 21:00 whose runs take 40 min each: the fifth starts its
    review near 23:40 and posts after midnight, so after 3 h it is late but not lost. A queued run shows
    no progress of its own, so a run without exit-status counts only while the queue moves (some run.log
    changed in the last REVIEW_QUEUE_STALL_S) and for at most REVIEW_RUN_MAX_S. Run directories carry no
    repository, so a slang-rhi PR shares the entry of a slang PR with the same number.
    """
    try:
        names = os.listdir(runs_dir)
    except OSError:
        return {}
    newest_log, runs = 0.0, []
    for name in names:
        run = os.path.join(runs_dir, name)
        try:
            newest_log = max(newest_log, os.path.getmtime(os.path.join(run, "run.log")))
        except OSError:
            pass
        m = _REVIEW_RUN_RE.match(name)
        if not m or os.path.exists(os.path.join(run, "exit-status")):
            continue
        try:
            runs.append((int(m.group(1)), os.path.getmtime(os.path.join(run, "pid"))))
        except OSError:
            continue
    if now - newest_log > REVIEW_QUEUE_STALL_S:
        return {}
    in_flight = {}
    for num, started in runs:
        if now - started <= REVIEW_RUN_MAX_S:
            in_flight[num] = max(in_flight.get(num, 0.0), started)
    return in_flight
# Releases older than this are left out: the bot-review events of the reply-latency state go back 8 days.
REVIEW_LOOKBACK_S = 7 * 86400


def review_flow_points(rows, events, now, in_flight=None):
    """Emit nanoclaw_review_flow and one nanoclaw_review_overdue point per overdue PR.

    `rows` are (repo, pr_number, released_at, last_released_at) from pending_reviewable_prs and `events`
    the reply-latency events (time, repo, number, kind). A row is waiting while released_at is NULL. Its
    last release is last_released_at; a retired row has released_at set and no last_released_at, so it
    never counts as released. A release is reviewed once a bot_review on that PR is at or after it.

    nanoclaw_review_flow carries waiting, released_24h, reviewed_24h, overdue and, over the releases of
    the last 7 days that were reviewed, p50_s and max_s of the time from release to review. Consider a PR
    released at 08:25 whose author pushes at 09:00: the row waits again (released_at NULL), so the 08:25
    release is no longer overdue, because its review is stale and the next release starts a new one.
    A release is not overdue either while `in_flight` (review_runs_in_flight) has a run of its PR that
    started at or after the release.
    """
    in_flight = in_flight or {}
    reviews = {}
    for t, repo, num, kind in events:
        if kind == "bot_review":
            reviews.setdefault((repo, num), []).append(t)
    waiting = released_24h = reviewed_24h = 0
    lat, overdue = [], []
    for repo, num, released_at, last_released_at in rows:
        if repo not in REVIEW_REPOS:
            continue
        if released_at is None:
            waiting += 1
        rel = parse_iso(last_released_at)
        if rel is None or now - rel > REVIEW_LOOKBACK_S:
            continue
        first = min((t for t in reviews.get((repo, num), ()) if t >= rel), default=None)
        if now - rel <= 86400:
            released_24h += 1
            reviewed_24h += first is not None
        if first is not None:
            lat.append(first - rel)
        elif released_at is not None and now - rel > REVIEW_OVERDUE_S and in_flight.get(num, 0) < rel:
            overdue.append((repo, num, now - rel))
    fields = {"waiting": waiting, "released_24h": released_24h, "reviewed_24h": reviewed_24h,
              "overdue": len(overdue)}
    if lat:
        lat.sort()
        fields.update(p50_s=int(_nearest_rank(lat, 50)), max_s=int(lat[-1]))
    emit("nanoclaw_review_flow", fields)
    for repo, num, age in overdue:
        emit("nanoclaw_review_overdue", {"age_min": int(age // 60)}, {"pr": f"{repo}#{num}"})


def collect_review_flow(state, now_s=None):
    """Read pending_reviewable_prs and the bot reviews collect_reply_latency stored, then emit the review flow."""
    now = now_s if now_s is not None else time.time()
    con = connect_ro()
    try:
        rows = con.execute("SELECT repo, pr_number, released_at, last_released_at "
                           "FROM pending_reviewable_prs").fetchall()
    finally:
        con.close()
    events = (state.get("reply_latency") or {}).get("events") or {}
    review_flow_points(rows, list(events.values()), now, review_runs_in_flight(REVIEW_RUNS_DIR, now))


def main():
    t0 = time.time()
    now_ms = int(t0 * 1000)
    state = load_state()

    for name, fn in (("db", lambda: collect_db(now_ms)),
                     ("logs", lambda: collect_logs(state)),
                     ("funnel", collect_funnel),
                     ("health", collect_health),
                     ("host", lambda: collect_host(state)),
                     ("codex", collect_codex),
                     ("cost", collect_cost),
                     ("practices", collect_practices),
                     ("compliance", collect_compliance),
                     ("evals", collect_evals),
                     ("turn_failures", collect_turn_failures),
                     ("supervisor", collect_supervisor),
                     ("reply_latency", lambda: collect_reply_latency(state)),
                     # After reply_latency, which stores the bot reviews this one reads.
                     ("review_flow", lambda: collect_review_flow(state))):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - a collector must never crash the metrics pipeline
            _errors.append(f"{name}:{exc}")

    save_state(state)
    emit("nanoclaw_collector", {
        "duration_ms": int((time.time() - t0) * 1000),
        "errors": len(_errors),
        "points": len(_out),
        "detail": "; ".join(_errors)[:200] if _errors else "ok",
    })
    sys.stdout.write("\n".join(_out) + "\n")


if __name__ == "__main__":
    main()
