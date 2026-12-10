/**
 * OpenAI Codex provider — wraps `codex app-server` via JSON-RPC.
 *
 * Unlike the (deprecated) @openai/codex-sdk approach, the app-server
 * protocol exposes proper session/stream semantics, native compaction, and
 * stable MCP config via ~/.codex/config.toml — which is the same mechanism
 * the standalone codex CLI uses, so the container and host share one
 * provider-integration story.
 *
 * Codex turns don't accept mid-turn input, so any `push()` is queued and drained
 * only between turns. The poll-loop reflects this: it NEVER pushes an external
 * follow-up into an in-flight codex query — it ends the query and leaves those
 * messages PENDING for the next poll to re-claim (#1360). The only things pushed
 * into a live codex query are internal corrective retries (delivery nudges) that
 * re-drive the current turn's own answer. So a drained push is always a
 * correction, never an unseen user message.
 */
import fs from 'fs';
import path from 'path';

import type { MemorySessionHookRegistration } from '../memory/session-hook.js';
import { registerProvider } from './provider-registry.js';
import type { AgentProvider, AgentQuery, McpServerConfig, ProviderEvent, ProviderOptions, QueryInput } from './types.js';
import {
  type AppServer,
  type JsonRpcNotification,
  STALE_THREAD_RE,
  attachCodexAutoApproval,
  createCodexConfigOverrides,
  initializeCodexAppServer,
  killCodexAppServer,
  notificationThreadId,
  spawnCodexAppServer,
  startCodexTurn,
  startOrResumeCodexThread,
  turnCompletedError,
  writeCodexMcpConfigToml,
} from './codex-app-server.js';

/** Default hard ceiling for a single turn. Guards against app-server wedging. */
export const DEFAULT_TURN_TIMEOUT_MS = 5 * 60 * 1000;

/** setTimeout's largest delay; a longer one fires after 1 ms. */
const MAX_TIMER_MS = 2_147_483_647;

/**
 * The turn ceiling: `CODEX_TURN_TIMEOUT_MS` when it is a positive integer,
 * else the default. An install whose turns run long builds (a job that runs
 * a full conformance build in one turn) raises it in its `.env`; an install
 * that does not set it keeps the default.
 */
export function codexTurnTimeoutMs(env: Record<string, string | undefined> | undefined): number {
  const raw = env?.CODEX_TURN_TIMEOUT_MS?.trim();
  if (!raw || !/^[0-9]+$/.test(raw)) return DEFAULT_TURN_TIMEOUT_MS;
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0 && value <= MAX_TIMER_MS ? value : DEFAULT_TURN_TIMEOUT_MS;
}

// ── System-prompt assembly ──────────────────────────────────────────────────
// Codex's app-server doesn't expand Claude Code's `@-import` syntax in
// CLAUDE.md, and doesn't auto-load CLAUDE.local.md from the working dir the
// way Claude Code does. Left alone, the agent sees only the raw import
// directives as literal text and none of the composed content — no shared
// CLAUDE.md, no module fragments, no per-group memory. We resolve both here
// so Codex (and any other non-Claude provider) gets the same effective
// system prompt the Claude provider gets natively.

/**
 * Inline `@<path>` import directives (line-anchored) with the contents of
 * the referenced file, resolved relative to `baseDir`. Recurses so imports
 * within imported files expand too. Cycles and missing files are silently
 * dropped (replaced with empty text) rather than left as raw `@path` lines,
 * which would confuse the model.
 */
export function resolveClaudeImports(content: string, baseDir: string, seen: Set<string> = new Set()): string {
  return content.replace(/^@(\S+)\s*$/gm, (_match, importPath: string) => {
    try {
      const resolved = path.resolve(baseDir, importPath);
      if (seen.has(resolved)) return '';
      if (!fs.existsSync(resolved)) return '';
      const nextSeen = new Set(seen);
      nextSeen.add(resolved);
      const imported = fs.readFileSync(resolved, 'utf-8');
      return resolveClaudeImports(imported, path.dirname(resolved), nextSeen);
    } catch {
      return '';
    }
  });
}

function readAgentAndGlobalClaudeMd(): string | undefined {
  // Per-group CLAUDE.md is composed by the host on every wake with all
  // operational content already included (spine fragments for typed
  // coworkers, slim manager body + per-project fragments for Main). No
  // separate global-body appending is needed. The /workspace/shared/
  // mount is for cross-group facts (learnings), not prompt content.
  const groupDir = '/workspace/agent';
  const groupPath = `${groupDir}/CLAUDE.md`;
  const localPath = `${groupDir}/CLAUDE.local.md`;
  const parts: string[] = [];

  if (fs.existsSync(groupPath)) {
    parts.push(resolveClaudeImports(fs.readFileSync(groupPath, 'utf-8'), groupDir));
  }
  if (fs.existsSync(localPath)) {
    parts.push(resolveClaudeImports(fs.readFileSync(localPath, 'utf-8'), groupDir));
  }

  return parts.length > 0 ? parts.join('\n\n---\n\n') : undefined;
}

/**
 * Parse YAML frontmatter from a SKILL.md or command .md file.
 * Returns { name, description } or null if the file lacks frontmatter.
 * Handles multiline YAML descriptions conservatively (quoted values,
 * continuation lines) by concatenating until the next key or fence.
 */
function parseFrontmatter(content: string): { name?: string; description?: string } | null {
  const match = content.match(/^---\s*\n([\s\S]*?)\n---/);
  if (!match) return null;
  const block = match[1];
  const result: Record<string, string> = {};
  let currentKey = '';
  for (const line of block.split('\n')) {
    const kvMatch = line.match(/^(\w[\w-]*):\s*(.*)/);
    if (kvMatch) {
      currentKey = kvMatch[1];
      let val = kvMatch[2].trim();
      // Strip surrounding quotes
      if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
        val = val.slice(1, -1);
      }
      result[currentKey] = val;
    } else if (currentKey && /^\s+\S/.test(line)) {
      // Continuation line for the current key
      result[currentKey] += ' ' + line.trim();
    }
  }
  return { name: result.name, description: result.description };
}

/** Cap individual content blocks to avoid blowing up the prompt. */
const MAX_PROJECT_CLAUDE_MD_BYTES = 8_000;

/**
 * Scan additional directories for project instructions, skills, and commands.
 * Returns a formatted string block ready for injection into baseInstructions,
 * or undefined if nothing was found.
 */
function discoverAdditionalContent(dirs: string[]): string | undefined {
  const sections: string[] = [];

  for (const dir of dirs) {
    if (!fs.existsSync(dir)) continue;
    const dirName = path.basename(dir);
    const parts: string[] = [];

    // Project CLAUDE.md + CLAUDE.local.md
    for (const name of ['CLAUDE.md', 'CLAUDE.local.md']) {
      const filePath = path.join(dir, name);
      if (!fs.existsSync(filePath)) continue;
      let content = resolveClaudeImports(fs.readFileSync(filePath, 'utf-8'), dir);
      if (content.length > MAX_PROJECT_CLAUDE_MD_BYTES) {
        content = content.slice(0, MAX_PROJECT_CLAUDE_MD_BYTES) + '\n\n[…truncated]';
      }
      parts.push(content);
    }

    // Skills: .claude/skills/*/SKILL.md
    const skillsDir = path.join(dir, '.claude', 'skills');
    const skillEntries: string[] = [];
    if (fs.existsSync(skillsDir)) {
      try {
        for (const entry of fs.readdirSync(skillsDir)) {
          const skillMd = path.join(skillsDir, entry, 'SKILL.md');
          if (!fs.existsSync(skillMd)) continue;
          try {
            const fm = parseFrontmatter(fs.readFileSync(skillMd, 'utf-8'));
            const skillName = fm?.name || entry;
            const desc = fm?.description || '(no description)';
            skillEntries.push(`- \`/${skillName}\` — ${desc}`);
          } catch { /* skip unreadable */ }
        }
      } catch { /* skip unreadable dir */ }
    }

    // Commands: .claude/commands/*.md
    const cmdsDir = path.join(dir, '.claude', 'commands');
    const cmdEntries: string[] = [];
    if (fs.existsSync(cmdsDir)) {
      try {
        for (const entry of fs.readdirSync(cmdsDir)) {
          if (!entry.endsWith('.md')) continue;
          const cmdPath = path.join(cmdsDir, entry);
          try {
            const content = fs.readFileSync(cmdPath, 'utf-8');
            const fm = parseFrontmatter(content);
            const cmdName = fm?.name || entry.replace(/\.md$/, '');
            const desc = fm?.description || content.split('\n').find((l) => l.trim().length > 0)?.slice(0, 120) || '(no description)';
            cmdEntries.push(`- \`/${cmdName}\` — ${desc}`);
          } catch { /* skip */ }
        }
      } catch { /* skip */ }
    }

    if (parts.length === 0 && skillEntries.length === 0 && cmdEntries.length === 0) continue;

    const block: string[] = [];
    block.push(`## Project: ${dirName} (${dir})`);
    if (parts.length > 0) {
      block.push('');
      block.push(parts.join('\n\n'));
    }
    if (skillEntries.length > 0) {
      block.push('');
      block.push(`### Skills from ${dirName}`);
      block.push('');
      block.push(skillEntries.join('\n'));
      block.push('');
      block.push(`Invoke by name. Full instructions: ${skillsDir}/<name>/SKILL.md`);
    }
    if (cmdEntries.length > 0) {
      block.push('');
      block.push(`### Commands from ${dirName}`);
      block.push('');
      block.push(cmdEntries.join('\n'));
      block.push('');
      block.push(`Full instructions: ${cmdsDir}/<name>.md`);
    }

    sections.push(block.join('\n'));
  }

  return sections.length > 0 ? sections.join('\n\n---\n\n') : undefined;
}

function composeBaseInstructions(
  promptAddendum: string | undefined,
  additionalDirectories?: string[],
): string | undefined {
  // If AGENTS.md symlink exists, Codex CLI natively discovers CLAUDE.md content
  // and .agents/skills/ from CWD. Skip manual injection to avoid duplication.
  const agentsMdExists = fs.existsSync('/workspace/agent/AGENTS.md');
  const claudeMd = agentsMdExists ? undefined : readAgentAndGlobalClaudeMd();
  const additionalContent =
    !agentsMdExists && additionalDirectories?.length
      ? discoverAdditionalContent(additionalDirectories)
      : undefined;
  // Always include promptAddendum (routing/session context — not discoverable from filesystem)
  const pieces = [claudeMd, additionalContent, promptAddendum].filter((s): s is string => Boolean(s));
  return pieces.length > 0 ? pieces.join('\n\n---\n\n') : undefined;
}

// ── Provider ────────────────────────────────────────────────────────────────

export class CodexProvider implements AgentProvider {
  readonly supportsNativeSlashCommands = false;
  // Fork: codex-hooks.toml posts the dashboard events, Stop included (see stop-hooks.ts).
  readonly reportsHookTelemetry = true;
  readonly followUpEndsQuery = true;

  private readonly mcpServers: Record<string, McpServerConfig>;
  private readonly model: string;
  private readonly additionalDirectories?: string[];
  private readonly turnTimeoutMs: number;

  constructor(options: ProviderOptions = {}) {
    this.mcpServers = options.mcpServers ?? {};
    this.model = (options.env?.CODEX_MODEL as string | undefined) ?? 'gpt-5.4-mini';
    this.additionalDirectories = options.additionalDirectories;
    this.turnTimeoutMs = codexTurnTimeoutMs(options.env as Record<string, string | undefined> | undefined);
  }

  // The hook is a Claude Code mechanism with no codex equivalent; returning
  // false makes the runner deliver memory through the system prompt instead.
  registerMemorySessionHook(_hook: MemorySessionHookRegistration): boolean {
    return false;
  }

  isSessionInvalid(err: unknown): boolean {
    const msg = err instanceof Error ? err.message : String(err);
    return STALE_THREAD_RE.test(msg);
  }

  query(input: QueryInput): AgentQuery {
    const pending: string[] = [];
    let waiting: (() => void) | null = null;
    let ended = false;
    let aborted = false;
    const kick = (): void => {
      waiting?.();
    };

    pending.push(input.prompt);

    const self = this;

    async function* gen(): AsyncGenerator<ProviderEvent> {
      // One app-server per query invocation. The poll-loop keeps a single
      // query active per batch of pending messages and ends it on idle, so
      // spawn-per-query matches that cadence naturally.
      writeCodexMcpConfigToml(self.mcpServers, self.additionalDirectories);
      const server = spawnCodexAppServer(createCodexConfigOverrides());
      attachCodexAutoApproval(server);

      let threadId: string | undefined = input.continuation;
      let initYielded = false;

      try {
        await initializeCodexAppServer(server);

        const threadParams = {
          model: self.model,
          cwd: input.cwd,
          sandbox: 'danger-full-access',
          approvalPolicy: 'never',
          personality: 'friendly',
          baseInstructions: composeBaseInstructions(input.systemContext?.instructions, self.additionalDirectories),
        };

        threadId = await startOrResumeCodexThread(server, threadId, threadParams);

        while (!aborted) {
          while (pending.length === 0 && !ended && !aborted) {
            await new Promise<void>((resolve) => {
              waiting = resolve;
            });
            waiting = null;
          }
          if (aborted) return;
          if (pending.length === 0 && ended) return;

          const text = pending.shift()!;

          // One turn = one channel of streaming events. Each notification
          // from the app-server yields an `activity` first (so the
          // poll-loop's idle timer stays honest) and then, where relevant,
          // an init / result / progress event.
          yield* runOneTurn(
            server,
            threadId!,
            text,
            self.model,
            input.cwd,
            () => initYielded,
            () => {
              initYielded = true;
            },
            self.turnTimeoutMs,
          );
        }
      } finally {
        killCodexAppServer(server);
      }
    }

    return {
      push: (message: string) => {
        pending.push(message);
        kick();
      },
      end: () => {
        ended = true;
        kick();
      },
      abort: () => {
        aborted = true;
        kick();
      },
      events: gen(),
    };
  }
}

// ── Per-turn event pump ─────────────────────────────────────────────────────
// Pulled out because the gen() loop above reads cleaner with it extracted,
// and because it's a natural seam for future unit tests that drive it with
// a fake notification stream.

async function* runOneTurn(
  server: AppServer,
  threadId: string,
  inputText: string,
  model: string,
  cwd: string,
  hasInit: () => boolean,
  markInit: () => void,
  turnTimeoutMs: number = DEFAULT_TURN_TIMEOUT_MS,
): AsyncGenerator<ProviderEvent> {
  // Mutable refs via object properties — TS can't track closure assignments
  // for narrowing, but property access keeps the declared type visible.
  const turnState: { error: Error | null } = { error: null };
  let resultText = '';
  let turnDone = false;

  // Buffered event queue so we can `yield` across the async notification
  // callback. Each notification pushes zero or more ProviderEvents; the
  // generator drains the buffer.
  const buffer: ProviderEvent[] = [];
  let waker: (() => void) | null = null;
  const kick = (): void => {
    waker?.();
    waker = null;
  };

  const handler = (n: JsonRpcNotification): void => {
    const method = n.method;
    const params = n.params;

    // Every inbound notification counts as activity for the poll-loop's
    // idle timer — yield before any event-specific translation so even
    // long tool executions keep the loop awake.
    buffer.push({ type: 'activity' });

    // A sub-agent the turn spawns runs on its own thread on this app-server: its
    // notifications keep the turn awake (above) but are not this turn's text,
    // init or completion.
    if (notificationThreadId(n) !== threadId) {
      kick();
      return;
    }

    switch (method) {
      case 'thread/started': {
        const thread = params.thread as { id?: string } | undefined;
        if (thread?.id && !hasInit()) {
          markInit();
          buffer.push({ type: 'init', continuation: thread.id });
        }
        break;
      }
      case 'item/agentMessage/delta': {
        const delta = params.delta as string;
        if (delta) resultText += delta;
        break;
      }
      case 'item/completed': {
        const item = params.item as { type?: string; text?: string } | undefined;
        if (item?.type === 'agentMessage' && item.text) resultText = item.text;
        break;
      }
      case 'turn/completed': {
        const failure = turnCompletedError(params);
        if (failure) turnState.error = new Error(failure);
        turnDone = true;
        break;
      }
      // Codex versions before 0.160 reported a failure with `turn/failed`.
      case 'turn/failed': {
        const e = params.error as { message?: string } | undefined;
        turnState.error = new Error(e?.message || 'Turn failed');
        turnDone = true;
        break;
      }
      case 'thread/status/changed': {
        const status = params.status as string | undefined;
        if (status) buffer.push({ type: 'progress', message: `status: ${status}` });
        break;
      }
      default:
        // Silently handle the many item/* notifications — they already
        // contributed an activity event above.
        break;
    }

    kick();
  };

  server.notificationHandlers.push(handler);

  const timer = setTimeout(() => {
    turnState.error = new Error(`Turn timed out after ${turnTimeoutMs}ms`);
    turnDone = true;
    kick();
  }, turnTimeoutMs);

  try {
    // If we yield init before turn/start, the poll-loop stores
    // continuation early and survives a mid-turn crash.
    if (!hasInit()) {
      markInit();
      buffer.push({ type: 'init', continuation: threadId });
    }

    await startCodexTurn(server, { threadId, inputText, model, cwd });

    while (true) {
      while (buffer.length > 0) {
        const ev = buffer.shift()!;
        yield ev;
      }
      if (turnDone) break;
      await new Promise<void>((resolve) => {
        waker = resolve;
      });
      waker = null;
    }

    while (buffer.length > 0) yield buffer.shift()!;

    if (turnState.error) {
      // Yield a structured error-RESULT, not a bare `type:'error'` (#1360 review,
      // MAJOR #3). The poll-loop's streaming chain handles usage/text/result but
      // NOT error, so a `type:'error'` event is only logged and then dropped —
      // the failed turn never reaches the `result` branch. That branch is where
      // codex settles cost (foldCodexCost + the ceiling hard-stop) and where the
      // a2a-bounce / error-delivery / ack paths live. Routing a failure through
      // `result` (isError:true) makes a turn that wrote chargeable token_count
      // rows and then failed settle its spend and hard-stop if it crossed the
      // ceiling, instead of leaving costStopRequested false and admitting another
      // turn. `retryable` is dropped: it was always false here, and an a2a edge
      // now gets its retry/bounce decision from classifyTurnError on the result.
      // The notice goes in `error`, not `text`: chat delivery now takes ONLY the
      // provider's dedicated error field, so unwrapped model output and raw
      // diagnostics stay private (same contract claude.ts follows). Folding it
      // into `text` would leave a codex failure with no deliverable notice.
      yield { type: 'result', text: null, isError: true, error: turnState.error.message };
      return;
    }

    yield { type: 'result', text: resultText || null };
  } finally {
    clearTimeout(timer);
    const idx = server.notificationHandlers.indexOf(handler);
    if (idx >= 0) server.notificationHandlers.splice(idx, 1);
  }
}

registerProvider('codex', (opts) => new CodexProvider(opts));
