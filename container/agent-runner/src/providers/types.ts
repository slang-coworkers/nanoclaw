import type { MemorySessionHookRegistration } from '../memory/session-hook.js';
import type { PluginHooks } from '../plugin-hooks/index.js';

/**
 * A speed tier name. The vocabulary is provider-declared (the host validates
 * `--speed` against the provider's `inference.speedTiers`), so this is an
 * opaque token here; a provider reacts to the names it declared and ignores
 * the rest.
 */
export type ProviderSpeed = string;

export interface AgentProvider {
  /**
   * Register shared memory through the provider's native session-start
   * mechanism. `memory` is the contract's resolved memory capability (core
   * calls the contract's `memory` function with the hook, or takes its
   * declared constant, and passes the result); absent for providers without
   * a contract or without a memory capability.
   */
  readonly emitsMidTurnText?: boolean;
  /**
   * True when the provider's own harness runs the Stop hooks of the group's
   * settings.json (the Claude Agent SDK does). For every other provider the
   * runner runs them at each turn result (stop-hooks.ts).
   */
  readonly runsSettingsStopHooks?: boolean;
  /**
   * True when the provider posts its own dashboard hook events (Codex, through
   * codex-hooks.toml). The runner then skips the settings.json telemetry hook
   * when it runs the Stop hooks, so the dashboard sees one Stop per turn.
   */
  readonly reportsHookTelemetry?: boolean;
  /**
   * True when the provider's `usage` events carry the spend of every turn:
   * `modelUsage` for Claude, `turnTokens` for OpenCode and Pi. The cost cap
   * meters these providers, and Codex, whose spend the runner reads from its
   * rollout files.
   */
  readonly reportsTurnAccounting?: boolean;
  /**
   * True when a message that arrives during a turn ends the running query
   * instead of joining it. The poll loop re-claims the message after the
   * turn's cost settle, so a hard stop at the turn boundary cannot leave it
   * acknowledged with no answer (Codex, OpenCode, Pi).
   */
  readonly followUpEndsQuery?: boolean;

  /**
   * Register shared memory through the provider's native session-start
   * mechanism. Returns whether the provider has one: `false` means the runner
   * must deliver memory some other way (it falls back to the system prompt),
   * so a provider without a session-start mechanism is a no-op that returns
   * false, never a silent one.
   *
   * `memory` is the contract-resolved payload the provider-contract realizer
   * hands through (`provider-contracts/realize.ts`); the boolean return is this
   * fork's, and the poll-loop reads it to choose the system-prompt fallback, so
   * it outlives upstream's `void`.
   */
  registerMemorySessionHook(hook: MemorySessionHookRegistration, memory?: unknown): boolean;

  /**
   * Optional. Called by the poll-loop after each completed exchange (a
   * result, a wrapping retry, or an error). Providers whose harness keeps no
   * on-disk transcript implement this to persist exchanges themselves (e.g.
   * markdown into the agent's `conversations/` dir); providers that persist
   * and archive their own transcript (e.g. the Claude Agent SDK's `.jsonl`)
   * omit it. Best-effort: the loop catches and logs anything it throws. The
   * Contractless providers implement this directly. For a declared
   * core-owned archive, the factory replaces it with the core executor while
   * the provider implementation remains an old-core compatibility fallback.
   */
  onExchangeComplete?(exchange: ProviderExchange): void;

  /**
   * Optional. Run the plugins' PreToolUse and PostToolUse hooks around every
   * tool call. The poll loop runs the other events, but only for a provider
   * that has this: a plugin gets all of its hooks or none.
   */
  registerPluginHooks?(hooks: PluginHooks): void;

  /** Start a new query. Returns a handle for streaming input and output. */
  query(input: QueryInput): AgentQuery;

  /**
   * True if the given error indicates the stored continuation is invalid
   * (missing transcript, unknown session, etc.) and should be cleared.
   */
  isSessionInvalid(err: unknown): boolean;

  /**
   * Optional pre-resume maintenance. Given the stored continuation token,
   * decide whether its backing transcript has grown too large or too old to
   * resume cheaply. Return a non-null reason string to tell the caller to drop
   * the continuation and start a fresh session (the provider archives any
   * recoverable summary first); return null to keep resuming.
   *
   * Provider-internal: only the provider knows its transcript format. This
   * guards the cold-resume failure mode: a long-lived hub session accumulates
   * days of history — including base64 image blocks the agent Read — and the
   * SDK reloads the whole .jsonl on every resume. Past a threshold the first
   * turn alone can exceed the host's idle ceiling, so the container is killed
   * before it ever replies. Providers without an on-disk transcript omit this.
   */
  maybeRotateContinuation?(continuation: string, cwd: string): string | null;

  /**
   * The cumulative per-model usage the provider's SDK will RESTORE when it
   * resumes `continuation` (Claude: the last `cost-state` entry of the session
   * transcript). Read before the query starts, so the cost backstop can
   * difference the first result exactly. Null when unknown.
   */
  readRestoredUsage?(continuation: string): Record<string, UsageAccountingModel> | null;

  /**
   * Optional. True if `query()` will leave this continuation behind and start
   * a new session on its own. Read-only; plugin SessionStart hooks depend on it.
   */
  startsNewSession?(continuation: string): boolean;
}

/** One prompt/result round-trip, as reported to `onExchangeComplete`. */
export interface ProviderExchange {
  /** The user prompt this exchange answers (never an internal retry nudge). */
  prompt: string;
  result: string | null;
  /** Continuation/thread id in effect for the exchange, if any. */
  continuation?: string;
  status: 'completed' | 'undelivered' | 'error';
}

/**
 * Options passed to provider constructors. Fields are common to most
 * providers; individual providers may ignore any they don't need.
 */
export interface ProviderOptions {
  assistantName?: string;
  mcpServers?: Record<string, McpServerConfig>;
  env?: Record<string, string | undefined>;
  additionalDirectories?: string[];
  /**
   * Model alias (`sonnet`, `opus`, `haiku`) or full model ID. Passed through
   * to the underlying SDK. If omitted, the SDK default is used.
   */
  model?: string;
  /**
   * Reasoning effort (`'low' | 'medium' | 'high' | 'xhigh' | 'max'`). Passed
   * through to the underlying SDK. If omitted, the SDK default is used.
   */
  effort?: string;
  /**
   * Fallback model to use when the primary model is unavailable (429/503).
   * Passed through to the underlying SDK.
   */
  fallbackModel?: string;
  /**
   * Provider-declared speed tier (`standard` or `fast` for Claude). A provider
   * maps `fast` onto its own fast serving tier when it has one; `standard`
   * keeps the provider default; a tier it did not declare never reaches it.
   */
  speed?: ProviderSpeed;
}

export interface QueryInput {
  /** Initial prompt (already formatted by agent-runner). */
  prompt: string;

  /**
   * Opaque continuation token from a previous query. The provider decides
   * what this means (session ID, thread ID, nothing at all).
   */
  continuation?: string;

  /** Working directory inside the container. */
  cwd: string;

  /**
   * System context to inject. Providers translate this into whatever their
   * SDK expects (preset append, full system prompt, per-turn injection…).
   */
  systemContext?: {
    instructions?: string;
  };

  /**
   * Per-turn spend ceiling in USD (the Tier-2 cost ceiling's remaining headroom).
   * A provider that supports it (Claude → `maxBudgetUsd`) ends the in-flight query
   * once this turn's cost reaches it — a SOFT brake on runaway spend. Best-effort:
   * the SDK checks between calls, so a turn may overshoot by ≤ one in-flight call;
   * `recordTurnCost` remains the canonical spend basis and the sole close decider.
   * Undefined = no applicable ceiling (disabled, no ceiling, or an immortal group,
   * which is never hard-stopped).
   */
  maxBudgetUsd?: number;

  /**
   * The consumer meters this query's spend. A provider may skip usage-only
   * work (Claude: the SubagentStop transcript read) when false.
   */
  usageTracking?: boolean;
}

/** One model's cumulative usage (`result.modelUsage[model]`). */
export interface UsageAccountingModel {
  inputTokens?: number;
  outputTokens?: number;
  cacheReadInputTokens?: number;
  cacheCreationInputTokens?: number;
  costUSD?: number;
}

/**
 * One model's token totals for ONE turn, from a provider that reports each
 * turn's own usage (OpenCode, Pi). Input is net of cache and output includes
 * reasoning, the convention of the cost ledger's `CostEvent`.
 */
export interface TurnModelTokens {
  /** The model that served the calls, as the provider names it (`nvidia/zai-org/glm-5.3`). */
  model: string;
  inputTokens: number;
  outputTokens: number;
  /** Informational: already inside `outputTokens`. */
  reasoningTokens: number;
  cacheReadTokens: number;
  cacheWriteTokens: number;
}

/** Per-turn accounting payload — the `usage` event's fields, also attached to `result`. */
export type UsageAccounting = Omit<Extract<ProviderEvent, { type: 'usage' }>, 'type'>;

/**
 * MCP server config — stdio OR streamable HTTP.
 *
 * The shape accepts Claude Agent SDK native fields (`type`, `headers`) AND
 * codex-friendly fields (`bearerTokenEnvVar`, `envHttpHeaders`) so the same
 * record can be passed to either provider. Each provider picks the fields
 * it understands; codex's serializer prefers env-var indirection over
 * plaintext headers when both are present.
 */
export type McpServerConfig =
  | {
      /** stdio transport */
      type?: 'stdio';
      command: string;
      args?: string[];
      env?: Record<string, string>;
      /**
       * Env-var names to forward by NAME (not value) to the subprocess.
       * Codex's TOML writer emits `env_vars = [...]`; codex-cli resolves
       * each name from its own process env at spawn time — so secrets
       * (OneCLI proxy bearer in HTTPS_PROXY, API keys) never land in
       * `~/.codex/config.toml`. Providers without TOML-style name
       * indirection (Claude SDK, OpenCode) resolve names to values from
       * `process.env` before handing the child's env map to the SDK;
       * those providers keep secrets in-process only, never on disk.
       */
      envInherit?: string[];
      /**
       * Container-side root of the plugin this server shipped in, recorded by
       * the host at stamp time. Consumed (and stripped) by plugin-mcp.ts,
       * which expands ${PLUGIN_ROOT}/${PLUGIN_DATA} and injects both env vars
       * before the config reaches a provider.
       */
      pluginRoot?: string;
      /**
       * Working directory for the server process. By the time a provider sees
       * it, plugin-mcp.ts has resolved it to an absolute container path.
       * A provider whose runtime cannot set a spawn directory must shim it
       * (cwd-shim.ts) or drop it — never launch in the wrong directory.
       */
      cwd?: string;
    }
  | {
      /** http (streamable) transport */
      type: 'http'; // Claude SDK requires literal; codex ignores
      url: string;
      /** Claude-SDK-native static headers (e.g. {Authorization: 'Bearer XYZ'}) */
      headers?: Record<string, string>;
      /** Codex-only: env-var name to read a Bearer token from at request time. */
      bearerTokenEnvVar?: string;
      /** Codex-only: header-name → env-var-name indirection. */
      envHttpHeaders?: Record<string, string>;
      /** Codex-only: static headers. If absent, `headers` is used as a fallback. */
      httpHeaders?: Record<string, string>;
    };

export interface AgentQuery {
  /** Push a follow-up message into the active query. */
  push(message: string): void;

  /** Signal that no more input will be sent. */
  end(): void;

  /**
   * True once the query takes no more input. Optional: without it, a follow-up
   * that races the close is claimed and waits for the host's claim sweep.
   */
  readonly closed?: boolean;

  /** Output event stream. */
  events: AsyncIterable<ProviderEvent>;

  /** Force-stop the query. */
  abort(): void;

  /**
   * Accounting events the provider has received but not yet yielded (Claude:
   * subagent final usage queued by the SubagentStop hook). The consumer drains
   * them when it stops reading early (a cost hard stop), so they are charged.
   */
  drainPendingUsage?(): ProviderEvent[];

  /**
   * Hard teardown: terminate whatever runs the query (e.g. the SDK's CLI
   * process). Used only after the caller has stopped reading `events` because
   * the stream never closed. Optional; providers without a process omit it.
   */
  kill?(): void;
}

export type ProviderEvent =
  | { type: 'init'; continuation: string }
  /**
   * A completed turn. `isError` marks a failed turn and prevents retries.
   * `text` is model output; `error` is an optional user-facing provider error
   * (e.g. a billing/quota notice), kept separate from model scratchpad and
   * raw diagnostics. Failures without `error` receive a generic notice.
   * `maxBudgetExceeded` marks the SDK's own max-budget stop (Claude result
   * subtype `error_max_budget_usd`): the query's fixed budget is spent.
   * `unansweredInputs`: inputs pushed into this query that no completed turn
   * has consumed yet, exact from the provider's own echo (Claude
   * `user_message_uuids`; queued sends may fold into one turn). Absent when the
   * result echoes none of this query's inputs.
   * `answeredInputs` counts the inputs (prompt and pushes, oldest first) this
   * result answers when it is more than one: a provider that folds pushes
   * into the running turn reports them here. Absent means one.
   */
  | {
      type: 'result';
      text: string | null;
      isError?: boolean;
      error?: string;
      maxBudgetExceeded?: boolean;
      unansweredInputs?: number;
      answeredInputs?: number;
      /**
       * The turn's accounting, when the provider has any. The consumer settles it
       * at the START of result handling — before delivery or acks can throw — and
       * the `usage` event that follows only logs it.
       */
      accounting?: UsageAccounting;
    }
  /**
   * An assistant text segment emitted mid-turn (e.g. between tool calls).
   * The SDK's final `result` carries only the LAST assistant text, so a
   * complete <message to="..."> block composed before a trailing tool call
   * never reaches the result event. For providers declaring
   * `textDelivery: 'mid-turn-complete'`, the poll-loop scans these segments for closed
   * message blocks and delivers them as they are emitted (chat runs only,
   * with cross-segment assembly of split blocks); the final result never
   * delivers content — repeats are inert there, and an undelivered turn
   * gets the wrap-nudge instead.
   */
  | { type: 'text'; text: string }
  | { type: 'error'; message: string; retryable: boolean; classification?: string }
  // `task` marks background-subagent lifecycle: 'started' when the SDK spawned one,
  // 'finished' when its task_notification arrived. The poll loop counts them so an
  // idle main agent waiting on subagents is not mistaken for a dead query.
  | { type: 'progress'; message: string; task?: 'started' | 'finished' }
  | { type: 'file'; path: string }
  /**
   * Per-turn usage accounting. Emitted once after a turn completes when the
   * underlying provider surfaces token/cost numbers. Lets the poll-loop log
   * a structured line per turn (grep/aggregate for perf investigations).
   * Fields mirror the Anthropic usage shape; providers that don't know a
   * value (e.g. Codex doesn't separate cache tiers) pass 0 rather than omit.
   */
  | {
      type: 'usage';
      inputTokens: number;
      outputTokens: number;
      cacheCreationInputTokens: number;
      cacheReadInputTokens: number;
      ephemeral1hInputTokens: number;
      ephemeral5mInputTokens: number;
      durationMs: number;
      totalCostUsd: number;
      numTurns: number;
      sessionId: string | null;
      /**
       * The SDK's per-model totals (`result.modelUsage`): every call through the
       * query pipeline — main loop, Task subagents, compaction, Claude Code's
       * helper calls. CUMULATIVE per SDK session (across turns, and restored on
       * resume), so a consumer must difference it. Absent when the provider has
       * none. The token fields above are main-loop-only and per turn.
       */
      modelUsage?: Record<string, UsageAccountingModel>;
      /**
       * This turn's own per-model token totals, from a provider that reports
       * per turn rather than cumulatively (OpenCode, Pi). The poll loop prices
       * and charges them (`settleTurnTokens`). Present, possibly empty, on every
       * turn of such a provider, so the turn-boundary hard stop always runs.
       */
      turnTokens?: TurnModelTokens[];
      /** The turn's `result` was an error (e.g. `error_max_budget_usd`, a crash). */
      isError?: boolean;
    }
  /**
   * PER-MESSAGE usage — one per report of an API call's usage, carrying the
   * wire id that identifies the call.
   *
   * This is the cost-cap's primary accounting basis (issue #1327). The stream
   * emits one assistant message per CONTENT BLOCK (thinking / text / tool_use
   * are separate messages) and every block of one API response repeats the same
   * `message.id` and the same usage — the `message_start` SNAPSHOT, whose
   * `output_tokens` is only what was generated before the first block closed.
   * The call's FINAL usage arrives later as a second report for the same id
   * (`final: true`): from the stream's `message_delta` for the main thread, and
   * from the subagent transcript (`SubagentStop`) for a Task subagent.
   *
   * `messageId` is the dedup key. A consumer MUST charge an id at most once in
   * total — the first report, then only the increase a later report adds (see
   * `recordMessageCost` in poll-loop.ts) — and MUST NOT charge an event whose id
   * is null (it cannot be deduplicated).
   *
   * `model` is the model that actually served THIS message, which is not
   * necessarily the configured one (fallback model, a subagent on a cheaper
   * model, …). Providers that cannot supply a value pass undefined and the
   * consumer falls back to the configured model.
   */
  | {
      type: 'message_usage';
      /** Wire message id — the dedup key. Null when the provider has none. */
      messageId: string | null;
      /** Model that served this message; undefined → consumer uses the configured one. */
      model: string | undefined;
      inputTokens: number;
      outputTokens: number;
      cacheCreationInputTokens: number;
      cacheReadInputTokens: number;
      ephemeral1hInputTokens: number;
      ephemeral5mInputTokens: number;
      /** True when this message was produced by a Task-tool subagent. */
      isSubagent: boolean;
      /** This report carries the call's FINAL usage (not the block snapshot). */
      final?: boolean;
      /**
       * When the call completed, if the source knows (a transcript entry's
       * timestamp). Used only to tell whether the SDK's turn totals already
       * counted a call first reported after that turn's result.
       */
      callTs?: string;
    }
  /**
   * A genuine assistant message the provider could NOT attach per-message
   * `usage` to. Distinct from `message_usage` with a null id (usage present,
   * id absent): here there is no usage at all, so there is nothing to price
   * per-message. The consumer must treat the turn as degraded and settle from
   * the end-of-turn aggregate `usage` event — otherwise a turn that mixes
   * usage-bearing and usage-less assistant messages would look fully accounted
   * (some message priced, no explicit gap) and skip the fallback, making the
   * usage-less message's spend free. Empirically the Claude SDK attaches usage
   * to every assistant message, so this is a money-safe guard, not a hot path.
   */
  | { type: 'message_missing_usage'; isSubagent: boolean }
  /**
   * Liveness signal. Providers MUST yield this on every underlying SDK
   * event (tool call, thinking, partial message, anything) so the
   * poll-loop's idle timer stays honest during long tool runs.
   */
  | { type: 'activity' };
