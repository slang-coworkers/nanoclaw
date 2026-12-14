import Database from 'better-sqlite3';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { INBOUND_SCHEMA, OUTBOUND_SCHEMA } from '../mailbox/sqlite/schema.js';

const dbs = new Map<string, { inDb: Database.Database; outDb: Database.Database }>();
const running = new Set<string>();

vi.mock('../container-runner.js', () => ({ isContainerRunningOrStarting: (id: string) => running.has(id) }));
vi.mock('../db/agent-groups.js', () => ({
  getAgentGroup: async (id: string) => ({ id, folder: id === 'ag-main' ? 'main' : 'reviewer' }),
}));
vi.mock('../db/sessions.js', () => ({
  getActiveSessions: async () => [...dbs.keys()].map((id) => ({ id, agent_group_id: id.split(':')[0] })),
}));
// The verb closes the handles it opens; the fakes ignore close so each test can read the DBs back.
const keep = (db: Database.Database) => Object.assign(Object.create(db), { close: () => {} });
vi.mock('../session-manager.js', () => ({
  openInboundDb: (_g: string, s: string) => keep(dbs.get(s)!.inDb),
  openOutboundDbRw: (_g: string, s: string) => keep(dbs.get(s)!.outDb),
}));

import { replayFailedInSession, replayFailedTurns } from './replay-failed-turns.js';

let seq = 0;
function session(id: string) {
  const inDb = new Database(':memory:');
  inDb.exec(INBOUND_SCHEMA);
  const outDb = new Database(':memory:');
  outDb.exec(OUTBOUND_SCHEMA);
  dbs.set(id, { inDb, outDb });
  return { inDb, outDb };
}

function failedTurn(
  s: { inDb: Database.Database; outDb: Database.Database },
  id: string,
  opts: { timestamp?: string; kind?: string; recurrence?: string; seriesId?: string; failureClass?: string } = {},
) {
  s.inDb
    .prepare(
      `INSERT INTO messages_in (id, seq, kind, timestamp, status, recurrence, series_id, channel_type, content, failure_class)
       VALUES (?, ?, ?, ?, 'failed', ?, ?, 'github', '{}', ?)`,
    )
    .run(
      id,
      ++seq,
      opts.kind ?? 'webhook',
      opts.timestamp ?? '2026-12-13T10:00:00.000Z',
      opts.recurrence ?? null,
      opts.seriesId ?? null,
      opts.failureClass ?? 'turn',
    );
  s.outDb
    .prepare("INSERT INTO processing_ack (message_id, status, status_changed) VALUES (?, 'failed', datetime('now'))")
    .run(id);
}

const row = (db: Database.Database, id: string) =>
  db.prepare('SELECT status, tries, process_after, failure_class FROM messages_in WHERE id = ?').get(id) as {
    status: string;
    tries: number;
    process_after: string | null;
    failure_class: string | null;
  };
const ack = (db: Database.Database, id: string) =>
  db.prepare('SELECT status FROM processing_ack WHERE message_id = ?').get(id);

const SINCE = '2026-12-12T09:00:00.000Z';
const DUE = '2026-12-14T12:00:00.000Z';

beforeEach(() => {
  dbs.clear();
  running.clear();
});

describe('replayFailedInSession', () => {
  it('re-arms a failed turn: ack dropped, row pending with one more try', () => {
    const s = session('ag-main:sess-1');
    failedTurn(s, 'gh-1');
    expect(replayFailedInSession(s.inDb, s.outDb, SINCE, DUE).map((t) => t.id)).toEqual(['gh-1']);
    expect(row(s.inDb, 'gh-1')).toEqual({ status: 'pending', tries: 1, process_after: DUE, failure_class: null });
    expect(ack(s.outDb, 'gh-1')).toBeUndefined();
  });

  it('only lists turns when there is no writable outbound DB (dry run)', () => {
    const s = session('ag-main:sess-1');
    failedTurn(s, 'gh-1');
    expect(replayFailedInSession(s.inDb, null, SINCE, DUE)).toHaveLength(1);
    expect(row(s.inDb, 'gh-1').status).toBe('failed');
    expect(ack(s.outDb, 'gh-1')).toEqual({ status: 'failed' });
  });

  it('leaves turns before --since, script failures and recurring fires failed', () => {
    const s = session('ag-main:sess-1');
    failedTurn(s, 'old', { timestamp: '2026-12-11T10:00:00.000Z' });
    failedTurn(s, 'script', { failureClass: 'script' });
    failedTurn(s, 'fire', { kind: 'task', recurrence: '*/5 * * * *', seriesId: 'ser-1' });
    failedTurn(s, 'fire-occurrence', { kind: 'task', seriesId: 'ser-1' });
    failedTurn(s, 'one-shot', { kind: 'task', seriesId: 'ser-2' });
    expect(replayFailedInSession(s.inDb, s.outDb, SINCE, DUE).map((t) => t.id)).toEqual(['one-shot']);
    for (const id of ['old', 'script', 'fire', 'fire-occurrence']) expect(row(s.inDb, id).status).toBe('failed');
  });
});

describe('replayFailedTurns', () => {
  it('defers a session with a running container and replays the others', async () => {
    const live = session('ag-main:sess-live');
    const idle = session('ag-rev:sess-idle');
    failedTurn(live, 'a');
    failedTurn(idle, 'b');
    running.add('ag-main:sess-live');
    const out = (await replayFailedTurns({ since: SINCE, apply: true })) as {
      turns: { id: string; outcome: string }[];
    };
    expect(out.turns.map((t) => [t.id, t.outcome])).toEqual([
      ['a', 'deferred'],
      ['b', 'replayed'],
    ]);
    expect(row(live.inDb, 'a').status).toBe('failed');
    expect(row(idle.inDb, 'b').status).toBe('pending');
  });

  it('filters by group folder and changes nothing without --apply', async () => {
    failedTurn(session('ag-main:sess-1'), 'a');
    failedTurn(session('ag-rev:sess-2'), 'b');
    const out = (await replayFailedTurns({ since: SINCE, group: 'main' })) as {
      turns: { id: string; outcome: string }[];
    };
    expect(out.turns).toEqual([expect.objectContaining({ id: 'a', group: 'main', outcome: 'would-replay' })]);
    expect(row(dbs.get('ag-main:sess-1')!.inDb, 'a').status).toBe('failed');
  });

  it('rejects a --since that is not a time', async () => {
    await expect(replayFailedTurns({ since: 'yesterday' })).rejects.toThrow(/ISO time/);
  });
});
