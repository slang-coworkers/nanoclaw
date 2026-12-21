/**
 * Fork: a gate refusal found by the mid-turn door is pushed back as a retry on
 * the turn being answered. The retry carries this turn's outbound window, so a
 * block already sent is not sent again, and a refusal in a turn nobody is
 * answering (one the CLI started) queues no turn that would take the next
 * follow-up's route.
 */
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, expect, it } from 'bun:test';

import { getUndeliveredMessages } from './db/messages-out.js';
import { closeSessionDb, getInboundDb, initTestSessionDb } from './mailbox/sqlite/connection.js';
import { processQuery } from './poll-loop.js';
import type { ProviderEvent } from './providers/types.js';

let tmp: string;
let originalStatePath: string | undefined;

beforeEach(() => {
  initTestSessionDb();
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'midturn-refusal-test-'));
  originalStatePath = process.env.ROUTING_GATE_STATE_PATH;
  process.env.ROUTING_GATE_STATE_PATH = path.join(tmp, 'workflow-state.json');
  const dest = getInboundDb().prepare(
    `INSERT INTO destinations (name, display_name, type, channel_type, platform_id, agent_group_id)
     VALUES (?, ?, ?, ?, ?, ?)`,
  );
  dest.run('main', 'Main', 'channel', 'discord', 'chan-1', null);
  dest.run('peer', 'peer', 'agent', null, null, 'ag-peer');
});

afterEach(() => {
  closeSessionDb();
  fs.rmSync(tmp, { recursive: true, force: true });
  if (originalStatePath === undefined) delete process.env.ROUTING_GATE_STATE_PATH;
  else process.env.ROUTING_GATE_STATE_PATH = originalStatePath;
});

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

function sent(): Array<{ text: string; thread: string | null }> {
  return getUndeliveredMessages().map((m) => ({
    text: (JSON.parse(m.content) as { text: string }).text,
    thread: m.thread_id,
  }));
}

// A marked handoff to another agent without in_reply_to is refused by the
// chain-routing gate (see poll-loop.test.ts, "chain-routing check").
const REFUSED = '<message to="peer">[Resolution] done</message>';

it('does not send a block again when the refusal retry repeats it', async () => {
  const { query, emit, pushes } = controlledQuery();
  const routing = { platformId: 'chan-1', channelType: 'discord', threadId: 'thread-a', inReplyTo: null };
  const run = processQuery(query, routing, ['m1'], 'claude', undefined, 'prompt', undefined, true);

  emit({ type: 'init', continuation: 'sess-1' });
  emit({ type: 'text', text: `<message to="main">ok</message>${REFUSED}` });
  await waitFor(() => pushes.length === 1);
  expect(pushes[0]).toContain('[chain-routing-gate] REFUSED');
  emit({ type: 'result', text: null });
  // The retry turn re-sends everything it said, the delivered block included.
  emit({ type: 'text', text: '<message to="main">ok</message>' });
  emit({ type: 'result', text: null });
  emit('end');
  await run;

  expect(sent().filter((m) => m.text === 'ok')).toHaveLength(1);
});

it('a refusal in a turn nobody is answering leaves the next follow-up its own route', async () => {
  const { query, emit, pushes } = controlledQuery();
  const routing = { platformId: 'chan-1', channelType: 'discord', threadId: 'thread-a', inReplyTo: null };
  // A pre-warmed query: no prompt, so the first turn is one the CLI started.
  const run = processQuery(query, routing, [], 'claude', undefined, '', undefined, true);

  emit({ type: 'init', continuation: 'sess-1' });
  emit({ type: 'text', text: REFUSED });
  await waitFor(() => pushes.length === 1);
  expect(pushes[0]).toContain('[chain-routing-gate] REFUSED');

  getInboundDb()
    .prepare(
      `INSERT INTO messages_in (id, kind, timestamp, status, trigger, platform_id, channel_type, thread_id, content)
       VALUES ('m2', 'chat', datetime('now'), 'pending', 1, 'chan-1', 'discord', 'thread-b', ?)`,
    )
    .run(JSON.stringify({ sender: 'B', text: 'hello' }));
  await waitFor(() => pushes.length === 2);

  emit({ type: 'result', text: null });
  emit({ type: 'text', text: '<message to="main">re: m2</message>' });
  emit({ type: 'result', text: null });
  emit('end');
  await run;

  expect(sent().filter((m) => m.text === 're: m2')).toEqual([{ text: 're: m2', thread: 'thread-b' }]);
});
