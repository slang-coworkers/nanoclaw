/**
 * Tests for core per-session messages_in schema maintenance.
 *
 * Task-specific DB tests (insertTask, cancel/pause/resume, updateTask,
 * insertRecurrence) live beside the SQLite task implementation.
 */
import Database from 'better-sqlite3';
import { spawnSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { describe, it, expect, afterEach } from 'vitest';

import {
  ensureSchema,
  getInboundSourceSessionId,
  getNextDueAt,
  migrateMessagesInTable,
  openOutboundDb,
  rollBackHotJournal,
  syncProcessingAcks,
} from './session-db.js';

const TEST_DIR = '/tmp/nanoclaw-session-db-test';
const DB_PATH = path.join(TEST_DIR, 'inbound.db');

afterEach(() => {
  if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
});

describe('migrateMessagesInTable', () => {
  it('backfills series_id = id on legacy rows and is idempotent', () => {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });

    // Build a legacy inbound.db WITHOUT series_id to simulate a pre-fix install.
    const db = new Database(DB_PATH);
    db.exec(`
      CREATE TABLE messages_in (
        id             TEXT PRIMARY KEY,
        seq            INTEGER UNIQUE,
        kind           TEXT NOT NULL,
        timestamp      TEXT NOT NULL,
        status         TEXT DEFAULT 'pending',
        process_after  TEXT,
        recurrence     TEXT,
        tries          INTEGER DEFAULT 0,
        platform_id    TEXT,
        channel_type   TEXT,
        thread_id      TEXT,
        content        TEXT NOT NULL
      );
    `);
    db.prepare(
      "INSERT INTO messages_in (id, seq, kind, timestamp, status, content) VALUES (?, ?, 'task', datetime('now'), 'pending', '{}')",
    ).run('legacy-1', 2);

    migrateMessagesInTable(db);
    migrateMessagesInTable(db); // idempotent

    const row = db.prepare('SELECT series_id, gated FROM messages_in WHERE id = ?').get('legacy-1') as {
      series_id: string;
      gated: number;
    };
    expect(row.series_id).toBe('legacy-1');
    // Pre-marker rows read as woke: a gated fire used to be a plain completion.
    expect(row.gated).toBe(0);
    db.close();
  });

  it('adds source_session_id on a legacy DB, leaves existing rows NULL, is idempotent', () => {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });

    const db = new Database(DB_PATH);
    db.exec(`
      CREATE TABLE messages_in (
        id             TEXT PRIMARY KEY,
        seq            INTEGER UNIQUE,
        kind           TEXT NOT NULL,
        timestamp      TEXT NOT NULL,
        status         TEXT DEFAULT 'pending',
        process_after  TEXT,
        recurrence     TEXT,
        tries          INTEGER DEFAULT 0,
        platform_id    TEXT,
        channel_type   TEXT,
        thread_id      TEXT,
        content        TEXT NOT NULL
      );
    `);
    db.prepare(
      "INSERT INTO messages_in (id, seq, kind, timestamp, status, content) VALUES (?, ?, 'chat', datetime('now'), 'pending', '{}')",
    ).run('legacy-2', 2);

    migrateMessagesInTable(db);
    migrateMessagesInTable(db); // idempotent

    const cols = (db.prepare("PRAGMA table_info('messages_in')").all() as Array<{ name: string }>).map((c) => c.name);
    expect(cols).toContain('source_session_id');
    expect(cols).toContain('received_at');

    expect(getInboundSourceSessionId(db, 'legacy-2')).toBeNull();
    expect(getInboundSourceSessionId(db, 'does-not-exist')).toBeNull();
    db.close();
  });
});

describe('syncProcessingAcks — script-skip counter', () => {
  function freshPair() {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });
    ensureSchema(DB_PATH, 'inbound');
    const outPath = path.join(TEST_DIR, 'outbound.db');
    ensureSchema(outPath, 'outbound');
    return { inDb: new Database(DB_PATH), outDb: new Database(outPath) };
  }

  function seedTask(inDb: InstanceType<typeof Database>, id: string, content: Record<string, unknown>) {
    inDb
      .prepare(
        `INSERT INTO messages_in (id, seq, timestamp, status, tries, kind, content, series_id)
         VALUES (?, 2, datetime('now'), 'processing', 0, 'task', ?, ?)`,
      )
      .run(id, JSON.stringify(content), id);
  }

  function ack(outDb: InstanceType<typeof Database>, id: string, status: string) {
    outDb
      .prepare(
        "INSERT OR REPLACE INTO processing_ack (message_id, status, status_changed) VALUES (?, ?, datetime('now'))",
      )
      .run(id, status);
  }

  const status = (inDb: InstanceType<typeof Database>, id: string) =>
    (inDb.prepare('SELECT status FROM messages_in WHERE id = ?').get(id) as { status: string }).status;

  it('script-skip:error ack lands the row as a FAILED run (streak-derivable history)', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p', script: 'x' });
    ack(outDb, 't1', 'script-skip:error');

    syncProcessingAcks(inDb, outDb);

    expect(status(inDb, 't1')).toBe('failed');
  });

  it('a settled row is terminal — a lingering ack cannot flip failed back to completed', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p', script: 'x' });
    ack(outDb, 't1', 'script-skip:error');
    syncProcessingAcks(inDb, outDb);

    ack(outDb, 't1', 'completed');
    syncProcessingAcks(inDb, outDb);

    expect(status(inDb, 't1')).toBe('failed');
  });

  const failureClass = (inDb: InstanceType<typeof Database>, id: string) =>
    (inDb.prepare('SELECT failure_class AS c FROM messages_in WHERE id = ?').get(id) as { c: string | null }).c;

  // The SELECT in syncProcessingAcks has always fetched 'failed'; the mapping then
  // sent it to `completed`, so the runner's own verdict — written by the
  // silent-turn finalizer, the cost-ceiling withhold and a failed task fire — was
  // discarded. `failed_runs` therefore read 0 through a six-day outage.
  it('a plain failed ack lands the row as a FAILED run, classed turn', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p' });
    ack(outDb, 't1', 'failed');

    syncProcessingAcks(inDb, outDb);

    expect(status(inDb, 't1')).toBe('failed');
    expect(failureClass(inDb, 't1')).toBe('turn');
  });

  // The two failure kinds must stay distinguishable: only 'script' may auto-pause
  // a series, so collapsing them would make a provider outage park every cron.
  it('script-skip:error is classed script, not turn', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p', script: 'x' });
    ack(outDb, 't1', 'script-skip:error');

    syncProcessingAcks(inDb, outDb);

    expect(failureClass(inDb, 't1')).toBe('script');
  });

  const gated = (inDb: InstanceType<typeof Database>, id: string) =>
    (inDb.prepare('SELECT gated FROM messages_in WHERE id = ?').get(id) as { gated: number }).gated;

  // A gated fire is a successful run that cost nothing; it must count as a run
  // (no backoff, re-arms normally) and still be tellable apart from a woke one.
  it('script-skip:gated completes the row with gated = 1', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p', script: 'x' });
    ack(outDb, 't1', 'script-skip:gated');

    syncProcessingAcks(inDb, outDb);

    expect(status(inDb, 't1')).toBe('completed');
    expect(gated(inDb, 't1')).toBe(1);
  });

  it('plain completed ack completes the row as before', () => {
    const { inDb, outDb } = freshPair();
    seedTask(inDb, 't1', { prompt: 'p', script: 'x' });
    ack(outDb, 't1', 'completed');

    syncProcessingAcks(inDb, outDb);

    expect(status(inDb, 't1')).toBe('completed');
    expect(gated(inDb, 't1')).toBe(0);
  });
});

describe('getNextDueAt', () => {
  // The sweep's quiet-session skip relies on this to keep timers honest: a
  // scheduled row becomes due with no file write, so the earliest FUTURE
  // process_after is the one moment the skipped session must be revisited.
  it('returns the earliest future process_after among pending trigger rows, ignoring due, done and non-trigger rows', () => {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });
    ensureSchema(DB_PATH, 'inbound');
    const db = new Database(DB_PATH);
    const insert = db.prepare(
      "INSERT INTO messages_in (id, seq, kind, timestamp, status, process_after, trigger, content) VALUES (?, ?, 'task', datetime('now'), ?, ?, ?, '{}')",
    );
    const future = (ms: number) => new Date(Date.now() + ms).toISOString();
    expect(getNextDueAt(db)).toBeNull();
    insert.run('past-due', 2, 'pending', future(-60_000), 1); // already due — countDueMessages' business
    insert.run('done', 4, 'completed', future(60_000), 1); // not pending
    insert.run('context-only', 6, 'pending', future(30_000), 0); // trigger=0 never wakes
    insert.run('later', 8, 'pending', future(3_600_000), 1);
    insert.run('sooner', 10, 'pending', future(600_000), 1);
    insert.run('unscheduled', 12, 'pending', null, 1); // due now, no timer
    const next = getNextDueAt(db);
    expect(next).not.toBeNull();
    // Normalized SQLite text, UTC — never let Date.parse read it as local time.
    expect(next).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/);
    expect(Math.abs(Date.parse(next!.replace(' ', 'T') + 'Z') - (Date.now() + 600_000))).toBeLessThan(5_000);
    db.close();
  });
});

describe('rollBackHotJournal', () => {
  const OUT = path.join(TEST_DIR, 'outbound.db');

  /**
   * Leave a real hot journal: a separate process opens a write transaction,
   * changes enough rows that pages spill to the file, and is SIGKILLed before it
   * commits, as a container is when the host restarts it mid-write.
   */
  function killWriterMidTransaction(dbPath: string): void {
    const script = `
      const Database = require('better-sqlite3');
      const db = new Database(process.argv[1]);
      db.pragma('cache_size = 1');
      db.exec('BEGIN IMMEDIATE');
      const ins = db.prepare('INSERT INTO messages_out (id, kind, timestamp, content) VALUES (?, ?, ?, ?)');
      for (let i = 0; i < 400; i++) ins.run('lost-' + i, 'chat', '2026-11-17T03:05:00Z', 'x'.repeat(400));
      process.kill(process.pid, 'SIGKILL');
    `;
    const r = spawnSync(process.execPath, ['-e', script, dbPath], { cwd: process.cwd() });
    expect(r.signal).toBe('SIGKILL');
  }

  function seedOutbound(): void {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });
    ensureSchema(OUT, 'outbound');
    const db = new Database(OUT);
    db.prepare(
      "INSERT INTO messages_out (id, kind, timestamp, content) VALUES ('kept', 'chat', '2026-11-17T03:00:00Z', '{}')",
    ).run();
    db.close();
  }

  const countRows = () => {
    const db = openOutboundDb(OUT);
    try {
      return (db.prepare('SELECT count(*) AS n FROM messages_out').get() as { n: number }).n;
    } finally {
      db.close();
    }
  };

  it('rolls back the journal a killed writer left, so read-only host reads work again', () => {
    seedOutbound();
    killWriterMidTransaction(OUT);
    expect(fs.statSync(`${OUT}-journal`).size).toBeGreaterThan(0);
    // The host's read-only open cannot roll it back: every read fails.
    expect(countRows).toThrow(/readonly database/);

    expect(rollBackHotJournal(OUT)).toBe(true);
    expect(fs.existsSync(`${OUT}-journal`)).toBe(false);
    // The uncommitted rows are gone and the committed one survives.
    expect(countRows()).toBe(1);
  });

  it('does nothing when there is no journal', () => {
    seedOutbound();
    expect(rollBackHotJournal(OUT)).toBe(false);
    expect(countRows()).toBe(1);
  });
});
