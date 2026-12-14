import { randomBytes } from 'crypto';

import { OUTPUT_LIMIT_FINISH } from './opencode-output-limit.js';
import { retryableModelError } from './opencode-retry.js';
import { TurnTokenTally } from './turn-accounting.js';
import type { TurnModelTokens } from './types.js';

export interface OpenCodeEvent {
  type: string;
  properties: Record<string, unknown>;
}

export interface OpenCodeMessage {
  info: {
    id: string;
    role: string;
    parentID?: string;
    summary?: boolean;
    error?: unknown;
    /** Why an assistant step ended: `stop`, `tool-calls`, `length` (cut off at the output token limit), … */
    finish?: string;
    time: { created: number; completed?: number };
    /** The model that served an assistant message. */
    modelID?: string;
    /** An assistant message's tokens: input net of cache, and output WITHOUT reasoning. */
    tokens?: { input?: number; output?: number; reasoning?: number; cache?: { read?: number; write?: number } };
  };
  parts: Array<{ id: string; type: string; text?: string; ignored?: boolean }>;
}

export interface OpenCodeTurnResult {
  text: string | null;
  isError?: boolean;
  /** The turn's tokens by model, subagent sessions included. */
  tokens: TurnModelTokens[];
  /** The native error that ended a failed turn (the assistant message's `error`), for the retry decision. */
  error?: unknown;
  /** True when the turn's last step was cut off at the output token limit (opencode-output-limit.ts). */
  truncated?: boolean;
}

/** The configured model as OpenCode's prompt API names it. */
export interface OpenCodePromptModel {
  providerID: string;
  modelID: string;
}

export interface OpenCodeSessionClient {
  create(params?: { signal?: AbortSignal }): Promise<{ data?: { id?: string }; error?: unknown }>;
  prompt(params: {
    path: { id: string };
    body: { messageID: string; parts: unknown[]; model?: OpenCodePromptModel };
    signal?: AbortSignal;
  }): Promise<{ data?: OpenCodeMessage; error?: unknown }>;
  messages(params: {
    path: { id: string };
    query: { limit: number };
    signal?: AbortSignal;
  }): Promise<{ data?: OpenCodeMessage[]; error?: unknown }>;
  abort(params: { path: { id: string }; signal?: AbortSignal }): Promise<{ error?: unknown }>;
}

/** One eager reader per runtime; no parked per-turn iterator can eat a later event. */
export class OpenCodeEventPump {
  readonly ready: Promise<void>;
  lastEventAt = Date.now();
  failure?: Error;
  private listeners = new Set<(event?: OpenCodeEvent) => void>();
  private parents = new Map<string, string | undefined>();
  private lastSeen = new Map<string, number>();

  constructor(stream: AsyncGenerator<OpenCodeEvent, void, void>, onEvent: (event: OpenCodeEvent) => void) {
    let connected!: () => void;
    let reject!: (error: Error) => void;
    this.ready = new Promise<void>((resolve, fail) => {
      connected = resolve;
      reject = fail;
    });
    // Initialization may fail before a caller reaches ready. Keep the rejection observed.
    void this.ready.catch(() => {});
    void (async () => {
      try {
        for await (const event of stream) {
          this.lastEventAt = Date.now();
          if (event.type === 'server.connected') connected();
          if (event.type === 'session.created' || event.type === 'session.updated') {
            const info = event.properties.info as { id?: string; parentID?: string } | undefined;
            if (info?.id) this.parents.set(info.id, info.parentID);
          }
          const record = (event.properties.info ?? event.properties.part ?? event.properties) as {
            sessionID?: string;
          };
          if (record.sessionID) this.lastSeen.set(record.sessionID, this.lastEventAt);
          onEvent(event);
          for (const listener of this.listeners) listener(event);
        }
        throw new Error('OpenCode event stream ended unexpectedly');
      } catch (error) {
        this.failure = new Error(
          `OpenCode event stream failed: ${error instanceof Error ? error.message : String(error)}`,
        );
        reject(this.failure);
        for (const listener of this.listeners) listener();
      }
    })();
  }

  listen(listener: (event?: OpenCodeEvent) => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  /** The subagent sessions under `ancestor` (at any depth) that had an event at or after `since`. */
  activeDescendants(ancestor: string, since: number): string[] {
    return [...this.lastSeen]
      .filter(([id, at]) => at >= since && id !== ancestor && this.belongsTo(id, ancestor))
      .map(([id]) => id);
  }

  belongsTo(sessionId: string | undefined, ancestor: string): boolean {
    for (let depth = 0; sessionId && depth < 32; depth++) {
      if (sessionId === ancestor) return true;
      sessionId = this.parents.get(sessionId);
    }
    return false;
  }
}

/**
 * Return the id of the tool call `part` and whether it is running, or undefined
 * when `part` is not a tool call. OpenCode sends no event while a tool runs; an
 * MCP tool's progress notifications stay inside its MCP client. So the turn
 * reads a running tool call as work in progress, and gives it the tool budget
 * (`toolMs`) instead of the idle budget.
 */
function runningToolCall(part: unknown): { id: string; running: boolean } | undefined {
  const p = part as { id?: unknown; type?: unknown; state?: { status?: unknown } } | undefined;
  if (p?.type !== 'tool' || typeof p.id !== 'string') return undefined;
  return { id: p.id, running: p.state?.status === 'running' };
}

const turns = new WeakMap<object, Promise<void>>();

/** The native server joins concurrent calls to one run; queue them here instead. */
export async function acquireOpenCodeTurn(runtime: object, signal: AbortSignal): Promise<() => void> {
  const previous = turns.get(runtime) ?? Promise.resolve();
  let release!: () => void;
  const current = new Promise<void>((resolve) => {
    release = resolve;
  });
  const tail = previous.then(() => current);
  turns.set(runtime, tail);
  let cancel!: () => void;
  const cancelled = new Promise<never>((_, reject) => {
    cancel = () => reject(new Error('OpenCode query aborted'));
    signal.addEventListener('abort', cancel, { once: true });
    if (signal.aborted) cancel();
  });
  try {
    await Promise.race([previous, cancelled]);
  } catch (error) {
    release();
    throw error;
  } finally {
    signal.removeEventListener('abort', cancel);
  }
  return release;
}

let idCounter = 0;
/**
 * Return a new OpenCode id for `prefix` (`msg` for a message, `prt` for a
 * part) in OpenCode's ascending format: a 12-hex time and counter, then 14
 * base62 characters. OpenCode orders a message's parts by id, so an id made
 * at `timestamp` sorts after every id OpenCode made before that millisecond.
 */
export function createOpenCodeId(prefix: 'msg' | 'prt', timestamp = Date.now()): string {
  const time = (BigInt(timestamp) * 4096n + BigInt(idCounter++ % 4096)) & ((1n << 48n) - 1n);
  const alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
  const suffix = Array.from(randomBytes(14), (byte) => alphabet[byte % alphabet.length]).join('');
  return `${prefix}_${time.toString(16).padStart(12, '0')}${suffix}`;
}

export function createOpenCodeMessageId(): string {
  return createOpenCodeId('msg');
}

export function openCodeError(error: unknown): Error {
  return new Error(`OpenCode prompt failed: ${JSON.stringify(error)}`);
}

export async function boundedOpenCodeCall<T>(
  call: (signal: AbortSignal) => Promise<T>,
  signal?: AbortSignal,
  timeout = 10_000,
): Promise<T> {
  const controller = new AbortController();
  const forward = () => controller.abort(signal?.reason);
  signal?.addEventListener('abort', forward, { once: true });
  if (signal?.aborted) forward();
  const timer = setTimeout(() => controller.abort(new Error('OpenCode control request timed out')), timeout);
  let reject!: (error: Error) => void;
  const cancelled = new Promise<never>((_, fail) => {
    reject = fail;
  });
  const cancel = () => reject(controller.signal.reason ?? new Error('OpenCode query aborted'));
  controller.signal.addEventListener('abort', cancel, { once: true });
  if (controller.signal.aborted) cancel();
  try {
    return await Promise.race([call(controller.signal), cancelled]);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', forward);
    controller.signal.removeEventListener('abort', cancel);
  }
}

export async function* executeOpenCodeTurn(options: {
  runtime: object;
  client: OpenCodeSessionClient;
  pump: OpenCodeEventPump;
  sessionId: string;
  parts: unknown[];
  /** Sent with every prompt: a resumed session otherwise keeps the model it was created with. */
  model?: OpenCodePromptModel;
  signal: AbortSignal;
  silenceMs: number;
  idleMs: number;
  /** The idle budget while a tool call runs, when longer than `idleMs` (see runningToolCall). */
  toolMs?: number;
  prepare?(): void | Promise<void>;
  discard(): void;
}): AsyncGenerator<
  { type: 'activity' } | { type: 'text'; text: string } | { type: 'error'; message: string; retryable: boolean },
  OpenCodeTurnResult
> {
  const { client, pump, sessionId, signal } = options;
  const release = await acquireOpenCodeTurn(options.runtime, signal);
  const request = new AbortController();
  let started = false;
  let promptRequest: ReturnType<OpenCodeSessionClient['prompt']> | undefined;
  let completedResponse = false;
  let streamSilent = false;
  let failure: Error | undefined;
  let activity = false;
  let lastActivityAt = Date.now();
  const runningTools = new Set<string>();
  const idleBudget = () => (runningTools.size > 0 ? Math.max(options.idleMs, options.toolMs ?? 0) : options.idleMs);
  let wake: (() => void) | undefined;
  const fail = (error: Error) => {
    failure ??= error;
    wake?.();
  };
  const cancelled = () => fail(new Error('OpenCode query aborted'));
  signal.addEventListener('abort', cancelled, { once: true });
  const unlisten = pump.listen((event) => {
    if (!event) return fail(pump.failure!);
    const properties = event.properties;
    const record = (properties.info ?? properties.part ?? properties) as { sessionID?: string };
    if (!pump.belongsTo(record.sessionID, sessionId)) return;
    // Error/idle events can belong to an earlier run or recoverable compaction.
    // Native execution also owns retry policy; retry status is activity, not
    // an independent limit that can cut off a recoverable native request.
    // Only the synchronous response determines whether this turn succeeded.
    if (event.type === 'session.idle' || event.type === 'session.error') return;
    const tool = event.type === 'message.part.updated' ? runningToolCall(properties.part) : undefined;
    if (tool?.running) runningTools.add(tool.id);
    else if (tool) runningTools.delete(tool.id);
    activity = true;
    lastActivityAt = Date.now();
    wake?.();
  });
  const timer = setInterval(
    () => {
      if (Date.now() - pump.lastEventAt >= options.silenceMs) {
        streamSilent = true;
        fail(new Error(`OpenCode event stream silent for ${options.silenceMs}ms; server dropped`));
      } else if (Date.now() - lastActivityAt >= idleBudget()) {
        fail(new Error(`OpenCode turn produced no activity for ${idleBudget()}ms; aborted`));
      }
    },
    Math.min(5000, options.silenceMs, options.idleMs),
  );
  let turnStartedAt: number | undefined;
  try {
    if (signal.aborted) cancelled();
    await boundedOpenCodeCall(() => pump.ready, signal);
    if (pump.failure) throw pump.failure;
    const prior = await boundedOpenCodeCall(
      (signal) => client.messages({ path: { id: sessionId }, query: { limit: 100 }, signal }),
      signal,
    );
    if (prior.error) throw openCodeError(prior.error);
    if (failure) throw failure;
    await options.prepare?.();
    if (failure) throw failure;
    const messageId = createOpenCodeMessageId();
    turnStartedAt = Date.now();
    let response: Awaited<ReturnType<OpenCodeSessionClient['prompt']>> | undefined;
    let finished = false;
    started = true;
    promptRequest = client.prompt({
      path: { id: sessionId },
      body: { messageID: messageId, parts: options.parts, ...(options.model ? { model: options.model } : {}) },
      signal: request.signal,
    });
    void promptRequest.then(
      (value) => {
        response = value;
        finished = true;
        completedResponse = true;
        wake?.();
      },
      (error) => {
        fail(error instanceof Error ? error : new Error(String(error)));
      },
    );
    while (!finished && !failure) {
      if (activity) {
        activity = false;
        yield { type: 'activity' };
        continue;
      }
      await new Promise<void>((resolve) => {
        wake = resolve;
      });
      wake = undefined;
    }
    if (failure) throw failure;
    if (response?.error) throw openCodeError(response.error);
    if (!response?.data) throw new Error('OpenCode prompt returned no completed assistant');
    const turnText = await reconcileOpenCodeTurn(
      client,
      sessionId,
      messageId,
      response.data,
      new Set((prior.data ?? []).map((m) => m.info.id)),
      signal,
    );
    // Each assistant message of the turn is one text event, as the Claude SDK
    // emits them, and the result carries the final message only (the provider
    // contract). The poll loop delivers <message> blocks from the text events,
    // so a block from an earlier step still goes out, and the narration of the
    // earlier steps never becomes the turn's answer.
    for (const text of turnText.segments) yield { type: 'text', text };
    const tally = new TurnTokenTally();
    for (const message of turnText.assistants) addOpenCodeTokens(tally, message);
    await addSubagentTokens(client, pump, sessionId, turnStartedAt, tally, signal);
    const tokens = tally.rows();
    if (response.data.info.error) {
      const error = response.data.info.error;
      const message = openCodeError(error).message;
      yield { type: 'error', message, retryable: retryableModelError(error) !== undefined };
      // Completed earlier steps went out as text events above. The result has
      // no text, so core sends its fixed failure notice and does not retry the
      // failed turn; the provider may retry it first (opencode-retry.ts), and
      // reads the native error from the result to decide. Diagnostics stay in
      // the error event for logs: response bodies may contain message markup
      // that must never be interpreted as a model-authored deliverable.
      return { text: null, isError: true, tokens, error };
    }
    return { text: turnText.final, tokens, truncated: response.data.info.finish === OUTPUT_LIMIT_FINISH };
  } catch (error) {
    // The calls made before the failure were billed. Read their tokens back and
    // hand them on with the error, so the provider charges them before it
    // rethrows (a timeout or a dropped stream would otherwise cost nothing).
    if (started && turnStartedAt !== undefined && error instanceof Error) {
      const tokens = await failedTurnTokens(client, pump, sessionId, turnStartedAt).catch(() => []);
      if (tokens.length > 0) Object.assign(error, { turnTokens: tokens });
    }
    throw error;
  } finally {
    clearInterval(timer);
    unlisten();
    signal.removeEventListener('abort', cancelled);
    // HTTP disconnect only cancels its waiter. Stop native execution explicitly,
    // then release the serialization lock. If cleanup cannot be confirmed, kill
    // the owned runtime so a later prompt cannot join an abandoned native run.
    if (started && !completedResponse) {
      try {
        const result = await boundedOpenCodeCall((signal) => client.abort({ path: { id: sessionId }, signal }));
        if (result.error) throw openCodeError(result.error);
        // An abort can arrive before prompt registration. The original HTTP
        // completion must also settle; an abort acknowledgement alone proves
        // nothing about that race. A lost response forces runtime teardown.
        if (!completedResponse && promptRequest) await boundedOpenCodeCall(() => promptRequest!);
      } catch {
        options.discard();
      }
    }
    if (pump.failure || streamSilent) options.discard();
    request.abort();
    release();
  }
}

/** The text of one OpenCode turn, read back from durable history. */
export interface OpenCodeTurnText {
  /** The text of each assistant message of the turn, in history order. */
  segments: string[];
  /** The text of the message the prompt returned, which is the turn's answer; null when it has none. */
  final: string | null;
  /** Every assistant message of the turn, summaries and failed steps included: each one was billed. */
  assistants: OpenCodeMessage[];
}

/**
 * Add one assistant message's tokens to a turn tally. OpenCode reports
 * reasoning beside output, not inside it, and both bill at the output rate.
 */
export function addOpenCodeTokens(tally: TurnTokenTally, message: OpenCodeMessage): void {
  const t = message.info.tokens;
  if (message.info.role !== 'assistant' || !t) return;
  tally.add(message.info.modelID, {
    input: t.input,
    output: (t.output ?? 0) + (t.reasoning ?? 0),
    reasoning: t.reasoning,
    cacheRead: t.cache?.read,
    cacheWrite: t.cache?.write,
  });
}

/** The billed tokens a failed turn carries (`executeOpenCodeTurn` attaches them), if any. */
export function failedTurnTokensOf(error: unknown): TurnModelTokens[] | undefined {
  const tokens = (error as { turnTokens?: unknown } | null)?.turnTokens;
  return Array.isArray(tokens) ? (tokens as TurnModelTokens[]) : undefined;
}

/**
 * The tokens of a turn that failed after its prompt: every assistant message
 * created since the turn started, in the session and in the subagent sessions
 * active since then. The turn's own signal may be the one that failed, so the
 * reads get their own bound.
 */
async function failedTurnTokens(
  client: OpenCodeSessionClient,
  pump: OpenCodeEventPump,
  sessionId: string,
  since: number,
): Promise<TurnModelTokens[]> {
  const signal = AbortSignal.timeout(10_000);
  const tally = new TurnTokenTally();
  for (const message of await sessionMessages(client, sessionId, signal)) {
    if (message.info.time.created >= since) addOpenCodeTokens(tally, message);
  }
  await addSubagentTokens(client, pump, sessionId, since, tally, signal);
  return tally.rows();
}

/** Every message of one session, read in growing pages up to 6400. */
async function sessionMessages(
  client: OpenCodeSessionClient,
  sessionId: string,
  signal: AbortSignal,
): Promise<OpenCodeMessage[]> {
  let messages: OpenCodeMessage[] = [];
  for (let limit = 100; limit <= 6400; limit *= 2) {
    const response = await boundedOpenCodeCall(
      (signal) => client.messages({ path: { id: sessionId }, query: { limit }, signal }),
      signal,
    );
    if (response.error) throw openCodeError(response.error);
    messages = response.data ?? [];
    if (messages.length < limit) break;
  }
  return messages;
}

/**
 * Add the tokens of the subagent sessions that ran during a turn. OpenCode runs
 * a task in a child session, whose messages the parent's history does not hold.
 * A child counts when it had an event since the turn started, and only its
 * messages from that time on count, so a resumed task is not charged twice.
 * A failed read loses that child's tokens but not the turn's answer.
 */
async function addSubagentTokens(
  client: OpenCodeSessionClient,
  pump: OpenCodeEventPump,
  sessionId: string,
  since: number,
  tally: TurnTokenTally,
  signal: AbortSignal,
): Promise<void> {
  for (const child of pump.activeDescendants(sessionId, since)) {
    try {
      for (const message of await sessionMessages(client, child, signal)) {
        if (message.info.time.created >= since) addOpenCodeTokens(tally, message);
      }
    } catch {
      /* the parent's own tokens still count */
    }
  }
}

/**
 * Read enough of the durable suffix to prove which prompt the response belongs
 * to, and return the turn's text: one segment per assistant message, and the
 * final message's text on its own.
 */
export async function reconcileOpenCodeTurn(
  client: OpenCodeSessionClient,
  sessionId: string,
  messageId: string,
  result: OpenCodeMessage,
  priorIds: ReadonlySet<string>,
  signal: AbortSignal,
): Promise<OpenCodeTurnText> {
  let messages: OpenCodeMessage[] = [];
  let marker: OpenCodeMessage | undefined;
  for (let limit = 100; limit <= 6400; limit *= 2) {
    // Each request has its own bound. A long but healthy history can require
    // several reads; one shared deadline would discard an already completed
    // reply even when every individual request responds promptly.
    const response = await boundedOpenCodeCall(
      (signal) => client.messages({ path: { id: sessionId }, query: { limit }, signal }),
      signal,
    );
    if (response.error) throw openCodeError(response.error);
    messages = response.data ?? [];
    marker = messages.find((message) => message.info.id === messageId && message.info.role === 'user');
    if (marker) break;
    if (messages.length < limit) break;
  }
  if (!marker) throw new Error('OpenCode completed without a verifiable prompt in session history; refusing to replay');

  // Compaction creates replay/auto-continue user messages. Include those descendants,
  // even when an independent native ID counter puts them before our marker in a tie.
  const users = new Set(
    messages
      .filter(
        (message) =>
          message.info.role === 'user' &&
          message.info.time.created >= marker!.info.time.created &&
          !priorIds.has(message.info.id),
      )
      .map((message) => message.info.id),
  );
  users.add(messageId);
  const assistants = messages.filter(
    (message) => message.info.role === 'assistant' && message.info.parentID && users.has(message.info.parentID),
  );
  if (!assistants.some((message) => message.info.id === result.info.id)) {
    throw new Error('OpenCode returned an assistant from another turn; refusing to replay');
  }
  const parts = new Set<string>();
  const segments: string[] = [];
  let final: string | null = null;
  for (const message of assistants) {
    // A recovered overflow record is not the outcome, and a summary is internal context.
    if (message.info.summary || message.info.error) continue;
    if (result.info.error && message.info.time.completed === undefined) continue;
    const text: string[] = [];
    for (const part of message.parts) {
      if (part.type !== 'text' || part.ignored || !part.text || parts.has(part.id)) continue;
      parts.add(part.id);
      text.push(part.text);
    }
    if (text.length === 0) continue;
    segments.push(text.join('\n\n'));
    if (message.info.id === result.info.id) final = segments[segments.length - 1];
  }
  return { segments, final, assistants };
}
