/**
 * Unit tests for the stuck-container decision logic introduced by
 * ACTION-ITEMS item 9. Lives on the pure helper `decideStuckAction` so we
 * don't have to mock the filesystem or the container runner.
 */
import Database from 'better-sqlite3';
import { describe, expect, it, vi } from 'vitest';

// Pin the sweep-timer overrides to unset: these cases assert the built-in
// 30 min / 60 s defaults, not whatever a developer's .env or shell sets.
vi.mock('./config.js', async () => ({
  ...(await vi.importActual<typeof import('./config.js')>('./config.js')),
  ABSOLUTE_CEILING_MS_RAW: '',
  CLAIM_STUCK_MS_RAW: '',
}));

// Bounce claims stay free functions on the SQLite driver — the wrapped mailbox
// surface has no operation for them (see the import comment in host-sweep.ts).
import { getBouncedClaims, getIdleBounceSince } from './mailbox/sqlite/session-db.js';
import {
  ABSOLUTE_CEILING_MS,
  CLAIM_STUCK_MS,
  _redriveBouncedA2aForTesting,
  _resetStuckProcessingRowsForTesting,
  decideStuckAction,
  parseSqliteUtc,
  shouldCloseTaskSession,
} from './host-sweep.js';
import type { Session } from './types.js';
import { parseIsoTimestamp } from './mailbox/model.js';
import { wrapSqliteInbound, wrapSqliteOutbound } from './mailbox/sqlite/index.js';

const BASE = Date.parse('2026-04-20T12:00:00.000Z');
const JUST_WITHIN_CEILING_MS = ABSOLUTE_CEILING_MS - 1;
const JUST_OVER_CEILING_MS = ABSOLUTE_CEILING_MS + 1;

function claim(id: string, offsetMs: number) {
  return { messageId: id, statusChanged: new Date(BASE - offsetMs).toISOString() };
}

describe('decideStuckAction', () => {
  it('runs against the built-in defaults', () => {
    expect(ABSOLUTE_CEILING_MS).toBe(30 * 60 * 1000);
    expect(CLAIM_STUCK_MS).toBe(60 * 1000);
  });

  it('returns ok when heartbeat is within the absolute ceiling', () => {
    expect(
      decideStuckAction({
        now: BASE,
        heartbeatMtimeMs: BASE - JUST_WITHIN_CEILING_MS,
        containerState: null,
        claims: [],
      }),
    ).toEqual({ action: 'ok' });
  });

  it('returns kill-ceiling when heartbeat exceeds the absolute ceiling', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
    });
    expect(res).toEqual({
      action: 'kill-ceiling',
      heartbeatAgeMs: JUST_OVER_CEILING_MS,
      ceilingMs: ABSOLUTE_CEILING_MS,
    });
  });

  it('skips the ceiling check when no heartbeat file exists and no fallback is known', () => {
    // A freshly-spawned container hasn't produced any SDK events yet, so no
    // heartbeat. Prior behavior treated this as infinitely stale and killed
    // every container within seconds of spawn. With no claims either, we
    // should conclude everything is fine.
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: 0,
      containerState: null,
      claims: [],
    });
    expect(res.action).toBe('ok');
  });

  it('does not kill a spawn within the absolute ceiling when heartbeat is absent', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: 0,
      containerStartedAtMs: BASE - JUST_WITHIN_CEILING_MS,
      containerState: null,
      claims: [],
    });
    expect(res.action).toBe('ok');
  });

  it('kills on ceiling using container spawn time when heartbeat never ticked', () => {
    // Regression: a container spawns, finds nothing that warrants an SDK
    // event, and sits idle indefinitely with no heartbeat file ever created.
    // Prior behavior exempted it from the ceiling check forever.
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: 0,
      containerStartedAtMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
    });
    expect(res).toEqual({
      action: 'kill-ceiling',
      heartbeatAgeMs: JUST_OVER_CEILING_MS,
      ceilingMs: ABSOLUTE_CEILING_MS,
    });
  });

  it('prefers a heartbeat over the container spawn time', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_WITHIN_CEILING_MS,
      containerStartedAtMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
    });
    expect(res.action).toBe('ok');
  });

  it('kills on claim-stuck when heartbeat is absent AND a claim has aged past tolerance', () => {
    // Hanging fresh container: spawned, picked up a message (claim recorded
    // in processing_ack), but never wrote a heartbeat. Falls through the
    // skipped ceiling check into claim-stuck — which correctly fires.
    const claimedAgeMs = CLAIM_STUCK_MS + 5_000;
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: 0,
      containerState: null,
      claims: [claim('msg-1', claimedAgeMs)],
    });
    expect(res.action).toBe('kill-claim');
  });

  it('extends the ceiling when Bash has a declared timeout longer than 30 min', () => {
    const twoHrMs = 2 * 60 * 60 * 1000;
    const res = decideStuckAction({
      now: BASE,
      // 45 min — over the default ceiling, but under the Bash timeout
      heartbeatMtimeMs: BASE - 45 * 60 * 1000,
      containerState: {
        currentTool: 'Bash',
        toolDeclaredTimeoutMs: twoHrMs,
        toolStartedAt: parseIsoTimestamp(new Date(BASE - 45 * 60 * 1000).toISOString()),
      },
      claims: [],
    });
    expect(res.action).toBe('ok');
  });

  it('returns kill-claim when a claim is past 60s and heartbeat has not moved', () => {
    const claimedAgeMs = CLAIM_STUCK_MS + 10_000;
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - claimedAgeMs - 5_000, // older than the claim
      containerState: null,
      claims: [claim('msg-1', claimedAgeMs)],
    });
    expect(res.action).toBe('kill-claim');
    if (res.action !== 'kill-claim') return;
    expect(res.messageId).toBe('msg-1');
    expect(res.toleranceMs).toBe(CLAIM_STUCK_MS);
  });

  it('does not kill when heartbeat has been touched since the claim', () => {
    const claimedAgeMs = CLAIM_STUCK_MS + 10_000;
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - 2_000, // fresh, updated after the claim
      containerState: null,
      claims: [claim('msg-1', claimedAgeMs)],
    });
    expect(res.action).toBe('ok');
  });

  it('does not kill when claim age is below tolerance', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - CLAIM_STUCK_MS - 10_000, // old, but claim is recent
      containerState: null,
      claims: [claim('msg-1', 5_000)],
    });
    expect(res.action).toBe('ok');
  });

  it('widens per-claim tolerance for a running Bash with long timeout', () => {
    const tenMinMs = 10 * 60 * 1000;
    const res = decideStuckAction({
      now: BASE,
      // 5 min since claim, over the 60s default but under the declared Bash timeout
      heartbeatMtimeMs: BASE - 5 * 60 * 1000 - 5_000,
      containerState: {
        currentTool: 'Bash',
        toolDeclaredTimeoutMs: tenMinMs,
        toolStartedAt: parseIsoTimestamp(new Date(BASE - 5 * 60 * 1000).toISOString()),
      },
      claims: [claim('msg-1', 5 * 60 * 1000)],
    });
    expect(res.action).toBe('ok');
  });

  it('defers the ceiling while a fresh message waits to be claimed', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
      unclaimedDue: [{ messageId: 'm-new', dueSince: new Date(BASE - 200).toISOString() }],
    });
    expect(res.action).toBe('ok');
  });

  it('defers the ceiling while a fresh claim waits for its first event', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [claim('m-new', 1_000)],
    });
    expect(res.action).toBe('ok');
  });

  it('stops deferring once an unclaimed message outlives the claim tolerance', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
      unclaimedDue: [{ messageId: 'm-old', dueSince: new Date(BASE - CLAIM_STUCK_MS - 1).toISOString() }],
    });
    expect(res.action).toBe('kill-ceiling');
  });

  it('still stops on the ceiling when the only claim is past tolerance', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [claim('m-stuck', CLAIM_STUCK_MS + 1)],
    });
    expect(res.action).toBe('kill-ceiling');
  });

  it('does not let new arrivals keep deferring while an older message waits unclaimed', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
      unclaimedDue: [
        { messageId: 'm-old', dueSince: new Date(BASE - CLAIM_STUCK_MS - 1).toISOString() },
        { messageId: 'm-new', dueSince: new Date(BASE - 200).toISOString() },
      ],
    });
    expect(res.action).toBe('kill-ceiling');
  });

  it('does not let a future-dated message defer the ceiling', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - JUST_OVER_CEILING_MS,
      containerState: null,
      claims: [],
      unclaimedDue: [{ messageId: 'm-skew', dueSince: new Date(BASE + 60_000).toISOString() }],
    });
    expect(res.action).toBe('kill-ceiling');
  });

  it('ignores claims with unparseable timestamps', () => {
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: BASE - 5_000,
      containerState: null,
      claims: [{ messageId: 'x', statusChanged: 'not-a-date' }],
    });
    expect(res.action).toBe('ok');
  });

  it('handles SQLite datetime format correctly (no timezone inflation)', () => {
    // SQLite datetime('now') emits "YYYY-MM-DD HH:MM:SS" in UTC.
    // A claim from 30s ago should NOT trigger kill (tolerance = 60s).
    const claimTime = new Date(BASE - 30_000);
    const sqliteTimestamp = claimTime
      .toISOString()
      .replace('T', ' ')
      .replace(/\.\d+Z$/, '');
    const res = decideStuckAction({
      now: BASE,
      heartbeatMtimeMs: 0,
      containerState: null,
      claims: [{ messageId: 'sqlite-fmt', statusChanged: sqliteTimestamp }],
    });
    expect(res.action).toBe('ok');
  });
});

describe('parseSqliteUtc', () => {
  it('parses ISO 8601 timestamps correctly', () => {
    const ts = '2026-05-10T15:07:36.000Z';
    expect(parseSqliteUtc(ts)).toBe(Date.parse(ts));
  });

  it('parses SQLite datetime format as UTC', () => {
    const sqliteTs = '2026-05-10 15:07:36';
    const isoTs = '2026-05-10T15:07:36.000Z';
    expect(parseSqliteUtc(sqliteTs)).toBe(Date.parse(isoTs));
  });

  it('returns NaN for unparseable strings', () => {
    expect(Number.isNaN(parseSqliteUtc('not-a-date'))).toBe(true);
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Orphan claim cleanup (regression test for the SIGKILL → claim-stuck loop)
//
// Repro of the production bug seen 2026-04-30: container A claimed message M
// (writes processing_ack row with status='processing'). Host kills A by
// absolute-ceiling. Old behavior: messages_in.M was reset to pending but
// processing_ack.M survived. On the next sweep tick, wakeContainer spawned B,
// the same-tick SLA check saw M's stale claim age (hours), and SIGKILL'd B
// before agent-runner could run clearStaleProcessingAcks(). Loop. The fix
// deletes processing_ack 'processing' rows when the host kills/cleans the
// container, breaking the loop atomically.
// ─────────────────────────────────────────────────────────────────────────────

function makeSessionDbs() {
  const rawIn = new Database(':memory:');
  rawIn.exec(`
    CREATE TABLE messages_in (
      id            TEXT PRIMARY KEY,
      seq           INTEGER UNIQUE,
      kind          TEXT NOT NULL,
      timestamp     TEXT NOT NULL,
      status        TEXT DEFAULT 'pending',
      process_after TEXT,
      recurrence    TEXT,
      series_id     TEXT,
      tries         INTEGER DEFAULT 0,
      trigger       INTEGER NOT NULL DEFAULT 1,
      platform_id   TEXT,
      channel_type  TEXT,
      thread_id     TEXT,
      content       TEXT NOT NULL,
      received_at   TEXT
    );
  `);
  const rawOut = new Database(':memory:');
  rawOut.exec(`
    CREATE TABLE processing_ack (
      message_id     TEXT PRIMARY KEY,
      status         TEXT NOT NULL,
      status_changed TEXT NOT NULL
    );
  `);
  return {
    inDb: Object.assign(wrapSqliteInbound(rawIn), { prepare: rawIn.prepare.bind(rawIn) }),
    outDb: Object.assign(wrapSqliteOutbound(rawOut), { prepare: rawOut.prepare.bind(rawOut) }),
  };
}

function fakeSession(): Session {
  return {
    id: 'sess-test',
    agent_group_id: 'ag-test',
    messaging_group_id: null,
    thread_id: null,
    agent_provider: null,
    status: 'active',
    container_status: 'stopped',
    last_active: null,
    created_at: new Date().toISOString(),
  };
}

describe('deleteOrphanProcessingClaims', () => {
  it('removes only processing rows, leaves completed/failed alone', () => {
    const { outDb } = makeSessionDbs();
    const ts = new Date().toISOString();
    outDb.prepare("INSERT INTO processing_ack VALUES ('m-proc', 'processing', ?)").run(ts);
    outDb.prepare("INSERT INTO processing_ack VALUES ('m-done', 'completed', ?)").run(ts);
    outDb.prepare("INSERT INTO processing_ack VALUES ('m-fail', 'failed', ?)").run(ts);

    const removed = outDb.deleteOrphanProcessingClaims();

    expect(removed).toBe(1);
    const remaining = outDb.prepare('SELECT message_id, status FROM processing_ack ORDER BY message_id').all();
    expect(remaining).toEqual([
      { message_id: 'm-done', status: 'completed' },
      { message_id: 'm-fail', status: 'failed' },
    ]);
  });

  it('returns 0 when nothing to clear', () => {
    const { outDb } = makeSessionDbs();
    expect(outDb.deleteOrphanProcessingClaims()).toBe(0);
  });
});

describe('resetStuckProcessingRows — orphan claim cleanup', () => {
  it('deletes orphan processing_ack rows so next sweep tick does not see them', () => {
    const { inDb, outDb } = makeSessionDbs();
    const claimedAt = new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(); // 2h ago

    // messages_in.status stays 'pending' during processing — only the
    // container's processing_ack moves to 'processing'. See
    // src/db/schema.ts header comment on processing_ack.
    inDb
      .prepare(
        "INSERT INTO messages_in (id, seq, kind, timestamp, status, content) VALUES ('m-1', 1, 'chat', ?, 'pending', '{}')",
      )
      .run(claimedAt);
    outDb.prepare("INSERT INTO processing_ack VALUES ('m-1', 'processing', ?)").run(claimedAt);

    // Sanity: the orphan claim is what would trip claim-stuck.
    expect(outDb.getProcessingClaims()).toHaveLength(1);

    _resetStuckProcessingRowsForTesting(inDb, outDb, fakeSession(), 'absolute-ceiling');

    // Regression assertion: orphan claim is gone — next sweep tick will see
    // an empty claims list and not kill the freshly respawned container.
    expect(outDb.getProcessingClaims()).toEqual([]);

    // And the message itself was rescheduled with backoff (existing behavior).
    const row = inDb.prepare('SELECT status, tries, process_after FROM messages_in WHERE id = ?').get('m-1') as {
      status: string;
      tries: number;
      process_after: string | null;
    };
    expect(row.status).toBe('pending');
    expect(row.tries).toBe(1);
    expect(row.process_after).not.toBeNull();
  });

  it('still clears orphan claims even when the inbound message has already been retried (skip path)', () => {
    // Edge case: the inbound row was already rescheduled (process_after in
    // future), so the per-message retry loop skips it. The orphan in
    // processing_ack must still be removed — otherwise the bug remains.
    const { inDb, outDb } = makeSessionDbs();
    const claimedAt = new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString();
    const future = new Date(Date.now() + 60_000).toISOString();

    inDb
      .prepare(
        "INSERT INTO messages_in (id, seq, kind, timestamp, status, process_after, tries, content) VALUES ('m-2', 2, 'chat', ?, 'pending', ?, 1, '{}')",
      )
      .run(claimedAt, future);
    outDb.prepare("INSERT INTO processing_ack VALUES ('m-2', 'processing', ?)").run(claimedAt);

    _resetStuckProcessingRowsForTesting(inDb, outDb, fakeSession(), 'claim-stuck');

    expect(outDb.getProcessingClaims()).toEqual([]);
    const row = inDb.prepare('SELECT tries FROM messages_in WHERE id = ?').get('m-2') as { tries: number };
    expect(row.tries).toBe(1); // not bumped, the skip path held
  });
});

describe('parseSqliteUtc', () => {
  // Regression: SQLite TIMESTAMP strings have no zone marker, but Date.parse
  // treats those as local time. On non-UTC hosts this made every claim look
  // (TZ offset) hours stale and tripped kill-claim on freshly-claimed messages.
  // The helper appends "Z" only when no marker is present, so parsing is
  // always anchored to UTC regardless of host timezone.

  const utcMs = Date.parse('2026-04-20T12:00:00.000Z');

  it('treats a SQLite-style timestamp (no zone) as UTC', () => {
    expect(parseSqliteUtc('2026-04-20 12:00:00')).toBe(utcMs);
    expect(parseSqliteUtc('2026-04-20T12:00:00')).toBe(utcMs);
    expect(parseSqliteUtc('2026-04-20T12:00:00.000')).toBe(utcMs);
  });

  it('preserves an explicit Z marker', () => {
    expect(parseSqliteUtc('2026-04-20T12:00:00.000Z')).toBe(utcMs);
    expect(parseSqliteUtc('2026-04-20T12:00:00z')).toBe(utcMs);
  });

  it('preserves an explicit numeric offset', () => {
    // 14:00+02:00 == 12:00 UTC
    expect(parseSqliteUtc('2026-04-20T14:00:00+02:00')).toBe(utcMs);
    expect(parseSqliteUtc('2026-04-20T14:00:00+0200')).toBe(utcMs);
    // 07:00-05:00 == 12:00 UTC
    expect(parseSqliteUtc('2026-04-20T07:00:00-05:00')).toBe(utcMs);
  });

  it('returns NaN for unparseable input', () => {
    expect(Number.isNaN(parseSqliteUtc('not a date'))).toBe(true);
  });

  it('does not drift across host timezones for SQLite-style input', () => {
    // The helper itself is timezone-independent because it forces UTC parsing.
    // (Verifying the regex branch — without the helper, `Date.parse` of the
    // bare string returns different values depending on the host TZ.)
    const bare = '2026-04-20T12:00:00';
    expect(parseSqliteUtc(bare)).toBe(Date.parse(bare + 'Z'));
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// a2a bounce redrive (Part b). The container marks a bounced handoff with a
// distinct processing_ack status; the host re-arms the still-pending trigger
// with an outage-scale backoff, or dead-letters once the per-class budget is
// spent. Tested via the _redriveBouncedA2aForTesting shim (injected writable DB
// + dead-letter spy) so we touch no filesystem or delivery modules.
// ─────────────────────────────────────────────────────────────────────────────

function makeA2aSessionDbs(): { inDb: Database.Database; outDb: Database.Database } {
  const inDb = new Database(':memory:');
  inDb.exec(`
    CREATE TABLE messages_in (
      id                TEXT PRIMARY KEY,
      seq               INTEGER UNIQUE,
      kind              TEXT NOT NULL,
      timestamp         TEXT NOT NULL,
      status            TEXT DEFAULT 'pending',
      process_after     TEXT,
      tries             INTEGER DEFAULT 0,
      trigger           INTEGER NOT NULL DEFAULT 1,
      platform_id       TEXT,
      channel_type      TEXT,
      thread_id         TEXT,
      source_session_id TEXT,
      content           TEXT NOT NULL
    );
  `);
  const outDb = new Database(':memory:');
  outDb.exec(`
    CREATE TABLE processing_ack (
      message_id     TEXT PRIMARY KEY,
      status         TEXT NOT NULL,
      status_changed TEXT NOT NULL
    );
  `);
  return { inDb, outDb };
}

function insertBounce(
  inDb: Database.Database,
  outDb: Database.Database,
  id: string,
  status: 'bounced-transient' | 'bounced-unknown',
  opts: { tries?: number; channelType?: string; processAfter?: string; sourceSessionId?: string } = {},
) {
  inDb
    .prepare(
      `INSERT INTO messages_in (id, seq, kind, timestamp, status, process_after, tries, channel_type, thread_id, source_session_id, content)
       VALUES (?, ?, 'chat', ?, 'pending', ?, ?, ?, 'gh-issue-o/r-12097', ?, '{}')`,
    )
    .run(
      id,
      Math.floor(Math.random() * 1e9),
      new Date().toISOString(),
      opts.processAfter ?? null,
      opts.tries ?? 0,
      opts.channelType ?? 'agent',
      opts.sourceSessionId ?? 'sess-source',
    );
  outDb.prepare('INSERT INTO processing_ack VALUES (?, ?, ?)').run(id, status, new Date().toISOString());
}

function inRow(inDb: Database.Database, id: string) {
  return inDb.prepare('SELECT status, tries, process_after FROM messages_in WHERE id = ?').get(id) as {
    status: string;
    tries: number;
    process_after: string | null;
  };
}

const noopDeadLetter = () => {};

describe('redriveBouncedA2a', () => {
  it('re-arms a transient bounce with backoff and clears the marker', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    insertBounce(inDb, outDb, 'h1', 'bounced-transient', { tries: 0 });

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);

    const row = inRow(inDb, 'h1');
    expect(row.status).toBe('pending'); // still claimable — NOT failed/completed
    expect(row.tries).toBe(1);
    expect(row.process_after).not.toBeNull();
    // process_after is in the future (backoff applied) …
    expect(parseSqliteUtc(row.process_after!)).toBeGreaterThan(Date.now());
    // … and the marker was cleared only after re-arming.
    expect(getBouncedClaims(outDb)).toEqual([]);
  });

  it('dead-letters a transient bounce once A2A_MAX_TRIES is spent', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    insertBounce(inDb, outDb, 'h2', 'bounced-transient', { tries: 12 }); // >= A2A_MAX_TRIES
    const calls: string[] = [];

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), (_s, r) => calls.push(r.id));

    expect(inRow(inDb, 'h2').status).toBe('failed');
    expect(calls).toEqual(['h2']);
    expect(getBouncedClaims(outDb)).toEqual([]);
  });

  it('dead-letters an UNKNOWN bounce fast (A2A_UNKNOWN_MAX_TRIES=2)', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    // 2 tries already spent → unknown budget exhausted, transient would not be.
    insertBounce(inDb, outDb, 'h3', 'bounced-unknown', { tries: 2 });
    const calls: string[] = [];

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), (_s, r) => calls.push(r.id));

    expect(inRow(inDb, 'h3').status).toBe('failed');
    expect(calls).toEqual(['h3']);
  });

  it('unknown bounce still re-arms while under its small budget', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    insertBounce(inDb, outDb, 'h3b', 'bounced-unknown', { tries: 1 }); // < 2
    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);
    expect(inRow(inDb, 'h3b').status).toBe('pending');
    expect(inRow(inDb, 'h3b').tries).toBe(2);
  });

  it('is idempotent: a bounce already scheduled for the future is left alone', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    const future = new Date(Date.now() + 60_000).toISOString();
    insertBounce(inDb, outDb, 'h4', 'bounced-transient', { tries: 3, processAfter: future });

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);

    // tries NOT bumped, marker left in place for a later tick.
    expect(inRow(inDb, 'h4').tries).toBe(3);
    expect(getBouncedClaims(outDb).map((c) => c.message_id)).toEqual(['h4']);
  });

  it('backoff is capped at 1h per step', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    // tries=10 → 60s * 2^10 ≈ 17h uncapped; must cap at 1h.
    insertBounce(inDb, outDb, 'h5', 'bounced-transient', { tries: 10 });
    const before = Date.now();
    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);
    const pa = parseSqliteUtc(inRow(inDb, 'h5').process_after!);
    expect(pa - before).toBeLessThanOrEqual(3_600_000 + 5_000); // cap + slack
    expect(pa - before).toBeGreaterThan(3_500_000);
  });

  it('re-arms a bounced TASK claim (channel_type NULL) with backoff so the container can poll it again', () => {
    // Regression (prod 2026-07-17..08-04): a `*/5` task bounced transiently and
    // its ack row survived 18 days. getPendingMessages filters on ackedIds, so
    // the container reported "0 pending" forever while messages_in stayed
    // 'pending' and tries stayed 0; handleRecurrence only advances a series on
    // completion, so the whole schedule froze. Tasks never set
    // platform/channel/thread, so channel_type is NULL — not the 'agent' edge.
    const { inDb, outDb } = makeA2aSessionDbs();
    const past = new Date(Date.now() - 3_600_000).toISOString();
    inDb
      .prepare(
        `INSERT INTO messages_in (id, seq, kind, timestamp, status, process_after, tries, channel_type, thread_id, source_session_id, content)
         VALUES ('task-frozen', 5242, 'task', ?, 'pending', ?, 0, NULL, NULL, NULL, '{}')`,
      )
      .run(new Date().toISOString(), past);
    outDb
      .prepare("INSERT INTO processing_ack VALUES ('task-frozen', 'bounced-transient', ?)")
      .run(new Date().toISOString());

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);

    // The claim is gone — that is what makes the row pollable again.
    expect(getBouncedClaims(outDb)).toEqual([]);
    // The row is still pending, with one try charged and a short backoff, so a
    // gateway outage cannot turn the retry into a respawn loop.
    const row = inRow(inDb, 'task-frozen');
    expect(row.status).toBe('pending');
    expect(row.tries).toBe(1);
    expect(parseSqliteUtc(row.process_after!)).toBeGreaterThan(Date.now());
  });

  it('fails a bounced TASK claim once its 3 tries are spent, without a dead-letter', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    insertBounce(inDb, outDb, 'task-spent', 'bounced-transient', { tries: 3 });
    // Tasks never set platform/channel/thread, so channel_type is NULL.
    inDb.prepare("UPDATE messages_in SET channel_type = NULL, kind = 'task' WHERE id = 'task-spent'").run();
    const calls: string[] = [];

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), (_s, r) => calls.push(r.id));

    expect(inRow(inDb, 'task-spent').status).toBe('failed');
    expect(calls).toEqual([]);
    expect(getBouncedClaims(outDb)).toEqual([]);
  });

  it('does nothing when there are no bounced claims', () => {
    const { inDb, outDb } = makeA2aSessionDbs();
    // A normal completed row must be ignored (not a bounce).
    inDb
      .prepare(
        "INSERT INTO messages_in (id, seq, kind, timestamp, status, channel_type, content) VALUES ('ok', 1, 'chat', ?, 'pending', 'agent', '{}')",
      )
      .run(new Date().toISOString());
    outDb.prepare("INSERT INTO processing_ack VALUES ('ok', 'completed', ?)").run(new Date().toISOString());

    _redriveBouncedA2aForTesting(inDb, outDb, fakeSession(), noopDeadLetter);

    expect(inRow(inDb, 'ok').status).toBe('pending');
    expect(inRow(inDb, 'ok').tries).toBe(0);
  });
});

describe('getIdleBounceSince', () => {
  it('returns the oldest bounce time only while no turn holds a processing claim', () => {
    const { outDb } = makeA2aSessionDbs();
    expect(getIdleBounceSince(outDb)).toBeNull();
    outDb.prepare("INSERT INTO processing_ack VALUES ('b2', 'bounced-transient', '2026-12-13 02:40:00')").run();
    outDb.prepare("INSERT INTO processing_ack VALUES ('b1', 'bounced-unknown', '2026-12-13 02:31:00')").run();
    outDb.prepare("INSERT INTO processing_ack VALUES ('c1', 'completed', '2026-12-13 02:00:00')").run();
    expect(getIdleBounceSince(outDb)).toBe('2026-12-13 02:31:00');
    outDb.prepare("INSERT INTO processing_ack VALUES ('p1', 'processing', '2026-12-13 02:45:00')").run();
    expect(getIdleBounceSince(outDb)).toBeNull();
  });
});

describe('getDueInboundMessages', () => {
  it('lists due trigger messages by the later of receive time and process_after', () => {
    const { inDb } = makeSessionDbs();
    const insert = inDb.prepare(
      `INSERT INTO messages_in (id, kind, timestamp, status, process_after, trigger, content)
       VALUES (?, ?, ?, ?, ?, ?, '{}')`,
    );
    insert.run('chat', 'chat', '2026-04-20T12:00:00.000Z', 'pending', null, 1);
    insert.run('task', 'task', '2026-04-20T11:00:00.000Z', 'pending', '2026-04-20T11:30:00.000Z', 1);
    insert.run('late', 'chat', '2026-04-20T11:00:00.000Z', 'pending', null, 1);
    inDb.prepare("UPDATE messages_in SET received_at = '2026-04-20T12:00:00.000Z' WHERE id = 'late'").run();
    insert.run('context', 'chat', '2026-04-20T12:00:00.000Z', 'pending', null, 0);
    insert.run('system', 'system', '2026-04-20T12:00:00.000Z', 'pending', null, 1);
    insert.run('done', 'chat', '2026-04-20T12:00:00.000Z', 'completed', null, 1);
    insert.run('future', 'task', '2026-04-20T12:00:00.000Z', 'pending', '2999-01-01T00:00:00.000Z', 1);

    expect(inDb.getDueInboundMessages().sort((a, b) => a.messageId.localeCompare(b.messageId))).toEqual([
      { messageId: 'chat', dueSince: '2026-04-20T12:00:00.000Z' },
      { messageId: 'late', dueSince: '2026-04-20T12:00:00.000Z' },
      { messageId: 'task', dueSince: '2026-04-20T11:30:00.000Z' },
    ]);
  });
});

describe('shouldCloseTaskSession', () => {
  it('closes a spent per-task session (no live tasks, no container)', () => {
    expect(shouldCloseTaskSession('system:tasks:task-1', false, 0)).toBe(true);
  });

  it('keeps it while a task is still live (recurring re-armed, or pending/paused)', () => {
    expect(shouldCloseTaskSession('system:tasks:task-1', false, 1)).toBe(false);
  });

  it('keeps it while its container is running (mid-fire)', () => {
    expect(shouldCloseTaskSession('system:tasks:task-1', true, 0)).toBe(false);
  });

  it('never touches non-task sessions', () => {
    expect(shouldCloseTaskSession('telegram:12345', false, 0)).toBe(false);
    expect(shouldCloseTaskSession(null, false, 0)).toBe(false);
  });
});
