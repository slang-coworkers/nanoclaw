/**
 * NanoClaw Agent Runner v2
 *
 * Runs inside a container. All message IO goes through the registered mailbox.
 *
 * Config is read from /workspace/agent/container.json (mounted RO); only TZ and
 * the gateway networking vars come from env. The session-DB paths below are the
 * exception — the host sets them per container.
 *   - SESSION_INBOUND_DB_PATH:  path to host-owned inbound DB (default: /workspace/inbound.db)
 *   - SESSION_OUTBOUND_DB_PATH: path to container-owned outbound DB (default: /workspace/outbound.db)
 *   - SESSION_HEARTBEAT_PATH:   heartbeat file path (default: /workspace/.heartbeat)
 *   - AGENT_PROVIDER: any registered provider name (default: claude). The
 *     set of registered providers is whatever `providers/index.ts` imports.
 *   - NANOCLAW_ASSISTANT_NAME: assistant name for transcript archiving
 *   - NANOCLAW_ADMIN_USER_IDS: comma-separated user IDs allowed to run admin commands
 *
 * Mount structure:
 *   /workspace/
 *     mailbox state     ← selected implementation
 *     .heartbeat        ← container touches for liveness detection
 *     outbox/           ← outbound files
 *     agent/            ← agent group folder (CLAUDE.md, container.json, working files)
 *       CLAUDE.md       ← composed project document (RO nested mount)
 *       container.json  ← per-group config (RO nested mount)
 *   /app/src/           ← shared agent-runner source (RO)
 *   /app/skills/        ← shared skills (RO)
 *   /home/node/.claude/ ← Claude SDK state + skill symlinks (RW)
 */

import path from 'path';
import { fileURLToPath } from 'url';

import { discoverAdditionalDirectories } from './additional-directories.js';
import { trustGatewayCaForChromium } from './browser-trust.js';
import { refreshPrimaryClones } from './refresh-clones.js';
import { loadConfig } from './config.js';
import { buildSystemPromptAddendum, type SessionMode } from './destinations.js';
import { getTaskSeriesId } from './db/session-routing.js';
import {
  appendMemorySection,
  memoryContextForSystemPrompt,
  SYSTEM_PROMPT_MEMORY_BUDGET_CHARS,
} from './memory/context.js';
import { ensureMemoryScaffold } from './memory/scaffold.js';
import { MEMORY_SESSION_HOOK } from './memory/session-hook.js';
import { parseMcpPolicy, serverHasAllowedTools } from './mcp-policy.js';
// Module barrel — loads registration modules, including the singular mailbox slot.
import './modules/index.js';
import { getAgentMailbox, readMailboxContext } from './mailbox/index.js';
// Providers barrel — each enabled provider self-registers on import.
// Provider skills append imports to providers/index.ts.
import './providers/index.js';
import { buildCodexMcpServer, probeCodexMcpServer } from './codex-mcp-server.js';
import { createProvider } from './providers/factory.js';
import { parseAllowedMcpTools } from './providers/claude.js';
// Provider-contracts barrel — each provider's runtime contract attaches to its
// registration on import. Provider skills append imports to
// provider-contracts/index.ts alongside the providers barrel line.
import './provider-contracts/index.js';
import { createPluginHooks } from './plugin-hooks/index.js';
import { registerProviderMemorySessionHook } from './provider-contracts/realize.js';
import { getProviderRuntimeContract, requireProviderName } from './providers/provider-registry.js';
import { assignConfiguredServer, resolvePluginServer } from './plugin-mcp.js';
import type { McpServerConfig } from './providers/types.js';
import { runPollLoop } from './poll-loop.js';
import { createStopHookRunner } from './stop-hooks.js';
import { gateScriptEnv } from './delivery-gate.js';
import { renderGpuContextLine, runGpuProbe } from './gpu-probe.js';

function log(msg: string): void {
  console.error(`[agent-runner] ${msg}`);
}

const CWD = '/workspace/agent';

async function main(): Promise<void> {
  // Load /workspace/agent/container.json once at startup. Without this call,
  // getConfig() throws on first read, leaving features like maxMessagesPerPrompt
  // stuck on the hardcoded fallback. Safe to call multiple times (memoized).
  const config = loadConfig();

  // AGENT_PROVIDER (env) still wins over container.json on this fork.
  // requireProviderName lowercases and asserts the provider is registered.
  const providerName = requireProviderName(process.env.AGENT_PROVIDER || config.provider || 'claude');
  const assistantName = process.env.NANOCLAW_ASSISTANT_NAME || config.assistantName || undefined;

  const mailbox = getAgentMailbox();
  await mailbox.start(await readMailboxContext());

  log(`Starting v2 agent-runner (provider: ${providerName})`);

  // Every provider shares one persistent memory tree, scaffolded (idempotently)
  // in the agent's host-backed workspace. Before the addendum, because the
  // memory fallback below reads the tree it creates.
  ensureMemoryScaffold();

  // The agent browser trusts only NSS, not the gateway CA env vars.
  trustGatewayCaForChromium({ log });

  // Runtime-generated system-prompt addendum: agent identity (name) plus the
  // live destinations map and session-mode (chat vs isolated task run).
  // Everything else lives in CLAUDE.md, loaded natively by Claude Code from the
  // filesystem; Codex loads it in its own provider (codex.ts:composeBaseInstructions).
  // index.ts only provides this routing addendum — CLAUDE.md ownership lives in
  // the provider. Per-group memory lives in CLAUDE.local.md (auto-loaded).
  const taskId = getTaskSeriesId();
  const sessionMode: SessionMode = taskId ? { kind: 'task', taskId } : { kind: 'chat' };
  // GPU probe: measured once per container start (bounded timeouts, never
  // fails boot), persisted to outbound.db session_state `gpu_probe` for the
  // host, and rendered as ONE Environment line in the addendum so the agent
  // knows — rather than guesses — whether it can run GPU tests.
  const gpuProbe = await runGpuProbe((key, value) => mailbox.operations.setState(key, value), log);
  const gpuLine = renderGpuContextLine(gpuProbe);
  const buildInstructions = (): string => {
    const addendum = buildSystemPromptAddendum(config.assistantName || undefined, sessionMode);
    return gpuLine ? `${addendum}\n\n${gpuLine}` : addendum;
  };

  // Discover additional directories: /workspace/extra/* (host-mounted) and
  // /workspace/agent/* subdirs with their own .claude/ (cloned repos), skipping
  // linked git worktrees so a repo's .claude/ isn't registered once per worktree
  // (that duplication thrashes the context window — see the helper's doc).
  const additionalDirectories = discoverAdditionalDirectories(['/workspace/extra', CWD], CWD);
  if (additionalDirectories.length > 0) {
    log(`Additional directories: ${additionalDirectories.join(', ')}`);
  }

  // Keep the primary clones fresh before we load their .claude/ + CLAUDE.md and
  // before any worktree is branched off them. Fast-forward only (never merge,
  // rebase, or reset — the clone is shared across all group sessions), guarded
  // by a per-clone lock plus a recency check re-taken inside that lock so a
  // group-restart's simultaneous boots don't storm the remote, and best-effort
  // (never blocks boot). See refresh-clones.ts.
  refreshPrimaryClones(additionalDirectories, { log });

  // MCP server path — bun runs TS directly; no tsc build step in-image.
  const __dirname = path.dirname(fileURLToPath(import.meta.url));
  const mcpServerPath = path.join(__dirname, 'mcp-tools', 'index.ts');

  // Build MCP servers config: nanoclaw built-in + codex stdio child + any
  // additional from host. The codex entry runs the local codex CLI as an
  // MCP child process so it can read /workspace/agent files directly when
  // it reviews — and only read: its env pins git read-only. See
  // codex-mcp-server.ts for the env/envInherit split and the git guard.
  const mcpServers: Record<string, McpServerConfig> = {
    nanoclaw: {
      command: 'bun',
      args: ['run', mcpServerPath],
      env: {
        SESSION_INBOUND_DB_PATH: process.env.SESSION_INBOUND_DB_PATH || '/workspace/inbound.db',
        SESSION_OUTBOUND_DB_PATH: process.env.SESSION_OUTBOUND_DB_PATH || '/workspace/outbound.db',
        SESSION_HEARTBEAT_PATH: process.env.SESSION_HEARTBEAT_PATH || '/workspace/.heartbeat',
        // The SDK spawns MCP children with a LITERAL env map — nothing is
        // inherited — so the policy has to be forwarded by name here or the
        // built-in server boots with no policy and (correctly, but uselessly)
        // denies everything but the transport floor.
        NANOCLAW_MCP_POLICY: process.env.NANOCLAW_MCP_POLICY || '',
        // The send_message and send_file tools run the critique gate script,
        // which reads its activation and knobs from the env (delivery-gate.ts).
        ...gateScriptEnv(process.env),
      },
    },
    codex: buildCodexMcpServer(process.env),
  };
  {
    // Say it loudly when the codex child cannot exist (see probeCodexMcpServer).
    const probe = probeCodexMcpServer();
    log(
      probe.ok
        ? `codex MCP child: ${probe.version} (${probe.detail})`
        : `ERROR codex MCP child unavailable: ${probe.version} — ${probe.detail}; mcp__codex__codex will NOT exist in this session`,
    );
  }
  // Snapshotted from the seed above, before anything configured is merged in.
  // Both merges below consult it: a seeded name denotes a runtime capability
  // (nanoclaw the mandatory message transport, codex the reasoning child), so
  // letting configuration take one would redirect that capability's whole
  // `mcp__<name>__*` namespace rather than add a server. The host refuses such
  // a name at template stamp time; this is the same refusal at the point of
  // use, because container.json is also reachable by hand and by CLI.
  const reservedServerNames: ReadonlySet<string> = new Set(Object.keys(mcpServers));

  // The spawn-time MCP policy. Read BEFORE any server is wired, because the
  // first line of enforcement is not wiring a server the policy allows nothing
  // on: a direct stdio server that was never started has no tools to deny, and
  // no wildcard-matching semantics have to be trusted to keep it that way.
  //
  // `codex` is the case that motivated this. It is a direct child process, so
  // the host MCP proxy — which used to be the ONLY thing the allow-list
  // actually configured — could never see, let alone block, a call to it.
  const mcpPolicy = parseMcpPolicy(process.env as Record<string, string | undefined>);
  log(
    mcpPolicy.restrict
      ? `MCP policy: explicit external allow-list (${mcpPolicy.origin}) — ${mcpPolicy.tools.length} tool(s); servers outside it will not be wired`
      : `MCP policy: no external restrictions (${mcpPolicy.origin})`,
  );

  // Merge additional MCP servers from host configuration
  if (process.env.NANOCLAW_MCP_SERVERS) {
    try {
      const additional = JSON.parse(process.env.NANOCLAW_MCP_SERVERS) as Record<
        string,
        { command: string; args: string[]; env: Record<string, string> }
      >;
      for (const [name, config] of Object.entries(additional)) {
        if (assignConfiguredServer(mcpServers, reservedServerNames, name, config) === 'refused-reserved') {
          log(`MCP server "${name}" refused — that name is reserved for a built-in runtime server`);
          continue;
        }
        log(`Additional MCP server: ${name} (${config.command})`);
      }
    } catch (e) {
      log(`Failed to parse NANOCLAW_MCP_SERVERS: ${e}`);
    }
  }

  // Additional MCP servers from container.json (per-instance subset). Runs
  // alongside the NANOCLAW_MCP_SERVERS loop above, which is the only transport
  // for type-level coworker-registry servers — neither replaces the other.
  for (const [name, serverConfig] of Object.entries(config.mcpServers)) {
    // Plugin-shipped servers get ${PLUGIN_ROOT}/${PLUGIN_DATA} expansion and
    // the two injected env vars; everything else passes through untouched.
    if (
      assignConfiguredServer(mcpServers, reservedServerNames, name, resolvePluginServer(serverConfig)) ===
      'refused-reserved'
    ) {
      log(`MCP server "${name}" refused — that name is reserved for a built-in runtime server`);
      continue;
    }
    log(
      serverConfig.type === 'http'
        ? `Additional MCP server: ${name} (HTTP)`
        : `Additional MCP server: ${name} (${serverConfig.command})`,
    );
  }

  // MCP proxy integration: add proxy-connected servers for allowed MCP tools
  const allowedMcpTools = parseAllowedMcpTools(process.env as Record<string, string | undefined>);
  if (allowedMcpTools.length > 0 && process.env.MCP_PROXY_URL) {
    log(
      'Using legacy MCP proxy auto-discovery from allowed tool names; prefer explicit NANOCLAW_MCP_SERVERS provisioning for HTTP MCP servers.',
    );
    // Derive which MCP servers to connect based on allowed tool prefixes
    const neededServers = new Set<string>();
    for (const tool of allowedMcpTools) {
      // Split on __ delimiter: mcp__<server>__<tool>
      const parts = tool.split('__');
      if (parts.length >= 3 && parts[0] === 'mcp' && parts[1] !== 'nanoclaw') {
        neededServers.add(parts[1]);
      }
    }

    for (const serverName of neededServers) {
      // Don't overwrite a server that's already wired (e.g. the hardcoded
      // codex stdio entry above). Auto-discovery only fills in proxy-routed
      // servers we haven't already provisioned explicitly.
      if (mcpServers[serverName]) continue;
      const baseUrl = process.env.MCP_PROXY_URL!.replace(/\/$/, '');
      const serverUrl = `${baseUrl}/mcp/${serverName}`;
      const serverConfig: Record<string, unknown> = {
        type: 'http',
        url: serverUrl,
      };
      const headers: Record<string, string> = {
        Accept: 'application/json, text/event-stream',
      };
      if (process.env.MCP_PROXY_TOKEN) {
        // Claude SDK-native: plaintext Authorization header
        headers.Authorization = `Bearer ${process.env.MCP_PROXY_TOKEN}`;
        // Codex-friendly: env-var indirection so the token isn't written
        // into ~/.codex/config.toml as plaintext. Codex emits
        // `bearer_token_env_var = "MCP_PROXY_TOKEN"` and reads from the
        // subprocess env (forwarded below) at request time.
        serverConfig.bearerTokenEnvVar = 'MCP_PROXY_TOKEN';
      }
      serverConfig.headers = headers;
      mcpServers[serverName] = serverConfig as any;
      log(`MCP proxy server: ${serverName} via ${serverUrl}`);
    }
  }

  // Drop every server the policy allows no tool on. `nanoclaw` is exempt: it
  // carries the mandatory message transport, so it is always wired and instead
  // filters itself per-tool (see mcp-tools/server.ts). Everything else — the
  // codex stdio child included — simply does not exist for this session.
  for (const name of Object.keys(mcpServers)) {
    if (name === 'nanoclaw') continue;
    if (!serverHasAllowedTools(mcpPolicy, name)) {
      delete mcpServers[name];
      log(`MCP server "${name}" withheld — the explicit allow-list names no tool on it`);
    }
  }

  const provider = createProvider(providerName, {
    assistantName,
    mcpServers,
    env: { ...process.env },
    additionalDirectories: additionalDirectories.length > 0 ? additionalDirectories : undefined,
    model: config.model,
    effort: config.effort,
    fallbackModel: config.fallbackModel,
    speed: config.speed,
  });

  // Wire the shared memory tree into the provider's native session-start
  // mechanism. Only Claude Code has one; the rest report false and get the
  // section in the system prompt instead, so `container/CLAUDE.md`'s promise
  // that memory arrives in context holds for every provider. Registration goes
  // through the contract helper so the memory capability is resolved too.
  const needsMemoryInPrompt = !registerProviderMemorySessionHook(providerName, provider, MEMORY_SESSION_HOOK);
  if (needsMemoryInPrompt) log(`Memory delivered via system prompt (${providerName}: no usable session-start hook — Claude Code clips hook output above ~10 KB)`);
  const pluginHooks = createPluginHooks(provider, providerName, CWD);

  // Re-read on every rebuild rather than caching a boot-time copy: the agent
  // edits its own memory during the session, and this string outlives the
  // container's whole life.
  const rebuild = (): string =>
    needsMemoryInPrompt
      ? appendMemorySection(buildInstructions(), memoryContextForSystemPrompt(CWD))
      : buildInstructions();
  try {
    await runPollLoop({
      provider,
      stopHooks: createStopHookRunner(provider),
      providerContract: getProviderRuntimeContract(providerName),
      providerName,
      cwd: CWD,
      memoryBudgetChars: needsMemoryInPrompt ? SYSTEM_PROMPT_MEMORY_BUDGET_CHARS : undefined,
      systemContext: { instructions: rebuild(), rebuild },
      pluginHooks,
    });
  } finally {
    await mailbox.stop();
  }
}

// Only auto-run when invoked as the entrypoint — not when imported (e.g. by
// tests that exercise the pure helpers above without booting the poll loop).
if (import.meta.main) {
  main().catch((err) => {
    log(`Fatal error: ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
  });
}
