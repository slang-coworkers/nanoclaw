/**
 * SQL operations on per-session inbound/outbound DBs.
 *
 * These are NOT the central app DB — they're the cross-mount SQLite files
 * shared between host and container. Callers own the connection lifecycle
 * (open-write-close per op). See session-manager.ts header for invariants.
 */
import fs from 'fs';

import Database from 'better-sqlite3';

import { createInboundRecord, failureClassOf, isFailedAck, isGatedAck } from '../model.js';
import type { InboundWrite } from '../model.js';
import type { PendingTriggerRow } from '../types.js';
import { INBOUND_SCHEMA, OUTBOUND_SCHEMA } from './schema.js';

/**
 * The session-DB handle type, published BY the SQLite driver.
 *
 * Host code that legitimately needs a raw handle (the a2a bounce sweep,
 * runaway detection) imports this rather than `better-sqlite3` directly, so
 * the dependency points at the driver seam instead of reaching past it. If a
 * non-SQLite mailbox is ever composed, those call sites are the ones this
 * alias makes findable.
 */
export type SessionDbHandle = Database.Database;

/** Apply the inbound or outbound schema to a DB file. Idempotent. */
export function ensureSchema(dbPath: string, schema: 'inbound' | 'outbound'): void {
  const db = new Database(dbPath);
  // Fresh files only (a no-op once the file has tables): create session DBs in
  // incremental auto-vacuum mode so history GC can hand freed pages back to the
  // filesystem without a full VACUUM (see reclaim.ts). Must precede the first
  // CREATE TABLE. journal_mode stays DELETE (cross-mount visibility).
  db.pragma('auto_vacuum = INCREMENTAL');
  db.pragma('journal_mode = DELETE');
  db.exec(schema === 'inbound' ? INBOUND_SCHEMA : OUTBOUND_SCHEMA);
  db.close();
}

/** Open the inbound DB for a session (host reads/writes). */
export function openInboundDb(dbPath: string): Database.Database {
  const db = new Database(dbPath);
  db.pragma('journal_mode = DELETE');
  db.pragma('busy_timeout = 5000');
  return db;
}

/** Open the outbound DB for a session (host reads only). */
export function openOutboundDb(dbPath: string): Database.Database {
  const db = new Database(dbPath, { readonly: true });
  db.pragma('busy_timeout = 5000');
  return db;
}

/** Open the outbound DB for a session with write access (host direct-write path). */
export function openOutboundDbWritable(dbPath: string): Database.Database {
  const db = new Database(dbPath);
  db.pragma('journal_mode = DELETE');
  db.pragma('busy_timeout = 5000');
  return db;
}

/** Alias: open outbound DB read-write. Only safe to call when no container is running. */
export const openOutboundDbRw = openOutboundDbWritable;

/**
 * Roll back the hot rollback journal that a writer killed mid-transaction left
 * beside `dbPath`, and return true when one was rolled back.
 *
 * Session DBs use `journal_mode = DELETE`, so a writer that dies inside a write
 * transaction leaves `<db>-journal` holding the pages it changed. SQLite undoes
 * them on the next open that may write; a read-only connection is refused
 * instead ("attempt to write a readonly database"). The host reads outbound.db
 * read-only only, so after its container is killed mid-write every host read of
 * that session fails until something opens the file read-write. This is that
 * open: the first read through a read-write connection performs the rollback.
 * SQLite rolls back only a journal that no live connection holds a lock on, so a
 * writer that is still running is never undone. Call it only when no container is
 * running for the session: the host then is the one writer of outbound.db.
 */
export function rollBackHotJournal(dbPath: string): boolean {
  const journal = `${dbPath}-journal`;
  if (!fs.existsSync(journal) || fs.statSync(journal).size === 0) return false;
  const db = new Database(dbPath);
  try {
    db.pragma('busy_timeout = 5000');
    db.prepare('SELECT count(*) FROM sqlite_master').get();
  } finally {
    db.close();
  }
  return !fs.existsSync(journal);
}

export function upsertSessionRouting(
  db: Database.Database,
  routing: { channel_type: string | null; platform_id: string | null; thread_id: string | null },
): void {
  db.prepare(
    `INSERT INTO session_routing (id, channel_type, platform_id, thread_id)
     VALUES (1, @channel_type, @platform_id, @thread_id)
     ON CONFLICT(id) DO UPDATE SET
       channel_type = excluded.channel_type,
       platform_id  = excluded.platform_id,
       thread_id    = excluded.thread_id`,
  ).run(routing);
}

export interface DestinationRow {
  name: string;
  display_name: string | null;
  type: 'channel' | 'agent';
  channel_type: string | null;
  platform_id: string | null;
  agent_group_id: string | null;
}

export function replaceDestinations(db: Database.Database, entries: DestinationRow[]): void {
  const tx = db.transaction((rows: DestinationRow[]) => {
    db.prepare('DELETE FROM destinations').run();
    const stmt = db.prepare(
      `INSERT INTO destinations (name, display_name, type, channel_type, platform_id, agent_group_id)
       VALUES (@name, @display_name, @type, @channel_type, @platform_id, @agent_group_id)`,
    );
    for (const row of rows) stmt.run(row);
  });
  tx(entries);
}

// ---------------------------------------------------------------------------
// messages_in
// ---------------------------------------------------------------------------

/**
 * Next even seq number for host-owned inbound.db.
 *
 * Exported so the scheduling module's task helpers can maintain the
 * host-writes-even-seq invariant without duplicating the logic. Not part of
 * the general public API — used only by this SQLite driver.
 */
export function nextEvenSeq(db: Database.Database): number {
  const maxSeq = (db.prepare('SELECT COALESCE(MAX(seq), 0) AS m FROM messages_in').get() as { m: number }).m;
  return maxSeq < 2 ? 2 : maxSeq + 2 - (maxSeq % 2);
}

// Stored-timestamp shape contract for messages_in: always an ISO-8601 UTC
// string. Historically some callers slipped `Date.now()` in as a number,
// which SQLite stored as REAL and printed back as "<ms>.0" — unparseable by
// Date.parse and able to bisect downstream sorts via NaN poisoning. We guard
// at the insert site so the corruption can't re-enter the DB.
function toIsoTimestamp(raw: unknown, field: string): string {
  if (typeof raw === 'string') {
    const s = raw.trim();
    if (/^\d+(\.\d+)?$/.test(s)) {
      const n = Number(s);
      if (Number.isFinite(n)) return new Date(n).toISOString();
    }
    const parsed = Date.parse(s);
    if (Number.isFinite(parsed)) return new Date(parsed).toISOString();
    throw new Error(`insertMessage: unparseable ${field} "${raw}"`);
  }
  if (typeof raw === 'number' && Number.isFinite(raw)) {
    return new Date(raw).toISOString();
  }
  if (raw instanceof Date) return raw.toISOString();
  throw new Error(`insertMessage: invalid ${field} type ${typeof raw}`);
}

export function insertMessage(db: Database.Database, message: InboundWrite, sequence = nextEvenSeq(db)): void {
  // Normalize BEFORE createInboundRecord: upstream's parseIsoTimestamp rejects
  // anything that isn't already an exact ISO string, whereas toIsoTimestamp
  // heals the numeric/Date shapes that historically reached this write path
  // (see c2e5b14b). Coercing first keeps the guard and satisfies the parser.
  const record = createInboundRecord(
    {
      ...message,
      timestamp: toIsoTimestamp(message.timestamp, 'timestamp'),
      processAfter: message.processAfter == null ? null : toIsoTimestamp(message.processAfter, 'processAfter'),
    },
    sequence,
  );
  db.prepare(
    `INSERT INTO messages_in (id, seq, kind, timestamp, status, platform_id, channel_type, thread_id, content, process_after, recurrence, series_id, trigger, source_session_id, on_wake, received_at)
     VALUES (@id, @sequence, @kind, @timestamp, @status, @platformId, @channelType, @threadId, @content, @processAfter, @recurrence, @seriesId, @trigger, @sourceSessionId, @onWake, @receivedAt)`,
  ).run({
    ...record,
    trigger: record.trigger ? 1 : 0,
    onWake: record.onWake ? 1 : 0,
    receivedAt: new Date().toISOString(),
  });
}

/**
 * Idempotent variant of `insertMessage` for a caller-chosen DETERMINISTIC id
 * (`insertMessage` above always throws on an id collision — correct for its
 * callers, which generate a fresh random id per call). `INSERT ... ON
 * CONFLICT(id) DO NOTHING`, matching the same idempotent-insert pattern
 * `upsertSessionRouting` (this file) and `writeOutboundDirect`
 * (session-manager.ts) already use elsewhere in this codebase.
 *
 * Returns `{inserted: true}` for a first-ever insert, or `{inserted: false,
 * existing}` when a row with this id already existed — the caller (NanoClaw #1
 * "set ceiling v2": the host writing its deterministic
 * `cost-ceiling-adjustment:<id>` control message) is responsible for verifying
 * `existing.kind`/`existing.content` match byte-for-byte before treating a
 * conflict as a safe idempotent retry; this function does not compare bodies
 * itself; it only reports what is actually on file.
 */
export function insertMessageIfAbsent(
  db: Database.Database,
  message: InboundWrite,
  sequence = nextEvenSeq(db),
): { inserted: true } | { inserted: false; existing: { kind: string; content: string } } {
  const record = createInboundRecord(
    {
      ...message,
      timestamp: toIsoTimestamp(message.timestamp, 'timestamp'),
      processAfter: message.processAfter == null ? null : toIsoTimestamp(message.processAfter, 'processAfter'),
    },
    sequence,
  );
  const info = db
    .prepare(
      `INSERT INTO messages_in (id, seq, kind, timestamp, status, platform_id, channel_type, thread_id, content, process_after, recurrence, series_id, trigger, source_session_id, on_wake, received_at)
       VALUES (@id, @sequence, @kind, @timestamp, @status, @platformId, @channelType, @threadId, @content, @processAfter, @recurrence, @seriesId, @trigger, @sourceSessionId, @onWake, @receivedAt)
       ON CONFLICT(id) DO NOTHING`,
    )
    .run({
      ...record,
      trigger: record.trigger ? 1 : 0,
      onWake: record.onWake ? 1 : 0,
      receivedAt: new Date().toISOString(),
    });

  if (info.changes > 0) return { inserted: true };

  const existing = db.prepare('SELECT kind, content FROM messages_in WHERE id = ?').get(message.id) as
    { kind: string; content: string } | undefined;
  // The INSERT targeted this exact id and hit ON CONFLICT — the row MUST
  // exist. A missing row here would mean it was deleted between the conflict
  // and this read, which nothing in this codebase does to messages_in rows.
  if (!existing) throw new Error(`insertMessageIfAbsent: conflicted on id=${message.id} but no row found on re-read`);
  return { inserted: false, existing };
}

export function countDueMessages(db: Database.Database): number {
  return (
    db
      .prepare(
        `SELECT COUNT(*) as count FROM messages_in
       WHERE status = 'pending'
         AND trigger = 1
         AND (process_after IS NULL OR SUBSTR(REPLACE(REPLACE(process_after, 'T', ' '), 'Z', ''), 1, 19) <= datetime('now'))`,
      )
      .get() as { count: number }
  ).count;
}

/**
 * Earliest future `process_after` among pending trigger rows, or null when
 * nothing is scheduled. The sweep's quiet-session skip needs it because a
 * scheduled row becomes due with no file write, so mtimes alone cannot say
 * when to look again (see reconcile-session.ts).
 */
export function getNextDueAt(db: Database.Database): string | null {
  // Compare and return the NORMALIZED form ('YYYY-MM-DD HH:MM:SS', UTC): rows
  // are written both as JS ISO ('T'…'Z') and as SQLite datetime() text, and a
  // raw MIN() over mixed forms sorts 'T' after ' ' — it could pick a later row.
  // parseSqliteUtc() reads the normalized form as UTC.
  const row = db
    .prepare(
      `SELECT MIN(SUBSTR(REPLACE(REPLACE(process_after, 'T', ' '), 'Z', ''), 1, 19)) AS next FROM messages_in
       WHERE status = 'pending'
         AND trigger = 1
         AND process_after IS NOT NULL
         AND SUBSTR(REPLACE(REPLACE(process_after, 'T', ' '), 'Z', ''), 1, 19) > datetime('now')`,
    )
    .get() as { next: string | null } | undefined;
  return row?.next ?? null;
}

/**
 * Pending trigger rows, oldest first. A row falls due once it is both written
 * and past its `process_after`, so its `dueAt` is the later of `timestamp` and
 * `process_after`.
 *
 * With `dueForMs`, only the rows that have been due for at least that long
 * now. The closed-session rule uses it so that a row which lands as its
 * session closes is not retired in the same pass.
 *
 * With `passedOverMs`, only the rows this session's runner has passed over for
 * at least that long. "Passed over" is read from the mailbox itself, so it needs no clock and no
 * extra state. The runner claims every due trigger row it can consume in one
 * batch, so if it consumed an ordinary trigger row that was written
 * `passedOverMs` or more after row R fell due, R was due and visible on that
 * poll and the runner left it. Consider a session whose runner completed a
 * chat row on 2026-11-16 while a `system` row has been due since 2026-09-30:
 * that row has been passed over for 47 days. A session that consumed nothing
 * since R fell due — its group paused, its cost cap stopped, its host down —
 * has passed over nothing, so its held rows are never listed and run when the
 * session resumes.
 *
 * Only completed rows count as consumption, and `system` and `cost_override`
 * rows do not count: the first are read by a tool's own poll, the second are
 * the control rows a cost-stopped runner still consumes while it holds
 * everything else. The newest such row by `seq` stands in for the newest
 * consumption; `seq` follows write order.
 */
export function getPendingTriggerRows(
  db: Database.Database,
  opts: { passedOverMs?: number; dueForMs?: number } = {},
): PendingTriggerRow[] {
  const utc = (col: string) => `SUBSTR(REPLACE(REPLACE(${col}, 'T', ' '), 'Z', ''), 1, 19)`;
  const due = `MAX(${utc('timestamp')}, ${utc('COALESCE(process_after, timestamp)')})`;
  const seconds = (ms: number) => Math.max(0, Math.floor(ms / 1000));
  const where = ["status = 'pending'", 'trigger = 1'];
  const params: Array<string | number> = [];
  if (opts.passedOverMs !== undefined) {
    const consumed = db
      .prepare(
        `SELECT ${utc('timestamp')} AS at FROM messages_in
          WHERE trigger = 1 AND status = 'completed' AND kind NOT IN ('system', 'cost_override')
          ORDER BY seq DESC LIMIT 1`,
      )
      .get() as { at: string } | undefined;
    if (!consumed) return [];
    where.push(`datetime(${due}, '+' || ? || ' seconds') <= ?`);
    params.push(seconds(opts.passedOverMs), consumed.at);
  }
  if (opts.dueForMs !== undefined) {
    where.push(`datetime(${due}, '+' || ? || ' seconds') <= datetime('now')`);
    params.push(seconds(opts.dueForMs));
  }
  return db
    .prepare(`SELECT id, kind, ${due} AS dueAt FROM messages_in WHERE ${where.join(' AND ')} ORDER BY seq`)
    .all(...params) as PendingTriggerRow[];
}

export function getDueInboundMessages(
  db: Database.Database,
): Array<{ id: string; receivedAt: string; processAfter: string | null }> {
  return db
    .prepare(
      `SELECT id, COALESCE(received_at, timestamp) AS receivedAt, process_after AS processAfter FROM messages_in
       WHERE status = 'pending'
         AND trigger = 1
         AND kind != 'system'
         AND (process_after IS NULL OR datetime(process_after) <= datetime('now'))`,
    )
    .all() as Array<{ id: string; receivedAt: string; processAfter: string | null }>;
}

export function markMessageFailed(db: Database.Database, messageId: string): void {
  db.prepare("UPDATE messages_in SET status = 'failed' WHERE id = ?").run(messageId);
}

export function retryWithBackoff(db: Database.Database, messageId: string, backoffSec: number): void {
  // Compute the future timestamp in JS to avoid string-interpolating backoffSec
  // into SQL (SQL injection risk if the caller ever passes untrusted input).
  const futureMs = Date.now() + Math.max(0, Math.floor(backoffSec)) * 1000;
  const processAfter = new Date(futureMs).toISOString();
  db.prepare(`UPDATE messages_in SET tries = tries + 1, process_after = ? WHERE id = ?`).run(processAfter, messageId);
}

export function getMessageForRetry(
  db: Database.Database,
  messageId: string,
  status: string,
): { id: string; tries: number; processAfter: string | null } | undefined {
  return db
    .prepare('SELECT id, tries, process_after as processAfter FROM messages_in WHERE id = ? AND status = ?')
    .get(messageId, status) as { id: string; tries: number; processAfter: string | null } | undefined;
}

export function syncProcessingAcks(inDb: Database.Database, outDb: Database.Database): void {
  const completed = outDb
    .prepare(
      "SELECT message_id, status FROM processing_ack WHERE status IN ('completed', 'failed', 'script-skip:error', 'script-skip:gated')",
    )
    .all() as Array<{ message_id: string; status: string }>;

  if (completed.length === 0) return;

  // `script-skip:error` (pre-task script crashed) and a plain `failed` both land
  // as a FAILED run — semantically true, and it lets recurrence derive the
  // trailing failed streak from the occurrence rows themselves (no stored
  // counter). The SELECT above has always fetched `failed`; mapping it to
  // `completed` threw away the runner's own verdict.
  const completeStmt = inDb.prepare(
    "UPDATE messages_in SET status = 'completed', gated = ? WHERE id = ? AND status NOT IN ('completed', 'failed')",
  );
  const failStmt = inDb.prepare(
    `UPDATE messages_in SET status = 'failed', failure_class = ?
       WHERE id = ? AND status NOT IN ('completed', 'failed')`,
  );
  inDb.transaction(() => {
    for (const { message_id, status } of completed) {
      if (isFailedAck(status)) failStmt.run(failureClassOf(status), message_id);
      else completeStmt.run(isGatedAck(status) ? 1 : 0, message_id);
    }
  })();
}

export interface ProcessingClaim {
  message_id: string;
  status_changed: string;
}

/** Return processing_ack rows still in 'processing' with their claim timestamps. */
export function getProcessingClaims(outDb: Database.Database): ProcessingClaim[] {
  return outDb
    .prepare("SELECT message_id, status_changed FROM processing_ack WHERE status = 'processing'")
    .all() as ProcessingClaim[];
}

/** The subset of `messageIds` that hold a processing_ack row of any status. */
export function getAckedMessageIds(outDb: Database.Database, messageIds: readonly string[]): Set<string> {
  const stmt = outDb.prepare('SELECT 1 FROM processing_ack WHERE message_id = ?');
  return new Set(messageIds.filter((id) => stmt.get(id) !== undefined));
}

/**
 * Delete orphan 'processing' rows from processing_ack (host-side cleanup by path).
 * Only call when the container is NOT running — avoids concurrent writes.
 */
export function clearOrphanProcessingAcks(outDbPath: string): void {
  const db = openOutboundDbWritable(outDbPath);
  try {
    db.prepare("DELETE FROM processing_ack WHERE status = 'processing'").run();
  } finally {
    db.close();
  }
}

/**
 * Delete orphan 'processing' rows on an already-open DB handle. Called by the
 * host after killing a container so the leftover claim doesn't trip claim-stuck
 * on the next sweep tick (which would kill the freshly respawned container
 * before its agent-runner can run its own startup cleanup).
 *
 * Safe because the host only writes to outbound.db when no container is
 * running (we just killed it). Returns the number of rows deleted.
 */
export function deleteOrphanProcessingClaims(outDb: Database.Database): number {
  return outDb.prepare("DELETE FROM processing_ack WHERE status = 'processing'").run().changes;
}

/**
 * The status_changed of the oldest bounced claim, or null when there is none or
 * a turn holds a 'processing' claim. A non-null value means the container is
 * idle and a bounce is parked in its outbound.db.
 */
export function getIdleBounceSince(outDb: Database.Database): string | null {
  const row = outDb
    .prepare(
      `SELECT (SELECT COUNT(*) FROM processing_ack WHERE status = 'processing') AS processing,
              (SELECT MIN(status_changed) FROM processing_ack
                WHERE status IN ('bounced-transient', 'bounced-unknown')) AS oldest`,
    )
    .get() as { processing: number; oldest: string | null };
  return row.processing > 0 ? null : row.oldest;
}

export interface BouncedClaim {
  message_id: string;
  status: 'bounced-transient' | 'bounced-unknown';
}

/**
 * Return processing_ack rows the container marked as a transient a2a bounce
 * (markBounced in the agent-runner). These are handoffs whose recipient turn
 * errored on a transient/unknown provider fault and delivered nothing — the
 * trigger `messages_in` row is still `pending` (syncProcessingAcks ignores these
 * statuses). The host redrive sweep re-arms them; see redriveBouncedA2a.
 */
export function getBouncedClaims(outDb: Database.Database): BouncedClaim[] {
  return outDb
    .prepare("SELECT message_id, status FROM processing_ack WHERE status IN ('bounced-transient', 'bounced-unknown')")
    .all() as BouncedClaim[];
}

/**
 * Delete SPECIFIC bounced-claim rows by id on an already-open writable handle.
 * Only the ids passed are removed — never a blanket clear — so an unrelated
 * bounce that arrived concurrently is left for the next sweep. Only call when
 * the container is NOT running (single-writer). Returns rows deleted.
 */
export function deleteBouncedClaims(outDb: Database.Database, ids: string[]): number {
  if (ids.length === 0) return 0;
  const stmt = outDb.prepare('DELETE FROM processing_ack WHERE message_id = ?');
  let n = 0;
  const tx = outDb.transaction((list: string[]) => {
    for (const id of list) n += stmt.run(id).changes;
  });
  tx(ids);
  return n;
}

/**
 * Fetch the fields needed to redrive/dead-letter a bounced a2a trigger: its
 * retry counter, backoff gate, the a2a edge type, and the lineage back to the
 * delegating session (source_session_id). Returns undefined if the row is no
 * longer pending (already re-armed, completed, or failed).
 */
export function getBouncedTriggerRow(
  db: Database.Database,
  messageId: string,
):
  | {
      id: string;
      tries: number;
      processAfter: string | null;
      channelType: string | null;
      sourceSessionId: string | null;
      threadId: string | null;
      platformId: string | null;
    }
  | undefined {
  return db
    .prepare(
      `SELECT id, tries, process_after AS processAfter, channel_type AS channelType,
              source_session_id AS sourceSessionId, thread_id AS threadId, platform_id AS platformId
         FROM messages_in WHERE id = ? AND status = 'pending'`,
    )
    .get(messageId) as
    | {
        id: string;
        tries: number;
        processAfter: string | null;
        channelType: string | null;
        sourceSessionId: string | null;
        threadId: string | null;
        platformId: string | null;
      }
    | undefined;
}

export interface ContainerState {
  current_tool: string | null;
  tool_declared_timeout_ms: number | null;
  tool_started_at: string | null;
  updated_at: string;
}

/**
 * Read the container's current tool-in-flight state, if any. Returns null
 * when either the table doesn't exist yet (older session DB) or no tool is
 * active. Host sweep reads this to widen stuck-detection tolerance while
 * Bash is running with a long declared timeout.
 */
export function getContainerState(outDb: Database.Database): ContainerState | null {
  try {
    const row = outDb
      .prepare(
        `SELECT current_tool, tool_declared_timeout_ms, tool_started_at, updated_at
           FROM container_state WHERE id = 1`,
      )
      .get() as ContainerState | undefined;
    return row ?? null;
  } catch {
    // Table not present on older session DBs — treat as "no tool in flight".
    return null;
  }
}

// ---------------------------------------------------------------------------
// messages_out (read-only from host)
// ---------------------------------------------------------------------------

export interface OutboundMessage {
  id: string;
  seq: number | null;
  in_reply_to: string | null;
  timestamp: string;
  deliver_after: string | null;
  recurrence: string | null;
  kind: string;
  platform_id: string | null;
  channel_type: string | null;
  thread_id: string | null;
  content: string;
}

export interface GcInboundOptions {
  /** ISO instant; rows older than this are eligible. */
  cutoffIso: string;
  /**
   * A later cutoff for consumed `ncl` replies (`cli-resp-*` system rows). A
   * reply is read once by the call that asked for it; nothing reads it again,
   * and one session's replies can reach gigabytes inside the main window.
   * Ignored unless it is later than `cutoffIso`.
   */
  cliReplyCutoffIso?: string;
  /** This session's outbound.db; needed to tell an orphan `delivered` row from a live one. */
  outboundPath?: string;
  /**
   * Rows deleted per DELETE statement and statements per call (per table).
   * Bounds the synchronous work one call does on a huge mailbox; `more` in the
   * result says another call has work left. Defaults: 2000 × 2.
   */
  chunkRows?: number;
  maxChunks?: number;
}

export interface GcInboundResult {
  systemRows: number;
  deliveredRows: number;
  /** True when a chunk budget ran out before the backlog did. */
  more: boolean;
}

/**
 * Host-side mailbox history GC (the host owns inbound.db).
 *
 * Prod 2026-09-26: one session's inbound.db held 187,625 consumed `cli_response`
 * rows (2.6 GB) — every `ncl` reply ever written back to it, never pruned —
 * and a 193k-row `delivered` table. Nothing in the system deletes either.
 *
 *   - consumed system frames (`kind='system'`, terminal status) older than the
 *     cutoff go; consumed `ncl` replies go from the later `cliReplyCutoffIso`;
 *     chat/task rows are the conversation and stay;
 *   - `delivered` rows older than the cutoff go ONLY when their messages_out
 *     row no longer exists. A `delivered` row whose message still exists is
 *     the only thing standing between that message and a redelivery, so the
 *     order of the two GCs is: runner drops delivered messages_out first
 *     (see agent-runner sqliteGcOutboundHistory), host drops the orphans after.
 *   - the newest messages_in row (MAX(seq)) is never deleted: the host
 *     allocates the next inbound seq from MAX(seq) of this table alone, so
 *     dropping it would hand out a seq an agent may still reference.
 *   - deletes are chunked (`rowid IN (SELECT … LIMIT n)`), at most
 *     `maxChunks` per table per call, so a 70k-row backlog is worked off over
 *     several calls instead of one long synchronous statement.
 */
export function gcInboundHistory(db: Database.Database, opts: GcInboundOptions): GcInboundResult {
  const norm = (col: string) => `SUBSTR(REPLACE(REPLACE(${col}, 'T', ' '), 'Z', ''), 1, 19)`;
  const cutoff = opts.cutoffIso.replace('T', ' ').replace('Z', '').slice(0, 19);
  const chunk = Math.max(1, opts.chunkRows ?? 2000);
  const maxChunks = Math.max(1, opts.maxChunks ?? 2);
  let more = false;
  const drain = (run: () => number): number => {
    let total = 0;
    for (let i = 0; i < maxChunks; i++) {
      const n = run();
      total += n;
      if (n < chunk) return total;
    }
    more = true;
    return total;
  };
  // Rowid order is insertion order, so the oldest (deletable) rows come first
  // and each chunk's scan stops early.
  const delSystem = db.prepare(
    `DELETE FROM messages_in WHERE rowid IN (
       SELECT rowid FROM messages_in
        WHERE kind = 'system' AND status IN ('completed', 'failed') AND ${norm('timestamp')} < ?
          AND seq < (SELECT MAX(seq) FROM messages_in)
        LIMIT ?)`,
  );
  let systemRows = drain(() => delSystem.run(cutoff, chunk).changes);
  const cliCutoff = opts.cliReplyCutoffIso?.replace('T', ' ').replace('Z', '').slice(0, 19);
  if (cliCutoff && cliCutoff > cutoff) {
    const delCliReplies = db.prepare(
      `DELETE FROM messages_in WHERE rowid IN (
         SELECT rowid FROM messages_in
          WHERE kind = 'system' AND status IN ('completed', 'failed') AND id LIKE 'cli-resp-%'
            AND ${norm('timestamp')} < ?
            AND seq < (SELECT MAX(seq) FROM messages_in)
          LIMIT ?)`,
    );
    systemRows += drain(() => delCliReplies.run(cliCutoff, chunk).changes);
  }
  let deliveredRows = 0;
  if (opts.outboundPath && fs.existsSync(opts.outboundPath)) {
    db.prepare('ATTACH DATABASE ? AS outb').run(opts.outboundPath);
    try {
      const delDelivered = db.prepare(
        `DELETE FROM delivered WHERE rowid IN (
           SELECT rowid FROM delivered
            WHERE ${norm('delivered_at')} < ?
              AND NOT EXISTS (SELECT 1 FROM outb.messages_out m WHERE m.id = delivered.message_out_id)
            LIMIT ?)`,
      );
      deliveredRows = drain(() => delDelivered.run(cutoff, chunk).changes);
    } finally {
      db.exec('DETACH DATABASE outb');
    }
  }
  return { systemRows, deliveredRows, more };
}

/**
 * Close `ncl` replies nobody is waiting for any more.
 *
 * The host answers an in-container `ncl` call by writing a pending
 * `cli-resp-<requestId>` system row (trigger=0); the requester polls for it and
 * acks it `completed` through processing_ack. When the requester has already
 * given up (its poll timed out, the container restarted, the turn aborted) the
 * reply lands with no reader and stays `pending` forever — prod 2026-10-16: 412
 * such rows in one session over 19 days, counted as "blocked" by operators.
 *
 * A reply's `timestamp` is written AFTER dispatch, and its requester started
 * polling BEFORE the request was even sent, so once a reply is older than the
 * requester's whole poll window no live requester can still read it. The caller
 * passes that window (plus a margin) as the cutoff. Only pending `system` rows
 * whose id carries the `cli-resp-` prefix are touched; a re-run finds nothing
 * new (idempotent). Rows are marked `completed`, so the regular history GC
 * reclaims them like any consumed reply.
 */
export function expireOrphanedCliResponses(db: Database.Database, cutoffIso: string): number {
  const cutoff = cutoffIso.replace('T', ' ').replace('Z', '').slice(0, 19);
  return db
    .prepare(
      `UPDATE messages_in SET status = 'completed'
       WHERE kind = 'system' AND status = 'pending' AND id LIKE 'cli-resp-%'
         AND SUBSTR(REPLACE(REPLACE(timestamp, 'T', ' '), 'Z', ''), 1, 19) < ?`,
    )
    .run(cutoff).changes;
}

export interface DueOutboundOptions {
  /**
   * This session's inbound.db. When given, rows already recorded in its
   * `delivered` table are excluded IN SQL (the file is ATTACHed for the query),
   * so a long-lived session no longer costs a full scan of its whole outbound
   * history on every poll.
   */
  inboundPath?: string;
  /** Max rows returned, oldest first. Only applied together with the SQL delivered-filter. */
  limit?: number;
  /** Called when the attached query could not run and the full scan was used instead. */
  onFallback?: (err: unknown) => void;
}

/**
 * Outbound rows due for delivery, oldest first.
 *
 * Prod 2026-09-27: the Orchestrator's tick session had 193k `messages_out`
 * rows and a 193k-row `delivered` set, both read in full on every 1 s poll —
 * hundreds of MB/s of page-cache reads on the host's single thread. With
 * `inboundPath` the delivered set stays inside SQLite (`NOT EXISTS`, served by
 * the PRIMARY KEY index on delivered.message_out_id) and the result is capped.
 *
 * A LIMIT is only safe together with that filter: on the unfiltered scan the
 * oldest rows are the delivered ones, so a cap would return nothing new and
 * starve every undelivered row behind them. The fallback therefore stays a
 * full, uncapped scan — exactly the pre-existing behaviour.
 */
export function getDueOutboundMessages(db: Database.Database, opts: DueOutboundOptions = {}): OutboundMessage[] {
  const limit = opts.limit !== undefined && opts.limit > 0 ? Math.floor(opts.limit) : undefined;
  if (opts.inboundPath) {
    try {
      // ATTACH would CREATE a missing file; never conjure an inbound.db here.
      if (!fs.existsSync(opts.inboundPath)) throw new Error(`inbound mailbox missing: ${opts.inboundPath}`);
      db.prepare('ATTACH DATABASE ? AS inb').run(opts.inboundPath);
      try {
        // Two-phase: the inner query decides WHICH rows are due and undelivered
        // touching only id / deliver_after / timestamp (row headers — a row's
        // `content` lives in overflow pages SQLite never reads for columns it
        // does not need). Only the ≤ limit winners are then read in full. The
        // one-phase `SELECT m.* … ORDER BY timestamp` read every row's content
        // on every 1 s poll: 20-50 MB per poll for a 21k-row session on prod
        // (strace, 2026-09-27).
        return db
          .prepare(
            `SELECT m.* FROM messages_out m
             JOIN (SELECT id FROM messages_out
                     WHERE (deliver_after IS NULL OR datetime(deliver_after) <= datetime('now'))
                       AND NOT EXISTS (SELECT 1 FROM inb.delivered d WHERE d.message_out_id = messages_out.id)
                     ORDER BY timestamp ASC${limit !== undefined ? ' LIMIT ?' : ''}) w ON w.id = m.id
             ORDER BY m.timestamp ASC`,
          )
          .all(...(limit !== undefined ? [limit] : [])) as OutboundMessage[];
      } finally {
        db.exec('DETACH DATABASE inb');
      }
    } catch (err) {
      opts.onFallback?.(err);
    }
  }
  return db
    .prepare(
      `SELECT * FROM messages_out
       WHERE (deliver_after IS NULL OR datetime(deliver_after) <= datetime('now'))
       ORDER BY timestamp ASC`,
    )
    .all() as OutboundMessage[];
}

// ---------------------------------------------------------------------------
// delivered
// ---------------------------------------------------------------------------

export function getDeliveredIds(db: Database.Database): Set<string> {
  return new Set(
    (db.prepare('SELECT message_out_id FROM delivered').all() as Array<{ message_out_id: string }>).map(
      (r) => r.message_out_id,
    ),
  );
}

export function markDelivered(db: Database.Database, messageOutId: string, platformMessageId: string | null): void {
  db.prepare(
    "INSERT OR IGNORE INTO delivered (message_out_id, platform_message_id, status, delivered_at) VALUES (?, ?, 'delivered', ?)",
  ).run(messageOutId, platformMessageId ?? null, new Date().toISOString());
}

export function markDeliveryFailed(db: Database.Database, messageOutId: string): void {
  db.prepare(
    "INSERT OR IGNORE INTO delivered (message_out_id, platform_message_id, status, delivered_at) VALUES (?, NULL, 'failed', ?)",
  ).run(messageOutId, new Date().toISOString());
}

/** Ensure the delivered table has columns added after initial schema. */
export function migrateDeliveredTable(db: Database.Database): void {
  const cols = new Set(
    (db.prepare("PRAGMA table_info('delivered')").all() as Array<{ name: string }>).map((c) => c.name),
  );
  if (!cols.has('platform_message_id')) {
    db.prepare('ALTER TABLE delivered ADD COLUMN platform_message_id TEXT').run();
  }
  if (!cols.has('status')) {
    db.prepare("ALTER TABLE delivered ADD COLUMN status TEXT NOT NULL DEFAULT 'delivered'").run();
  }
}

// LEGACY-COMPAT(v1-tasks): adds columns added to messages_in after the initial
// v2 schema to pre-existing session DBs — this lazy, on-open migration IS the
// upgrade path for old installs (there is no central migration for session
// DBs). No-op on fresh installs where the columns are in the baseline schema.
// Backfills existing rows so invariants hold (series_id = id).
export function migrateMessagesInTable(db: Database.Database): void {
  const cols = new Set(
    (db.prepare("PRAGMA table_info('messages_in')").all() as Array<{ name: string }>).map((c) => c.name),
  );
  if (!cols.has('series_id')) {
    db.prepare('ALTER TABLE messages_in ADD COLUMN series_id TEXT').run();
    db.prepare('UPDATE messages_in SET series_id = id WHERE series_id IS NULL').run();
    db.prepare('CREATE INDEX IF NOT EXISTS idx_messages_in_series ON messages_in(series_id)').run();
  }
  if (!cols.has('trigger')) {
    // All pre-existing rows got written with the old "every inbound wakes
    // the agent" semantics, so backfill 1 and default 1 for new inserts.
    db.prepare('ALTER TABLE messages_in ADD COLUMN trigger INTEGER NOT NULL DEFAULT 1').run();
  }
  if (!cols.has('source_session_id')) {
    // For agent-to-agent return-path routing. NULL on existing rows is fine —
    // their replies fall back to the legacy "newest active session" lookup.
    db.prepare('ALTER TABLE messages_in ADD COLUMN source_session_id TEXT').run();
  }
  if (!cols.has('on_wake')) {
    // 1 = only deliver on the container's first poll (fresh start).
    // All existing rows are normal messages, so default 0.
    db.prepare('ALTER TABLE messages_in ADD COLUMN on_wake INTEGER NOT NULL DEFAULT 0').run();
  }
  if (!cols.has('failure_class')) {
    // Why a failed occurrence failed: 'script' (pre-task script crashed) or
    // 'turn' (the agent turn itself errored). Only 'script' may auto-pause a
    // series, so the two cannot share one status. NULL on existing rows — a
    // historical failure was necessarily a script failure, but leaving it NULL
    // means an old streak cannot resurrect a pause; see trailingFailedRuns.
    db.prepare('ALTER TABLE messages_in ADD COLUMN failure_class TEXT').run();
  }
  if (!cols.has('gated')) {
    // 1 = the pre-task script answered wakeAgent:false, so this completed
    // occurrence never woke the agent. Existing rows default to 0 (woke):
    // before the marker a gated fire was acked as a plain completion, so the
    // history cannot be reconstructed; counts are honest from the deploy on.
    db.prepare('ALTER TABLE messages_in ADD COLUMN gated INTEGER NOT NULL DEFAULT 0').run();
  }
  if (!cols.has('received_at')) {
    // When the host wrote the row. NULL on existing rows is fine — readers
    // fall back to the platform timestamp.
    db.prepare('ALTER TABLE messages_in ADD COLUMN received_at TEXT').run();
  }
  // Inboxes created before this index existed (see INBOUND_SCHEMA).
  db.prepare('CREATE INDEX IF NOT EXISTS idx_messages_in_trigger_seq ON messages_in("trigger", seq)').run();
}

/**
 * Look up an inbound row's source_session_id by its message id. Returns null
 * if the row doesn't exist or the column is NULL (channel inbound or
 * pre-migration a2a inbound). Used by a2a routing to route replies back to
 * the originating session.
 */
export function getInboundSourceSessionId(db: Database.Database, messageId: string): string | null {
  const row = db.prepare('SELECT source_session_id FROM messages_in WHERE id = ?').get(messageId) as
    { source_session_id: string | null } | undefined;
  return row?.source_session_id ?? null;
}

/**
 * Find the source_session_id of the most recent a2a inbound row from a
 * specific peer (by agent group id). Used as a peer-affinity fallback in
 * a2a routing when an outbound reply has no `in_reply_to` (e.g. the
 * container's send_message MCP tool path didn't thread the batch's
 * in_reply_to through).
 *
 * Heuristic: "the last time this peer talked to me on this thread, which
 * session was it?" When `threadId` is provided, the lookup filters to
 * inbound rows on that exact thread — this is the multi-thread case
 * (e.g. a parent dispatches to one peer agent group on two distinct
 * threads; replying without a thread filter would route to whichever
 * thread happened to be most-recent overall, even if the sender
 * explicitly addressed a different one). When `threadId` is null/omitted
 * (single-thread peer relationship, or unthreaded a2a), the lookup falls
 * back to most-recent regardless of thread — preserving the original
 * single-thread behavior.
 *
 * Returns null when no prior a2a inbound from that peer (on the matching
 * thread, when filtered) carries a non-null source_session_id (typical
 * for pre-migration installs and brand-new dispatches).
 */
export function getMostRecentPeerSourceSessionId(
  db: Database.Database,
  peerAgentGroupId: string,
  threadId?: string | null,
): string | null {
  if (threadId) {
    const row = db
      .prepare(
        `SELECT source_session_id FROM messages_in
          WHERE channel_type = 'agent'
            AND platform_id = ?
            AND thread_id = ?
            AND source_session_id IS NOT NULL
          ORDER BY seq DESC
          LIMIT 1`,
      )
      .get(peerAgentGroupId, threadId) as { source_session_id: string | null } | undefined;
    return row?.source_session_id ?? null;
  }
  const row = db
    .prepare(
      `SELECT source_session_id FROM messages_in
        WHERE channel_type = 'agent'
          AND platform_id = ?
          AND source_session_id IS NOT NULL
        ORDER BY seq DESC
        LIMIT 1`,
    )
    .get(peerAgentGroupId) as { source_session_id: string | null } | undefined;
  return row?.source_session_id ?? null;
}
