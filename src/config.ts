import net from 'net';
import os from 'os';
import path from 'path';

import { readEnvFile } from './env.js';
import { getContainerImageBase, getDefaultContainerImage, getInstallSlug } from './install-slug.js';
import { installDefaultProvider } from './model-policy.js';
import { isValidTimezone } from './timezone.js';

// Read config values from .env (falls back to process.env).
const envConfig = readEnvFile([
  'ASSISTANT_NAME',
  'ASSISTANT_HAS_OWN_NUMBER',
  'TZ',
  'DASHBOARD_PORT',
  'DASHBOARD_SECRET',
  'DASHBOARD_INGRESS_PORT',
  'MCP_PROXY_PORT',
  'CONTAINER_IMAGE',
  'CONTAINER_PREFIX',
  'GITHUB_WEBHOOK_SECRET',
  'GITHUB_WEBHOOK_PORT',
  'GITHUB_WEBHOOK_BOT_MENTION',
  'GITHUB_WEBHOOK_OWNER_ALLOWLIST',
  'GITHUB_WEBHOOK_OWNER_DENYLIST',
  'INSTANCE_SLUG',
  'PR_MAPPINGS_LOCAL',
  'INTERNAL_REGISTER_URL',
  'INTERNAL_REGISTER_SECRET',
  'INSTANCE_FORWARD_TARGETS',
  'ROUTE_ISSUES_TO',
  'ISSUE_NEWCOMER_LABELS',
  'ISSUE_BOT_OK_LABEL',
  'ISSUE_FIX_REQUEST_LABEL',
  'ISSUE_FIX_REQUEST_REPOS',
  'ROUTE_READY_PRS_TO',
  'APPROVER_CI_GATE',
  'APPROVAL_LEDGER_WRITERS',
  'CI_GATE_REQUIRED_SUITE',
  'CI_GATE_REQUIRED_CHECK_RUN',
  'DEFAULT_AGENT_PROVIDER',
  'NANOCLAW_DEFAULT_WEIGHTS',
  'NANOCLAW_DEFAULT_MODEL',
  'NANOCLAW_FAST_MODE',
  'CONTAINER_CPU_LIMIT',
  'CONTAINER_MEMORY_LIMIT',
  'CONTAINER_PIDS_LIMIT',
  'CONTAINER_BUILD_JOBS',
  'NANOCLAW_EGRESS_LOCKDOWN',
  'NANOCLAW_EGRESS_NETWORK',
  'WEBHOOK_PORT',
  'WEBHOOK_HOST',
  'NANOCLAW_ABSOLUTE_CEILING_MS',
  'NANOCLAW_CLAIM_STUCK_MS',
  'MAX_BUSY_CONTAINERS',
]);

/**
 * @deprecated WhatsApp adapter copies now read the ASSISTANT_NAME .env key
 * directly. Re-export retained one release for stale adapter copies
 * (origin/channels whatsapp.ts:42 imports it); scheduled for deletion.
 */
export const ASSISTANT_NAME = process.env.ASSISTANT_NAME || envConfig.ASSISTANT_NAME || 'Andy';

// Instance-wide default agent provider: the provider of every group that names
// none of its own, decided in one place (installDefaultProvider in
// model-policy.ts) from DEFAULT_AGENT_PROVIDER and NANOCLAW_DEFAULT_WEIGHTS.
// With neither set it is OpenCode on open-weights models. Provider resolution
// reads the same function at spawn; this constant is the setup wizard's copy,
// read once with the .env file as fallback because setup does not run under
// the host's systemd environment. Existing groups were pinned to what they ran
// on before the default changed (migration 952), so it never moves them.
export const DEFAULT_AGENT_PROVIDER = installDefaultProvider({
  DEFAULT_AGENT_PROVIDER: process.env.DEFAULT_AGENT_PROVIDER || envConfig.DEFAULT_AGENT_PROVIDER,
  NANOCLAW_DEFAULT_WEIGHTS: process.env.NANOCLAW_DEFAULT_WEIGHTS || envConfig.NANOCLAW_DEFAULT_WEIGHTS,
});

// Instance-wide default model for agent containers, applied when the group has
// no model of its own. Unset means the provider SDK's own default, which is
// what every existing install gets. Unlike DEFAULT_AGENT_PROVIDER this is read
// at spawn rather than stamped at creation, so changing it takes effect on the
// next container start for every group that has not set one.
export const DEFAULT_MODEL = process.env.NANOCLAW_DEFAULT_MODEL || envConfig.NANOCLAW_DEFAULT_MODEL || '';

// Fast serving tier for every agent container: faster output at a higher
// per-token price. Off unless explicitly turned on, and only by '1' or 'true' —
// a typo must not silently start charging the faster rate.
export const FAST_MODE = ['1', 'true'].includes(
  (process.env.NANOCLAW_FAST_MODE || envConfig.NANOCLAW_FAST_MODE || '').toLowerCase(),
);

/**
 * @deprecated WhatsApp adapter copies now read the ASSISTANT_HAS_OWN_NUMBER
 * .env key directly. Re-export retained one release for stale adapter copies
 * (origin/channels whatsapp.ts:42 imports it); scheduled for deletion.
 */
export const ASSISTANT_HAS_OWN_NUMBER =
  (process.env.ASSISTANT_HAS_OWN_NUMBER || envConfig.ASSISTANT_HAS_OWN_NUMBER) === 'true';
export const POLL_INTERVAL = 2000;
export const SCHEDULER_POLL_INTERVAL = 60000;

// Absolute paths needed for container mounts
const PROJECT_ROOT = process.cwd();
const HOME_DIR = process.env.HOME || os.homedir();

// Mount security: allowlist stored OUTSIDE project root, never mounted into containers
export const MOUNT_ALLOWLIST_PATH = path.join(HOME_DIR, '.config', 'nanoclaw', 'mount-allowlist.json');
export const SENDER_ALLOWLIST_PATH = path.join(HOME_DIR, '.config', 'nanoclaw', 'sender-allowlist.json');
export const STORE_DIR = path.resolve(PROJECT_ROOT, 'store');
export const GROUPS_DIR = path.resolve(PROJECT_ROOT, 'groups');
export const DATA_DIR = path.resolve(PROJECT_ROOT, 'data');
export const SHARED_DIR = path.resolve(DATA_DIR, 'shared');
export const CENTRAL_DB_PATH = path.join(DATA_DIR, 'v2.db');
// Local agent-template library: ships with only a README; setup and create_agent
// copy library templates in (gitignored). Resolved once at load. Override to
// another LOCAL path via NANOCLAW_TEMPLATES_DIR; never a remote URL or an ncl flag.
export const TEMPLATES_DIR = process.env.NANOCLAW_TEMPLATES_DIR
  ? path.resolve(process.env.NANOCLAW_TEMPLATES_DIR)
  : path.resolve(PROJECT_ROOT, 'templates');

// Per-checkout image tag so two installs on the same host don't share
// `nanoclaw-agent:latest` and clobber each other on rebuild.
export const CONTAINER_IMAGE_BASE = process.env.CONTAINER_IMAGE_BASE || getContainerImageBase(PROJECT_ROOT);
export const CONTAINER_IMAGE = process.env.CONTAINER_IMAGE || getDefaultContainerImage(PROJECT_ROOT);
export const CONTAINER_PREFIX = process.env.CONTAINER_PREFIX || envConfig.CONTAINER_PREFIX || 'nanoclaw';
// Install slug — the session key's install component, stamped onto every
// runtime object via the canonical `nanoclaw-install` label so adoption and
// reaping only ever see this install's sessions, not a peer's.
export const INSTALL_SLUG = getInstallSlug(PROJECT_ROOT);
export const CONTAINER_INSTALL_LABEL = `nanoclaw-install=${INSTALL_SLUG}`;
export const CONTAINER_TIMEOUT = parseInt(process.env.CONTAINER_TIMEOUT || '1800000', 10);
export const ONECLI_URL = process.env.ONECLI_URL || envConfig.ONECLI_URL;
export const ONECLI_API_KEY = process.env.ONECLI_API_KEY || envConfig.ONECLI_API_KEY;
export const MAX_MESSAGES_PER_PROMPT = Math.max(1, parseInt(process.env.MAX_MESSAGES_PER_PROMPT || '10', 10) || 10);

// Runaway detector (non-blocking): surface an admin card when a session
// processes many turns in a window while producing almost no output — the
// "stuck in an echo loop emitting 'Ignored.'" signature. NEVER auto-stops;
// only a human clicking the card's Stop button kills the session.
export const RUNAWAY_WINDOW_S = Math.max(60, parseInt(process.env.RUNAWAY_WINDOW_S || '600', 10) || 600);
export const RUNAWAY_TURNS = Math.max(2, parseInt(process.env.RUNAWAY_TURNS || '40', 10) || 40);
// Total new messages_out content (bytes) over the window below which output is
// considered "near-zero". A genuinely busy session easily clears this.
export const RUNAWAY_MAX_OUTPUT_BYTES = Math.max(
  0,
  parseInt(process.env.RUNAWAY_MAX_OUTPUT_BYTES || '2000', 10) || 2000,
);

export const IPC_POLL_INTERVAL = 1000;
// Idle grace period. Default is 25% below CONTAINER_TIMEOUT so the idle
// sweeper always has a window before the hard kill, even when operators
// tune CONTAINER_TIMEOUT without also thinking about IDLE_TIMEOUT. If an
// explicit env var is set and violates the invariant, resolveIdleTimeout()
// clamps it with a loud warning.
const IDLE_HEADROOM_MS = 300_000; // 5 min cushion before hard ceiling
function resolveIdleTimeout(): number {
  const raw = process.env.IDLE_TIMEOUT;
  const fallback = Math.max(60_000, CONTAINER_TIMEOUT - IDLE_HEADROOM_MS);
  if (!raw) return Math.min(fallback, CONTAINER_TIMEOUT - 1);
  const parsed = parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed <= 0) return Math.min(fallback, CONTAINER_TIMEOUT - 1);
  if (parsed >= CONTAINER_TIMEOUT) {
    const clamped = Math.max(60_000, CONTAINER_TIMEOUT - IDLE_HEADROOM_MS);
    console.warn(
      `[config] IDLE_TIMEOUT (${parsed}ms) >= CONTAINER_TIMEOUT (${CONTAINER_TIMEOUT}ms); clamping to ${clamped}ms. ` +
        `Set IDLE_TIMEOUT strictly less than CONTAINER_TIMEOUT to silence this.`,
    );
    return clamped;
  }
  return parsed;
}
export const IDLE_TIMEOUT = resolveIdleTimeout();

// Lifecycle invariant (regression guard for issue #2): IDLE_TIMEOUT is the
// grace period after the last agent reply; CONTAINER_TIMEOUT is the hard
// ceiling on total container lifetime. If idle >= ceiling, the idle sweeper
// will never cull before the hard kill — producing orphaned containers and
// misleading watchdog logs. resolveIdleTimeout() clamps bad operator config
// so the runtime is always safe; this validator is kept for tests that
// exercise the raw contract.
export function validateContainerTimeouts(
  idle = IDLE_TIMEOUT,
  ceiling = CONTAINER_TIMEOUT,
): { ok: boolean; warning?: string } {
  if (idle >= ceiling) {
    return {
      ok: false,
      warning:
        `[config] IDLE_TIMEOUT (${idle}ms) >= CONTAINER_TIMEOUT (${ceiling}ms) — ` +
        `idle sweep will never fire before the hard kill. Set IDLE_TIMEOUT strictly less than CONTAINER_TIMEOUT.`,
    };
  }
  return { ok: true };
}
/**
 * Busy agent containers allowed before a wake that needs a new container waits
 * for the next sweep tick (see `src/spawn-admission.ts`). 0 turns the limit off.
 *
 * The default of 32 comes from prod on 2026-11-16, after its coworkers moved to
 * OpenCode on the NVIDIA endpoint. Per minute, the OpenCode sessions with a
 * model request in the trailing two minutes were 8 at the median and 29 at the
 * 90th percentile. The endpoint's per-IP limit returned 429 whenever that count
 * stayed above about 30 for a few minutes (33 to 37 at 07:14–07:18 and
 * 07:25–07:29) and during the replay burst (124 to 265 at 06:46–06:51). At
 * 10:14 there were 89 running containers and 5 had a heartbeat in the last
 * minute, so the limit leaves normal traffic alone and holds a burst near the
 * point where the endpoint starts refusing.
 */
export const DEFAULT_MAX_BUSY_CONTAINERS = 32;
export const MAX_BUSY_CONTAINERS = parseBusyContainerLimit(
  process.env.MAX_BUSY_CONTAINERS ?? envConfig.MAX_BUSY_CONTAINERS,
);

/** Parse `MAX_BUSY_CONTAINERS`: a whole number ≥ 0, else `DEFAULT_MAX_BUSY_CONTAINERS`. */
export function parseBusyContainerLimit(raw: string | undefined): number {
  const value = raw === undefined || raw.trim() === '' ? NaN : Number(raw);
  return Number.isInteger(value) && value >= 0 ? value : DEFAULT_MAX_BUSY_CONTAINERS;
}
// Per-container resource caps, passed through to `docker run`. Default empty =
// no flag added = today's unbounded behavior (don't OOM existing OSS workloads).
// Operators opt in: CONTAINER_CPU_LIMIT=2, CONTAINER_MEMORY_LIMIT=8g.
export const CONTAINER_CPU_LIMIT = process.env.CONTAINER_CPU_LIMIT || envConfig.CONTAINER_CPU_LIMIT || '';
export const CONTAINER_MEMORY_LIMIT = process.env.CONTAINER_MEMORY_LIMIT || envConfig.CONTAINER_MEMORY_LIMIT || '';

/**
 * Every build gets this share of the host's cores: four concurrent builds fill
 * the host, and a fifth or sixth only queues a little.
 */
export const BUILD_JOBS_HOST_SHARE = 4;

/**
 * Return the job count for `cmake --build` inside an agent container, which the
 * container receives as `CMAKE_BUILD_PARALLEL_LEVEL`, or undefined to leave that
 * variable unset.
 *
 * Every container sees all host cores, and ninja's default is the core count
 * plus two jobs per build. So coworkers that build at the same time oversubscribe
 * the host: four slang builds on a 64-core host start about 264 compile jobs, and
 * the load average reached 594. We give each build a fair share instead, the core
 * count divided by `BUILD_JOBS_HOST_SHARE` and at least 2: 16 jobs on 64 cores.
 * A build that passes its own `-j` keeps it. `CONTAINER_BUILD_JOBS` sets the
 * count explicitly, `0` leaves the variable unset (the build tool's default), and
 * any other value that is not a whole number falls back to the share.
 */
export function resolveContainerBuildJobs(raw: string | undefined, hostCpus: number): number | undefined {
  const value = raw === undefined || raw.trim() === '' ? NaN : Number(raw);
  if (Number.isInteger(value) && value >= 0) return value === 0 ? undefined : value;
  return Math.max(2, Math.floor(hostCpus / BUILD_JOBS_HOST_SHARE));
}
export const CONTAINER_BUILD_JOBS = resolveContainerBuildJobs(
  process.env.CONTAINER_BUILD_JOBS ?? envConfig.CONTAINER_BUILD_JOBS,
  os.availableParallelism(),
);

// Fork-bomb backstop. cgroups v2 counts THREADS, not processes, and Chromium is
// thread-hungry — a browsing agent with several tabs open runs into the high
// hundreds. Keep well above that; too low a cap kills the container mid-turn or
// blocks it from spawning subprocesses, and neither is reported as a PID limit.
// Empty = no cap.
export const CONTAINER_PIDS_LIMIT = process.env.CONTAINER_PIDS_LIMIT ?? envConfig.CONTAINER_PIDS_LIMIT ?? '2048';

// Egress lockdown — force all agent traffic through the selected gateway on a
// no-internet Docker network. Off by default; consumed by src/egress-lockdown.ts.
export const EGRESS_LOCKDOWN = (process.env.NANOCLAW_EGRESS_LOCKDOWN || envConfig.NANOCLAW_EGRESS_LOCKDOWN) === 'true';
export const EGRESS_NETWORK =
  process.env.NANOCLAW_EGRESS_NETWORK || envConfig.NANOCLAW_EGRESS_NETWORK || 'nanoclaw-egress';

// MCP proxy
export const MCP_PROXY_PORT = parseInt(process.env.MCP_PROXY_PORT || envConfig.MCP_PROXY_PORT || '3100', 10);
export const PROXY_BIND_HOST = os.platform() === 'linux' ? '0.0.0.0' : '127.0.0.1';

// Dashboard host/server configuration
export const DASHBOARD_PORT = parseInt(process.env.DASHBOARD_PORT || envConfig.DASHBOARD_PORT || '3737', 10);
export const DASHBOARD_SECRET = process.env.DASHBOARD_SECRET || envConfig.DASHBOARD_SECRET || '';

// Dashboard chat ingress (host-only bridge used by the standalone dashboard server)
export const DASHBOARD_INGRESS_PORT = parseInt(
  process.env.DASHBOARD_INGRESS_PORT || envConfig.DASHBOARD_INGRESS_PORT || '3738',
  10,
);
export const DASHBOARD_INGRESS_HOST = '127.0.0.1';

// GitHub webhook receiver (separate port, publicly exposed)
export const GITHUB_WEBHOOK_SECRET = process.env.GITHUB_WEBHOOK_SECRET || envConfig.GITHUB_WEBHOOK_SECRET || '';
export const GITHUB_WEBHOOK_PORT = parseInt(
  process.env.GITHUB_WEBHOOK_PORT || envConfig.GITHUB_WEBHOOK_PORT || '3841',
  10,
);
export const GITHUB_WEBHOOK_BOT_MENTION =
  process.env.GITHUB_WEBHOOK_BOT_MENTION || envConfig.GITHUB_WEBHOOK_BOT_MENTION || '@nv-slang-bot';

// Repo-owner filter for inbound GitHub deliveries. Comma-separated owner
// (org/user) names, matched case-insensitively against repository.full_name's
// owner segment. Empty allowlist = accept every owner (the default, so an
// install that never sets these is unchanged); the denylist always wins.
// Prod sets ALLOWLIST=shader-slang DENYLIST=slang-coworkers so the canonical
// router stops landing (and forwarding) deliveries for repos it never serves.
function parseOwnerList(raw: string | undefined): string[] {
  return (raw || '')
    .split(',')
    .map((s) => s.trim().toLowerCase())
    .filter((s) => s.length > 0);
}
export const GITHUB_WEBHOOK_OWNER_ALLOWLIST: string[] = parseOwnerList(
  process.env.GITHUB_WEBHOOK_OWNER_ALLOWLIST || envConfig.GITHUB_WEBHOOK_OWNER_ALLOWLIST,
);
export const GITHUB_WEBHOOK_OWNER_DENYLIST: string[] = parseOwnerList(
  process.env.GITHUB_WEBHOOK_OWNER_DENYLIST || envConfig.GITHUB_WEBHOOK_OWNER_DENYLIST,
);

// Cross-instance PR routing identifiers.
//
// `INSTANCE_SLUG` is the human-readable name of this NanoClaw install
// ('prod', 'lego', etc.). It identifies which instance owns a PR mapping
// in the central pr_session_mappings table. Allow-listed below to fail
// loud on misconfig — a typo'd slug would silently corrupt routing.
//
// Distinct from INSTALL_SLUG, which is sha1(projectRoot) and used for
// container/image namespacing. The two have different lifecycles: an
// install's directory may move (slug changes), but its identity in the
// cross-instance routing topology should not.
export const VALID_INSTANCE_SLUGS = ['prod', 'lego'] as const;
export type InstanceSlug = (typeof VALID_INSTANCE_SLUGS)[number];
function resolveInstanceSlug(): InstanceSlug | undefined {
  const raw = (process.env.INSTANCE_SLUG || envConfig.INSTANCE_SLUG || '').trim();
  if (!raw) return undefined;
  if ((VALID_INSTANCE_SLUGS as readonly string[]).includes(raw)) return raw as InstanceSlug;
  console.warn(
    `[config] INSTANCE_SLUG='${raw}' is not in the allow-list (${VALID_INSTANCE_SLUGS.join(', ')}). ` +
      `PR-mapping registrations will be skipped until this is fixed.`,
  );
  return undefined;
}
export const INSTANCE_SLUG = resolveInstanceSlug();

// Whether this instance maintains a local pr_session_mappings table.
// Defaults true on prod (canonical store) and should be set to '0' on
// non-canonical instances (lego) so registrations only flow to the
// canonical store via INTERNAL_REGISTER_URL. Without an explicit setting
// we keep the local table to avoid breaking single-instance installs.
export const PR_MAPPINGS_LOCAL = (process.env.PR_MAPPINGS_LOCAL || envConfig.PR_MAPPINGS_LOCAL || '1') !== '0';

// HMAC-signed cross-instance trust channel. INTERNAL_REGISTER_SECRET is
// shared between peer instances and used for two flows:
//
//   1. POST /internal/register-pr  — non-canonical instance writes a
//                                    mapping into the canonical store.
//   2. POST /webhook/github        — canonical router forwards a webhook
//                                    to the owning peer with the
//                                    X-Webhook-Trust=pre-validated header
//                                    (the receiver skips its filters).
//
// Distinct from GITHUB_WEBHOOK_SECRET so a leaked webhook secret cannot
// write mappings or impersonate a trusted peer. INTERNAL_REGISTER_URL
// names the canonical store endpoint when this is a non-canonical
// instance; empty otherwise.
export const INTERNAL_REGISTER_URL = process.env.INTERNAL_REGISTER_URL || envConfig.INTERNAL_REGISTER_URL || '';
export const INTERNAL_REGISTER_SECRET =
  process.env.INTERNAL_REGISTER_SECRET || envConfig.INTERNAL_REGISTER_SECRET || '';

// Map of instance_slug -> forward URL. Set on the canonical router so
// webhooks for foreign-owned PRs reach the right peer. Format:
// "lego=https://lego-host/webhook/github,other=https://...".
// Empty = forwarding disabled.
function parseForwardTargets(raw: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const entry of raw
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)) {
    const eq = entry.indexOf('=');
    if (eq <= 0) continue;
    const slug = entry.slice(0, eq).trim();
    const url = entry.slice(eq + 1).trim();
    if (slug && url) out[slug] = url;
  }
  return out;
}
export const INSTANCE_FORWARD_TARGETS = parseForwardTargets(
  process.env.INSTANCE_FORWARD_TARGETS || envConfig.INSTANCE_FORWARD_TARGETS || '',
);

// Dev-routing: forward every `issues` event (action=opened) to a peer
// instance instead of handling locally. Used while the issue-triage
// orchestrator path is still being shaped — we want issues to land in
// the dev install (lego) for testing, not in prod's orchestrator.
//
// Set the env var to a slug that ALSO appears in INSTANCE_FORWARD_TARGETS
// (so the forwarder knows where to send it). Empty/unset = local handling
// (issues go to this instance's orchestrator). PR-comment events are
// unaffected — only `issues` flows through this gate.
//
// Example on prod:
//   INSTANCE_FORWARD_TARGETS=lego=http://127.0.0.1:3843/webhook/github
//   ROUTE_ISSUES_TO=lego
//
// On lego (or any non-canonical instance), leave unset.
export const ROUTE_ISSUES_TO = (process.env.ROUTE_ISSUES_TO || envConfig.ROUTE_ISSUES_TO || '').trim();

// The bot leaves room for people on new issues (contributor standard R6).
// An issue carrying one of ISSUE_NEWCOMER_LABELS belongs to people and is never
// delivered to the orchestrator, unless a maintainer adds ISSUE_BOT_OK_LABEL,
// which hands it to the bot. Every other issue is delivered at once. The label
// lists are comma-separated and case-insensitive.
export const ISSUE_NEWCOMER_LABELS = (
  process.env.ISSUE_NEWCOMER_LABELS ||
  envConfig.ISSUE_NEWCOMER_LABELS ||
  'GoodFirstBug,HelpWanted,no-bot'
)
  .split(',')
  .map((s) => s.trim().toLowerCase())
  .filter(Boolean);
export const ISSUE_BOT_OK_LABEL = (process.env.ISSUE_BOT_OK_LABEL || envConfig.ISSUE_BOT_OK_LABEL || 'bot-ok')
  .trim()
  .toLowerCase();

// A fixer coworker opens a PR for an issue only when a maintainer asks for one:
// the maintainer adds ISSUE_FIX_REQUEST_LABEL or comments `<bot mention> fix`
// (src/db/fix-requests.ts). ISSUE_FIX_REQUEST_REPOS lists the repos where a2a.send
// refuses a fresh fixer session on an issue thread without such a request:
// `*` (the default) for every repo, `none` for no repo, or a comma-separated
// list of `owner/repo` names. Names are case-insensitive.
export const ISSUE_FIX_REQUEST_LABEL = (
  process.env.ISSUE_FIX_REQUEST_LABEL ||
  envConfig.ISSUE_FIX_REQUEST_LABEL ||
  'bot-fix'
)
  .trim()
  .toLowerCase();
export const ISSUE_FIX_REQUEST_REPOS = (process.env.ISSUE_FIX_REQUEST_REPOS || envConfig.ISSUE_FIX_REQUEST_REPOS || '*')
  .split(',')
  .map((s) => s.trim().toLowerCase())
  .filter(Boolean);

// Dev-route PR `ready_for_review` (draft→ready) events to a peer instance,
// which hands them to a PR-approver coworker. Same trust-channel mechanism as
// ROUTE_ISSUES_TO: set to a slug that ALSO appears in INSTANCE_FORWARD_TARGETS.
// Empty/unset = handle locally (deliver to the local slang-pr-approver group,
// or warn-and-drop if that group is absent).
//
// Example on prod:
//   INSTANCE_FORWARD_TARGETS=lego=http://127.0.0.1:3843/webhook/github
//   ROUTE_READY_PRS_TO=lego
//
// On lego (the consumer), leave unset so it delivers locally.
export const ROUTE_READY_PRS_TO = (process.env.ROUTE_READY_PRS_TO || envConfig.ROUTE_READY_PRS_TO || '').trim();

// Host-side CI gate for PR-approver delivery. When on, a reviewable PR
// (ready_for_review / opened / synchronize) is PARKED (pending_reviewable_prs)
// instead of immediately minting an approver session; it is released only when
// a required CI check_suite reports success for the parked head. This both
// debounces synchronize bursts (one decision on the settled head) and defers
// the (expensive) approver run until CI is actually green — replacing the
// in-session `ci_green_on_sha` self-check that was blind to Actions check-runs.
// Default OFF so existing installs are unaffected until explicitly enabled.
export const APPROVER_CI_GATE = /^(1|true|yes|on)$/i.test(
  (process.env.APPROVER_CI_GATE || envConfig.APPROVER_CI_GATE || '').trim(),
);

/**
 * Cost-cap escalation APPROVAL CARD (NanoClaw #1 cost cap, Option 2) — staged rollout.
 * OFF (default): S1 — episodes are recorded (`cost_escalation_episodes`) and rendered
 * read-only, but NO card is delivered, NO decision is actioned, and `maxBudgetUsd` is
 * not enforced. Behavior is byte-for-byte the pre-card cost cap. ON: S2 — the full
 * card + compare-and-set resolver + effect/receipt reconciler + expiry + native
 * ceiling bound activate together, acting only on episodes created after activation.
 * Default OFF so existing installs are unaffected until explicitly enabled.
 */
export const COST_APPROVAL_CARD = /^(1|true|yes|on)$/i.test(
  (process.env.COST_APPROVAL_CARD || envConfig.COST_APPROVAL_CARD || '').trim(),
);

/**
 * Agent groups permitted to append to the approval-decision ledger — the
 * `record_decision` capability, enforced at the host boundary by
 * `approval_ledger.record_decision` (src/modules/approval-ledger/guard.ts).
 *
 * Comma-separated agent-group ids and/or folders (folders match
 * case-insensitively), e.g. `slang-pr-approver,slangpy-pr-approver`.
 *
 * UNSET MEANS NO CONTAINER MAY WRITE. That is deliberate: the ledger is the
 * evidence humans use to calibrate how far to trust the approver bots, so
 * "who may write to it" is an operator decision, not something a container can
 * assert about itself. `coworker_type` is NOT accepted as the signal — the
 * same reasoning container-runner.ts already applies to the shared-bucket
 * mount ("trust ONLY is_admin, not coworker_type": an import that sets
 * coworker_type must not confer privilege).
 *
 * A denial is logged at error level naming this variable, so an install that
 * upgrades without setting it sees exactly why the ledger stopped filling.
 *
 * Read through `approvalLedgerWriters()` rather than captured at import, so a
 * value supplied via the process environment is honoured without a restart
 * ordering dependency (and so tests can set it).
 */
export function approvalLedgerWriters(): string[] {
  return (process.env.APPROVAL_LEDGER_WRITERS || envConfig.APPROVAL_LEDGER_WRITERS || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

// Which check_suite must be green to RELEASE a parked PR. Matches the suite's
// GitHub App slug (check_suite.app.slug) or, as a fallback, a substring of the
// app name — case-insensitive. This guards against the documented false-safe
// where a trivial suite (CLA/lint/CodeRabbit) goes green while the real build
// never dispatched: only the named build suite counts as "CI passed". When
// unset, ANY successful check_suite releases (loosest; not recommended for a
// repo with multiple suites). Example: CI_GATE_REQUIRED_SUITE=github-actions
export const CI_GATE_REQUIRED_SUITE = (process.env.CI_GATE_REQUIRED_SUITE || envConfig.CI_GATE_REQUIRED_SUITE || '')
  .trim()
  .toLowerCase();

// Optional precise gate: a PER-REPO check-RUN name that must be green before a
// parked PR for that repo releases (e.g. slang's `check-ci` aggregate build/test
// roll-up). The check_suite=success webhook wakes the host, but on repos where
// every Actions workflow shares one app slug, the suite alone can't distinguish
// the real build from a trivial green; check_run events aren't delivered (only
// check_suite is). So for a listed repo the host queries `gh` for the named
// check-run's conclusion at the head and releases only if it's green.
//
// Format: comma-separated `owner/repo=check-name` pairs (check names are
// case-exact and repo-specific — slang uses `check-ci`, nanoclaw uses `ci`).
// A repo NOT listed here falls back to the suite-slug gate (CI_GATE_REQUIRED_SUITE)
// — so leaving a repo out never wedges its PRs. Requires the host's `gh` CLI to
// be authenticated (read-only). Unset = suite-slug gate for all repos.
// Example: CI_GATE_REQUIRED_CHECK_RUN=shader-slang/slang=check-ci
export const CI_GATE_REQUIRED_CHECK_RUN: Record<string, string> = Object.fromEntries(
  (process.env.CI_GATE_REQUIRED_CHECK_RUN || envConfig.CI_GATE_REQUIRED_CHECK_RUN || '')
    .split(',')
    .map((pair) => pair.trim())
    .filter(Boolean)
    .map((pair) => {
      const i = pair.indexOf('=');
      return i > 0 ? [pair.slice(0, i).trim(), pair.slice(i + 1).trim()] : ['', ''];
    })
    .filter(([repo, name]) => repo && name),
);

// Global overrides for the host sweep's two stuck-container timers (see
// src/reconcile-session.ts). Raw strings: parsed and range-checked where they
// are consumed so a bad value falls back to the built-in default, not NaN.
export const ABSOLUTE_CEILING_MS_RAW =
  process.env.NANOCLAW_ABSOLUTE_CEILING_MS || envConfig.NANOCLAW_ABSOLUTE_CEILING_MS || '';
export const CLAIM_STUCK_MS_RAW = process.env.NANOCLAW_CLAIM_STUCK_MS || envConfig.NANOCLAW_CLAIM_STUCK_MS || '';

// Resolve when the listener starts so a late process override still wins.
export function getWebhookPort(): number {
  const raw = process.env.WEBHOOK_PORT || envConfig.WEBHOOK_PORT || '3000';
  const port = Number(raw);
  if (!/^[1-9]\d*$/.test(raw) || !Number.isInteger(port) || port > 65_535) {
    throw new Error(`Invalid WEBHOOK_PORT ${JSON.stringify(raw)}: expected an integer from 1 to 65535`);
  }
  return port;
}

// Loopback by default: platforms reach the port through a tunnel or reverse
// proxy on this machine, so other hosts on the network never see it. Set an
// IP address (0.0.0.0 for every interface) when the proxy runs elsewhere.
export function getWebhookHost(): string {
  const host = process.env.WEBHOOK_HOST || envConfig.WEBHOOK_HOST || '127.0.0.1';
  if (!net.isIP(host) || host.includes('%')) {
    throw new Error(
      `Invalid WEBHOOK_HOST ${JSON.stringify(host)}: expected an IP address such as 127.0.0.1 or 0.0.0.0`,
    );
  }
  return host;
}

// Timezone for scheduled tasks, message formatting, etc.
// Validates each candidate is a real IANA identifier before accepting.
function resolveConfigTimezone(): string {
  const candidates = [process.env.TZ, envConfig.TZ, Intl.DateTimeFormat().resolvedOptions().timeZone];
  for (const tz of candidates) {
    if (tz && isValidTimezone(tz)) return tz;
  }
  return 'UTC';
}
export const TIMEZONE = resolveConfigTimezone();
