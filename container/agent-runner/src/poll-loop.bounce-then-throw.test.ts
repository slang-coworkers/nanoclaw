import { afterEach, beforeEach, describe, expect, it } from 'bun:test';

import { closeSessionDb, getInboundDb, getOutboundDb, initTestSessionDb } from './mailbox/sqlite/connection.js';
import { runPollLoop } from './poll-loop.js';
import type { AgentProvider, AgentQuery, ProviderEvent } from './providers/types.js';

// Consider a scheduled task whose first turn hits a gateway 502. processQuery
// bounces the row (bounced-transient, retry 1/3) and keeps the query open. When
// the provider process later exits with an error, processQuery throws, so the
// outer loop gets no QueryResult. The outer loop must still leave the bounce in
// place: acking the row completed consumes the retry and the task never runs.

class BounceThenThrowProvider implements AgentProvider {
  registerMemorySessionHook(): void {}

  isSessionInvalid(): boolean {
    return false;
  }

  query(): AgentQuery {
    const events: AsyncIterable<ProviderEvent> = {
      async *[Symbol.asyncIterator]() {
        yield { type: 'init', continuation: 'bounce-session' };
        yield { type: 'result', text: 'API Error: 502 Bad Gateway. This is a server-side issue.', isError: true };
        throw new Error('Claude Code process exited with code 1');
      },
    };
    return { push() {}, end() {}, abort() {}, events };
  }
}

function ackStatus(id: string): string | undefined {
  const row = getOutboundDb().prepare('SELECT status FROM processing_ack WHERE message_id = ?').get(id) as
    { status: string } | undefined;
  return row?.status;
}

beforeEach(() => {
  initTestSessionDb();
  getInboundDb()
    .prepare(
      `INSERT INTO messages_in (id, kind, timestamp, status, trigger, content)
       VALUES ('task-1', 'task', datetime('now'), 'pending', 1, ?)`,
    )
    .run(JSON.stringify({ prompt: 'resume the eval job' }));
});

afterEach(() => {
  closeSessionDb();
});

describe('a task bounce followed by a thrown query', () => {
  it('keeps the bounced-transient ack instead of acking the row completed', async () => {
    const controller = new AbortController();
    const loop = runPollLoop({
      provider: new BounceThenThrowProvider(),
      providerName: 'claude',
      cwd: '/tmp',
      signal: controller.signal,
    }).catch(() => {});
    const start = Date.now();
    // Wait for the outer loop to finish the batch: it logs and acks right after
    // the throw, so a few poll intervals are enough.
    while (Date.now() - start < 3000) {
      const status = ackStatus('task-1');
      if (status && status !== 'processing' && Date.now() - start > 500) break;
      await new Promise((resolve) => setTimeout(resolve, 20));
    }
    controller.abort();
    await loop;
    expect(ackStatus('task-1')).toBe('bounced-transient');
  });
});
