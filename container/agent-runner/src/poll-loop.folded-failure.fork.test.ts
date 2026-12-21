/**
 * Fork: a failed result that folded a follow-up notices the follow-up's thread
 * whichever branch handles the turn's own route — an a2a bounce, a task run,
 * or an error whose text carries a <message> block. Upstream noticed folded
 * turns on every failed result; the fork splits failures across these branches.
 */
import { afterEach, beforeEach, expect, it } from 'bun:test';

import { getUndeliveredMessages } from './db/messages-out.js';
import { closeSessionDb, getInboundDb, initTestSessionDb } from './mailbox/sqlite/connection.js';
import { processQuery } from './poll-loop.js';
import type { RoutingContext } from './formatter.js';
import type { ProviderEvent } from './providers/types.js';

beforeEach(() => {
  initTestSessionDb();
});

afterEach(() => {
  closeSessionDb();
});

function insertFollowUp(id: string, threadId: string): void {
  getInboundDb()
    .prepare(
      `INSERT INTO messages_in (id, kind, timestamp, status, trigger, platform_id, channel_type, thread_id, content)
       VALUES (?, 'chat', datetime('now'), 'pending', 1, 'chan-1', 'discord', ?, ?)`,
    )
    .run(id, threadId, JSON.stringify({ sender: 'B', text: 'one more thing' }));
}

async function waitFor(check: () => boolean, ms = 5000): Promise<void> {
  const start = Date.now();
  while (!check()) {
    if (Date.now() - start > ms) throw new Error('timed out');
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
}

function controlledQuery() {
  const pushes: string[] = [];
  const queue: ProviderEvent[] = [];
  let ended = false;
  let wake: (() => void) | undefined;
  const emit = (event: ProviderEvent | 'end') => {
    if (event === 'end') ended = true;
    else queue.push(event);
    wake?.();
  };
  async function* events(): AsyncGenerator<ProviderEvent> {
    while (true) {
      while (queue.length > 0) yield queue.shift()!;
      if (ended) return;
      await new Promise<void>((resolve) => (wake = resolve));
    }
  }
  return {
    pushes,
    emit,
    query: { push: (m: string) => void pushes.push(m), end: () => {}, events: events(), abort: () => {} },
  };
}

function noticesIn(threadId: string): string[] {
  return getUndeliveredMessages()
    .filter((m) => m.thread_id === threadId)
    .map((m) => (JSON.parse(m.content) as { text: string }).text);
}

const CASES: Array<[string, RoutingContext, Partial<Extract<ProviderEvent, { type: 'result' }>>]> = [
  [
    'an a2a turn that bounces',
    { platformId: 'ag-peer', channelType: 'agent', threadId: null, inReplyTo: 'm1' },
    { text: null, error: 'Not logged in · Please run /login' },
  ],
  [
    'a task run',
    { platformId: 'chan-1', channelType: 'discord', threadId: 'task-thread', inReplyTo: null, taskRun: true },
    { text: null, error: 'Turn failed.' },
  ],
  [
    'an error whose text carries a block',
    { platformId: 'chan-1', channelType: 'discord', threadId: 'thread-a', inReplyTo: 'm1' },
    { text: '<message to="nobody">partial</message>', error: 'Turn failed.' },
  ],
];

for (const [name, routing, result] of CASES) {
  it(`notices a folded follow-up after ${name}`, async () => {
    const { query, emit, pushes } = controlledQuery();
    const run = processQuery(query, routing, ['m1'], 'claude', undefined, 'prompt', undefined);

    emit({ type: 'init', continuation: 'sess-1' });
    insertFollowUp('m2', 'thread-b');
    await waitFor(() => pushes.length === 1);

    emit({ type: 'result', text: null, isError: true, answeredInputs: 2, ...result });
    await waitFor(() => noticesIn('thread-b').length > 0);
    emit('end');
    await run;

    expect(noticesIn('thread-b')).toEqual([result.error!]);
  });
}
