/**
 * Fork: plugin hooks against the fork's own acks and fresh-session tasks. The
 * fork acks a turn's batch at every result and runs a task with
 * `new_session` in its own conversation; upstream does neither.
 */
import { afterEach, beforeEach, expect, it } from 'bun:test';

import { getUndeliveredMessages } from './db/messages-out.js';
import { closeSessionDb, getInboundDb, getOutboundDb, initTestSessionDb } from './mailbox/sqlite/connection.js';
import { PluginHooks } from './plugin-hooks/index.js';
import { runPollLoop } from './poll-loop.js';
import { MockProvider } from './providers/mock.js';
import type { AgentQuery, ProviderEvent, QueryInput } from './providers/types.js';
import { HookFixture, when } from './test-utils/plugin-hooks.js';

type Result = { text?: string; isError?: boolean; error?: string };

/** Answers each prompt with the next of `results`, then with `<internal>ok</internal>`. */
class ScriptedProvider extends MockProvider {
  supportsNativeSlashCommands = true;
  prompts: string[] = [];
  results: Result[] = [];
  queries = 0;

  query(input: QueryInput): AgentQuery {
    this.queries += 1;
    const queue = [input.prompt];
    let closed = false;
    let wake = (): void => {};
    const events = async function* (this: ScriptedProvider): AsyncGenerator<ProviderEvent> {
      yield { type: 'init', continuation: `session-${this.queries}` };
      while (!closed) {
        const prompt = queue.shift();
        if (prompt === undefined) {
          await new Promise<void>((resolve) => (wake = resolve));
          continue;
        }
        this.prompts.push(prompt);
        await sleep(20);
        const result = this.results.shift() ?? { text: '<internal>ok</internal>' };
        yield {
          type: 'result',
          text: result.text ?? null,
          isError: result.isError,
          error: result.error,
          answeredInputs: 1,
        };
      }
    }.call(this);
    const close = (): void => {
      closed = true;
      wake();
    };
    return {
      push: (message) => {
        queue.push(message);
        wake();
      },
      end: close,
      abort: close,
      events,
      get closed() {
        return closed;
      },
    };
  }
}

let fixture: HookFixture;
let provider: ScriptedProvider;
let stopLoop: (() => Promise<void>) | undefined;

beforeEach(() => {
  initTestSessionDb();
  fixture = new HookFixture();
  provider = new ScriptedProvider();
});
afterEach(async () => {
  await stopLoop?.();
  stopLoop = undefined;
  closeSessionDb();
  fixture.remove();
});

let seq = 0;
function insert(id: string, text: string, row: Partial<{ kind: string; channel: string }> = {}): void {
  const { kind = 'chat', channel = 'slack' } = row;
  seq += 2;
  getInboundDb()
    .prepare(
      `INSERT INTO messages_in (id, seq, kind, timestamp, status, platform_id, channel_type, thread_id, trigger, content)
       VALUES (?, ?, ?, datetime('now'), 'pending', 'D1', ?, ?, 1, ?)`,
    )
    .run(id, seq, kind, channel, `thread-${id}`, JSON.stringify({ sender: 'A', text, prompt: text }));
}
const ack = (id: string) =>
  (getOutboundDb().prepare('SELECT status FROM processing_ack WHERE message_id = ?').get(id) as { status: string } | null)
    ?.status;
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(what: string, cond: () => boolean): Promise<void> {
  const started = Date.now();
  while (!cond()) {
    if (Date.now() - started > 15_000) throw new Error(`timed out waiting for ${what}`);
    await sleep(20);
  }
}
async function start(): Promise<void> {
  await stopLoop?.();
  const controller = new AbortController();
  const pluginHooks = new PluginHooks(fixture.hooks, 'mock', '/tmp');
  const loop = runPollLoop({ provider, providerName: 'mock', cwd: '/tmp', signal: controller.signal, pluginHooks });
  stopLoop = async () => {
    controller.abort();
    await loop.catch(() => {});
  };
}

const keepWorking = `printf '{"decision":"continue","reason":"run the tests"}'`;
const blockMe = when('blockme', { decision: 'deny', reason: 'Not allowed here.' });

it('a failed Stop continuation leaves the answered message completed', async () => {
  fixture.add('Stop', keepWorking);
  provider.results = [{ text: '<internal>answered</internal>' }, { isError: true, error: 'boom' }];
  insert('m', 'hello');
  await start();
  await waitFor('the failure notice', () => getUndeliveredMessages().some((m) => m.content.includes('boom')));
  expect(ack('m')).toBe('completed');
}, 20_000);

it('a transient error in a Stop continuation does not bounce the answered a2a message', async () => {
  fixture.add('Stop', keepWorking);
  provider.results = [{ text: '<internal>answered</internal>' }, { isError: true, error: 'overloaded_error 529' }];
  insert('m', 'hello', { channel: 'agent' });
  await start();
  await waitFor('the continuation', () => provider.prompts.length >= 2 && provider.results.length === 0);
  await sleep(300);
  expect(ack('m')).toBe('completed');
}, 20_000);

it('a blocked message keeps its ack when the rest of its batch fails or bounces', async () => {
  fixture.add('UserPromptSubmit', blockMe);
  provider.results = [{ isError: true, error: 'boom' }];
  insert('bad', 'blockme please');
  insert('good', 'hello');
  await start();
  await waitFor('the failed turn', () => ack('good') === 'failed');
  expect(ack('bad')).toBe('completed');

  await stopLoop?.();
  provider.results = [{ isError: true, error: 'overloaded_error 529' }];
  insert('bad2', 'blockme please', { channel: 'agent' });
  insert('good2', 'hello', { channel: 'agent' });
  await start();
  await waitFor('the bounced turn', () => ack('good2') === 'bounced-transient');
  expect(ack('bad2')).toBe('completed');
}, 20_000);

it('a fresh-session task has its own hook session and hands the chat its own back', async () => {
  fixture.add('SessionStart', `printf '{"additional_context":"START-CTX"}'`);
  fixture.add('UserPromptSubmit', blockMe);
  insert('c1', 'chat one');
  await start();
  await waitFor('c1', () => ack('c1') === 'completed');
  insert('t1', 'nightly task', { kind: 'task' });
  await start();
  await waitFor('t1', () => ack('t1') === 'completed');
  insert('c2', 'chat two');
  await start();
  await waitFor('c2', () => ack('c2') === 'completed');

  const [chat, task, chatAgain] = fixture.inputs('UserPromptSubmit').map((input) => input.session_id);
  expect(fixture.inputs('SessionStart')).toHaveLength(2);
  expect(task).not.toBe(chat);
  expect(chatAgain).toBe(chat);
}, 20_000);

it("a blocked fresh-session task's SessionStart context does not reach the chat", async () => {
  fixture.add('SessionStart', `printf '{"additional_context":"START-CTX"}'`);
  fixture.add('UserPromptSubmit', blockMe);
  insert('c1', 'chat one');
  await start();
  await waitFor('c1', () => ack('c1') === 'completed');
  insert('t1', 'blockme task', { kind: 'task' });
  await start();
  await waitFor('t1', () => ack('t1') === 'completed');
  insert('c2', 'chat two');
  await waitFor('c2', () => ack('c2') === 'completed');
  expect(provider.prompts).toHaveLength(2);
  expect(provider.prompts[1]).not.toContain('START-CTX');
}, 20_000);
