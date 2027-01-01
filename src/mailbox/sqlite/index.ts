import fs from 'fs';
import type Database from 'better-sqlite3';

import { log } from '../../log.js';
import { failureClassOf, isFailedAck, isGatedAck } from '../model.js';
import { sessionMailboxDir, sessionMailboxPath } from './paths.js';
import { mailboxReclaimOptions, reclaimFreePages } from './reclaim.js';
export { inboundDbPath, outboundDbPath, sessionMailboxDir, sessionMailboxPath } from './paths.js';
import {
  countDueMessages,
  expireOrphanedCliResponses,
  getDueInboundMessages,
  deleteOrphanProcessingClaims,
  ensureSchema,
  getContainerState,
  getDeliveredIds,
  getDueOutboundMessages,
  getInboundSourceSessionId,
  getMessageForRetry,
  gcInboundHistory,
  getMostRecentPeerSourceSessionId,
  getAckedMessageIds,
  getNextDueAt,
  getPendingTriggerRows,
  getProcessingClaims,
  insertMessage,
  markDelivered,
  markDeliveryFailed,
  markMessageFailed,
  migrateDeliveredTable,
  migrateMessagesInTable,
  openInboundDb,
  openOutboundDb,
  openOutboundDbRw,
  replaceDestinations,
  retryWithBackoff,
  upsertSessionRouting,
} from './session-db.js';
import {
  createDirectOutboundRecord,
  outboundDelivery,
  parseContainerRecord,
  parseDestinationRecord,
  parseOutboundRecord,
  parseProcessingAckRecord,
  parseSessionRoutingRecord,
  parseTaskRecord,
} from '../model.js';
import {
  cancelAllTasks,
  cancelTask,
  clearRecurrence,
  copyHeldTaskRows,
  compactSupersededOccurrences,
  deleteTask,
  getCompletedRecurring,
  holdTaskSeries,
  insertTaskRow,
  pauseTask,
  releaseHeldTaskRows,
  resumeTask,
  trailingFailedRuns,
  updateTask,
} from './tasks.js';
import type {
  AgentMailbox,
  InboundMailbox,
  MailboxHistoryMessage,
  MailboxSession,
  MailboxSessionKey,
  MailboxTimelineMessage,
  OutboundMailbox,
  ProcessingAck,
  TaskRecord,
  TaskStats,
} from '../types.js';

const SQLITE_TIMESTAMP = /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?$/;

function sqliteTimestamp(value: string): string {
  const source = SQLITE_TIMESTAMP.test(value) ? `${value.replace(' ', 'T')}Z` : value;
  const milliseconds = Date.parse(source);
  return Number.isFinite(milliseconds) ? new Date(milliseconds).toISOString() : value;
}

function applyProcessingAcks(db: Database.Database, acks: ProcessingAck[]): void {
  if (acks.length === 0) return;
  const complete = db.prepare(
    "UPDATE messages_in SET status = 'completed', gated = ? WHERE id = ? AND status NOT IN ('completed', 'failed')",
  );
  const fail = db.prepare(
    `UPDATE messages_in SET status = 'failed', failure_class = ?
       WHERE id = ? AND status NOT IN ('completed', 'failed')`,
  );
  db.transaction(() => {
    // A `failed` ack means the turn ran and did not succeed — the runner writes it
    // from the silent-turn finalizer and the cost-ceiling withhold. Mapping it to
    // `completed` (as this did) discarded the only signal those guards produce, so
    // a fire that never ran still counted as a run.
    for (const ack of acks) {
      if (isFailedAck(ack.status)) fail.run(failureClassOf(ack.status), ack.messageId);
      else complete.run(isGatedAck(ack.status) ? 1 : 0, ack.messageId);
    }
  })();
}

type TaskSqlRow = {
  row_id: string;
  series_id: string | null;
  status: TaskRecord['status'];
  process_after: string | null;
  recurrence: string | null;
  content: string;
  timestamp: string;
  tries: number;
  seq: number;
};

function taskRecord(row: TaskSqlRow): TaskRecord {
  return parseTaskRecord({
    id: row.row_id,
    seriesId: row.series_id,
    status: row.status,
    processAfter: row.process_after === null ? null : sqliteTimestamp(row.process_after),
    recurrence: row.recurrence,
    content: row.content,
    timestamp: sqliteTimestamp(row.timestamp),
    tries: row.tries,
    sequence: row.seq,
  });
}

function listLiveTasks(db: Database.Database, status?: 'pending' | 'paused'): TaskRecord[] {
  const statusSql = status ? 'status = ?' : "status IN ('pending', 'paused')";
  const rows = db
    .prepare(
      `SELECT row_id, series_id, status, process_after, recurrence, content, timestamp, tries, seq
         FROM (
           SELECT id AS row_id, series_id, status, process_after, recurrence, content, timestamp, tries, seq,
                  ROW_NUMBER() OVER (
                    PARTITION BY series_id
                    ORDER BY CASE
                               WHEN status = 'paused' OR datetime(process_after) > datetime('now') THEN 0
                               ELSE 1
                             END,
                             seq ASC
                  ) AS rank
             FROM messages_in
            WHERE kind = 'task' AND ${statusSql}
         )
        WHERE rank = 1
        ORDER BY datetime(process_after) ASC, seq ASC`,
    )
    .all(...(status ? [status] : [])) as TaskSqlRow[];
  return rows.map(taskRecord);
}

function getTask(db: Database.Database, id: string): TaskRecord | undefined {
  const row = db
    .prepare(
      `SELECT id AS row_id, series_id, status, process_after, recurrence, content, timestamp, tries, seq
         FROM messages_in
        WHERE kind = 'task' AND (id = ? OR series_id = ?)
        ORDER BY CASE
                   WHEN status = 'paused' OR (status = 'pending' AND datetime(process_after) > datetime('now')) THEN 0
                   WHEN status = 'pending' THEN 1
                   ELSE 2
                 END,
                 CASE WHEN status IN ('pending', 'paused') THEN seq END ASC,
                 seq DESC
        LIMIT 1`,
    )
    .get(id, id) as TaskSqlRow | undefined;
  return row && taskRecord(row);
}

function getTaskStats(db: Database.Database, seriesId: string): TaskStats {
  const row = db
    .prepare(
      `SELECT
         COUNT(*) FILTER (WHERE status = 'completed') AS runs,
         COUNT(*) FILTER (WHERE status = 'completed' AND gated = 1) AS gated_runs,
         MAX(process_after) FILTER (WHERE status = 'completed') AS last_run,
         COUNT(*) FILTER (WHERE status = 'failed') AS failed_runs
       FROM messages_in
      WHERE kind = 'task' AND (id = ? OR series_id = ?)`,
    )
    .get(seriesId, seriesId) as { runs: number; gated_runs: number; last_run: string | null; failed_runs: number };
  return {
    runs: row.runs,
    gatedRuns: row.gated_runs,
    lastRun: row.last_run === null ? null : sqliteTimestamp(row.last_run),
    failedRuns: row.failed_runs,
  };
}

export function wrapSqliteInbound(
  db: Database.Database,
  nextSequence = () => nextEvenAcross(db),
  opts: { outboundPath?: string } = {},
): InboundMailbox {
  return {
    gcHistory: (cutoffIso, gcOpts) =>
      gcInboundHistory(db, {
        cutoffIso,
        cliReplyCutoffIso: gcOpts?.cliReplyCutoffIso,
        outboundPath: opts.outboundPath,
      }),
    reclaimSpace: () => reclaimFreePages(db, mailboxReclaimOptions()),
    expireOrphanedCliResponses: (cutoffIso) => expireOrphanedCliResponses(db, cutoffIso),
    getPendingTriggerRows: (opts) => getPendingTriggerRows(db, opts),
    setRouting: (routing) => {
      const record = parseSessionRoutingRecord(routing);
      upsertSessionRouting(db, {
        channel_type: record.channelType,
        platform_id: record.platformId,
        thread_id: record.threadId,
      });
    },
    replaceDestinations: (entries) =>
      replaceDestinations(
        db,
        entries.map((entry) => {
          const record = parseDestinationRecord(entry);
          return {
            name: record.name,
            display_name: record.displayName,
            type: record.type,
            channel_type: record.channelType,
            platform_id: record.platformId,
            agent_group_id: record.agentGroupId,
          };
        }),
      ),
    insertMessage: async (message) => insertMessage(db, message, nextSequence()),
    countDueMessages: () => countDueMessages(db),
    nextDueAt: () => getNextDueAt(db),
    getDueInboundMessages: () =>
      getDueInboundMessages(db).map((row) => {
        const received = sqliteTimestamp(row.receivedAt);
        const due = row.processAfter === null ? null : sqliteTimestamp(row.processAfter);
        return { messageId: row.id, dueSince: due !== null && Date.parse(due) > Date.parse(received) ? due : received };
      }),
    markMessageFailed: (messageId) => markMessageFailed(db, messageId),
    retryWithBackoff: (messageId, backoffSec) => retryWithBackoff(db, messageId, backoffSec),
    getMessageForRetry: (messageId, status) => {
      const row = getMessageForRetry(db, messageId, status);
      return (
        row && {
          ...row,
          processAfter: row.processAfter === null ? null : sqliteTimestamp(row.processAfter),
        }
      );
    },
    getInboundRoute: (messageId) => {
      const row = db
        .prepare(
          "SELECT channel_type, platform_id, thread_id FROM messages_in WHERE id = ? AND kind IN ('chat', 'chat-sdk')",
        )
        .get(messageId) as
        { channel_type: string | null; platform_id: string | null; thread_id: string | null } | undefined;
      return row && { channelType: row.channel_type, platformId: row.platform_id, threadId: row.thread_id };
    },
    applyProcessingAcks: (acks) => applyProcessingAcks(db, acks),
    getDeliveredIds: () => getDeliveredIds(db),
    markDelivered: (messageOutId, platformMessageId) => markDelivered(db, messageOutId, platformMessageId),
    markDeliveryFailed: (messageOutId) => markDeliveryFailed(db, messageOutId),
    getInboundSourceSessionId: (messageId) => getInboundSourceSessionId(db, messageId),
    getMostRecentPeerSourceSessionId: (peerAgentGroupId, threadId) =>
      getMostRecentPeerSourceSessionId(db, peerAgentGroupId, threadId),
    hasMessagesFromOtherAgents: (selfAgentGroupId) =>
      db
        .prepare("SELECT 1 FROM messages_in WHERE channel_type = 'agent' AND platform_id != ? LIMIT 1")
        .get(selfAgentGroupId) !== undefined,
    wakeEvidence: () => {
      // Two LIMIT 1 probes, both answered from idx_messages_in_trigger_seq. Only
      // channel traffic counts, as for the conversation root: channel_type
      // 'agent' is host notes and agent-to-agent mail.
      const channelRow = "(channel_type IS NULL OR channel_type NOT IN ('session-echo', 'agent'))";
      if (db.prepare(`SELECT 1 FROM messages_in WHERE trigger = 1 AND ${channelRow} LIMIT 1`).get()) return 'woken';
      const chatter = db
        .prepare(
          `SELECT 1 FROM messages_in WHERE trigger = 0 AND kind IN ('chat', 'chat-sdk') AND ${channelRow} LIMIT 1`,
        )
        .get();
      return chatter ? 'chatter' : 'none';
    },
    insertTask: async (task) => insertTaskRow(db, task, nextSequence()),
    armNextTask: async (originalId, task) => {
      const sequence = nextSequence();
      db.transaction(() => {
        insertTaskRow(db, task, sequence);
        clearRecurrence(db, originalId);
        compactSupersededOccurrences(db, task.seriesId, sequence);
      })();
    },
    holdTaskSeries: (seriesId) => holdTaskSeries(db, seriesId),
    releaseHeldTaskRows: (ids) => releaseHeldTaskRows(db, ids),
    copyHeldTaskRows: (rows) => copyHeldTaskRows(db, rows, nextSequence),
    cancelTask: (taskId) => (taskId === undefined ? cancelAllTasks(db) : cancelTask(db, taskId)),
    pauseTask: (taskId) => pauseTask(db, taskId),
    resumeTask: (taskId) => resumeTask(db, taskId),
    deleteTask: (taskId) => deleteTask(db, taskId),
    updateTask: (taskId, update) => updateTask(db, taskId, update),
    listLiveTasks: (status) => listLiveTasks(db, status),
    getTask: (taskId) => getTask(db, taskId),
    getTaskStats: (seriesId) => getTaskStats(db, seriesId),
    getCompletedRecurring: () =>
      getCompletedRecurring(db).map((row) => ({
        id: row.id,
        content: row.content,
        recurrence: row.recurrence,
        seriesId: row.series_id,
      })),
    trailingFailedRuns: (seriesId, onlyClass) => trailingFailedRuns(db, seriesId, onlyClass),
    clearRecurrence: (messageId) => clearRecurrence(db, messageId),
    countLiveTasks: () =>
      (
        db
          .prepare("SELECT COUNT(*) AS count FROM messages_in WHERE kind = 'task' AND status IN ('pending', 'paused')")
          .get() as { count: number }
      ).count,
    prunePendingMessages: (channelType, before, keep) => {
      const expired = db
        .prepare(
          `DELETE FROM messages_in
            WHERE channel_type = ? AND status = 'pending'
              AND datetime(timestamp) < datetime(?)`,
        )
        .run(channelType, before).changes;
      const overflow = db
        .prepare(
          `DELETE FROM messages_in
            WHERE channel_type = ? AND status = 'pending'
              AND seq NOT IN (
                SELECT seq FROM messages_in
                 WHERE channel_type = ? AND status = 'pending'
                 ORDER BY seq DESC LIMIT ?
              )`,
        )
        .run(channelType, channelType, keep).changes;
      return expired + overflow;
    },
    getInboundHistory: (limit) =>
      (
        db
          .prepare('SELECT timestamp, kind, content FROM messages_in ORDER BY seq DESC LIMIT ?')
          .all(limit) as MailboxHistoryMessage[]
      ).map((row) => ({ ...row, timestamp: sqliteTimestamp(row.timestamp) })),
    getConversationRoot: () => {
      const row = db
        .prepare(
          "SELECT timestamp, content FROM messages_in WHERE kind IN ('chat','chat-sdk') " +
            "AND trigger = 1 AND (channel_type IS NULL OR channel_type NOT IN ('session-echo', 'agent')) " +
            'ORDER BY seq ASC LIMIT 1',
        )
        .get() as MailboxTimelineMessage | undefined;
      return row && { ...row, timestamp: sqliteTimestamp(row.timestamp) };
    },
    findTaskBySeriesSlug: (slug) => {
      const pattern = `${slug}-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]`;
      const row = db
        .prepare(
          `SELECT id AS row_id, series_id, status, process_after, recurrence, content, timestamp, tries, seq
             FROM messages_in
            WHERE kind = 'task' AND series_id GLOB ?
            ORDER BY CASE WHEN status IN ('pending', 'paused') THEN 0 ELSE 1 END, seq DESC
            LIMIT 1`,
        )
        .get(pattern) as TaskSqlRow | undefined;
      return row && taskRecord(row);
    },
  };
}

/**
 * Cap on due outbound rows handed to one delivery poll. Oldest first, so a
 * backlog larger than this simply takes more polls; nothing is skipped.
 */
export const DUE_OUTBOUND_LIMIT = 200;

export function wrapSqliteOutbound(
  source: Database.Database | (() => Database.Database),
  writable: () => Database.Database = () => (typeof source === 'function' ? source() : source),
  nextSequence = () => nextEvenAcross(undefined, writable()),
  /** The inbound DB: its delivered table holds the platform's id for each delivered post. */
  inbound?: Database.Database,
  opts: { inboundPath?: string } = {},
): OutboundMailbox {
  const readable = () => (typeof source === 'function' ? source() : source);
  let fallbackWarned = false;
  let deliveredLookup: Database.Statement | undefined;
  const platformMessageId = (outboundId: string): string | undefined => {
    deliveredLookup ??= inbound?.prepare('SELECT platform_message_id FROM delivered WHERE message_out_id = ?');
    const row = deliveredLookup?.get(outboundId) as { platform_message_id: string | null } | undefined;
    return row?.platform_message_id ?? undefined;
  };
  return {
    getTerminalProcessingAcks: () =>
      (
        readable()
          .prepare(
            "SELECT message_id, status, status_changed FROM processing_ack WHERE status IN ('completed', 'failed', 'script-skip:error', 'script-skip:gated')",
          )
          .all() as Array<{ message_id: string; status: ProcessingAck['status']; status_changed: string }>
      ).map((row) =>
        parseProcessingAckRecord({
          messageId: row.message_id,
          status: row.status,
          statusChanged: sqliteTimestamp(row.status_changed),
        }),
      ),
    getProcessingClaims: () =>
      getProcessingClaims(readable()).map((row) => {
        const record = parseProcessingAckRecord({
          messageId: row.message_id,
          status: 'processing',
          statusChanged: sqliteTimestamp(row.status_changed),
        });
        return { messageId: record.messageId, statusChanged: record.statusChanged };
      }),
    getAckedMessageIds: (messageIds) => getAckedMessageIds(readable(), messageIds),
    deleteOrphanProcessingClaims: () => deleteOrphanProcessingClaims(writable()),
    // The writable connection's first statement rolls a hot journal back (the
    // same connection deleteOrphanProcessingClaims already uses while no
    // container runs).
    recoverResidue: () => {
      writable().prepare('PRAGMA schema_version').get();
    },
    getContainerState: () => {
      const row = getContainerState(readable());
      if (!row) return null;
      const record = parseContainerRecord({
        currentTool: row.current_tool,
        toolDeclaredTimeoutMs: row.tool_declared_timeout_ms,
        toolStartedAt: row.tool_started_at === null ? null : sqliteTimestamp(row.tool_started_at),
        updatedAt: sqliteTimestamp(row.updated_at),
      });
      return {
        currentTool: record.currentTool,
        toolDeclaredTimeoutMs: record.toolDeclaredTimeoutMs,
        toolStartedAt: record.toolStartedAt,
      };
    },
    getDueMessages: (excludeIds) =>
      getDueOutboundMessages(readable(), {
        inboundPath: opts.inboundPath,
        limit: opts.inboundPath ? DUE_OUTBOUND_LIMIT : undefined,
        onFallback: (err) => {
          if (fallbackWarned) return;
          fallbackWarned = true;
          log.warn('Due-outbound SQL filter unavailable — falling back to the full scan for this session', {
            inboundPath: opts.inboundPath,
            err,
          });
        },
      })
        // The JS exclusion stays: it is the whole filter on the fallback path
        // and a harmless no-op when the SQL filter already ran.
        .filter((row) => !excludeIds?.has(String(row.id)))
        .map((row) => {
          try {
            return outboundDelivery(
              parseOutboundRecord({
                id: row.id,
                sequence: row.seq,
                inReplyTo: row.in_reply_to,
                timestamp: sqliteTimestamp(row.timestamp),
                deliverAfter: row.deliver_after === null ? null : sqliteTimestamp(row.deliver_after),
                recurrence: row.recurrence,
                kind: row.kind,
                platformId: row.platform_id,
                channelType: row.channel_type,
                threadId: row.thread_id,
                content: row.content,
              }),
            );
          } catch (err) {
            // One malformed row must not block the whole delivery queue: fall
            // back to a best-effort read so the row goes through the normal
            // per-message retry → mark-failed containment instead of throwing
            // out of the entire drain on every poll.
            log.warn('Malformed outbound row — delivering best-effort', { id: String(row.id), err });
            const text = (value: unknown): string =>
              typeof value === 'string' ? value : value == null ? '' : String(value);
            const nullableText = (value: unknown): string | null => (value == null ? null : String(value));
            return {
              id: text(row.id),
              kind: text(row.kind),
              platformId: nullableText(row.platform_id),
              channelType: nullableText(row.channel_type),
              threadId: nullableText(row.thread_id),
              content: text(row.content),
              inReplyTo: nullableText(row.in_reply_to),
            };
          }
        }),
    writeDirect: async (message) => {
      const writer = writable();
      const sequence = nextSequence();
      const record = createDirectOutboundRecord(message, sequence, new Date().toISOString());
      writer
        .prepare(
          `INSERT OR IGNORE INTO messages_out
             (id, seq, in_reply_to, timestamp, deliver_after, recurrence, kind, platform_id, channel_type, thread_id, content)
           VALUES
             (@id, @sequence, @inReplyTo, @timestamp, @deliverAfter, @recurrence, @kind, @platformId, @channelType, @threadId, @content)`,
        )
        .run(record);
    },
    getOutboundHistory: (limit) =>
      (
        readable()
          .prepare('SELECT id, timestamp, kind, content FROM messages_out ORDER BY seq DESC LIMIT ?')
          .all(limit) as Array<MailboxHistoryMessage & { id: string }>
      ).map(({ id, ...row }) => ({
        ...row,
        timestamp: sqliteTimestamp(row.timestamp),
        platformMessageId: platformMessageId(id),
      })),
    getTopLevelOutbound: (limit) =>
      (
        readable()
          .prepare(
            "SELECT id, timestamp, content FROM messages_out WHERE kind NOT IN ('system','task_log') " +
              "AND (channel_type IS NULL OR channel_type != 'agent') " +
              "AND (thread_id IS NULL OR thread_id = '' OR thread_id LIKE '%:') " +
              'ORDER BY seq DESC LIMIT ?',
          )
          .all(limit) as Array<MailboxTimelineMessage & { id: string }>
      ).map(({ id, ...row }) => ({
        ...row,
        timestamp: sqliteTimestamp(row.timestamp),
        platformMessageId: platformMessageId(id),
      })),
    hasMessagesToOtherAgents: (selfAgentGroupId) =>
      readable()
        .prepare("SELECT 1 FROM messages_out WHERE channel_type = 'agent' AND platform_id != ? LIMIT 1")
        .get(selfAgentGroupId) !== undefined,
  };
}

export class SqliteAgentMailbox implements AgentMailbox {
  /** Inbound DB paths whose legacy-shape migrations already ran this process. */
  private readonly migrated = new Set<string>();

  async exists(key: MailboxSessionKey): Promise<boolean> {
    return fs.existsSync(sessionMailboxPath(key, 'inbound')) && fs.existsSync(sessionMailboxPath(key, 'outbound'));
  }

  prepare(key: MailboxSessionKey): void {
    fs.mkdirSync(sessionMailboxDir(key), { recursive: true });
    const inbound = sessionMailboxPath(key, 'inbound');
    const outbound = sessionMailboxPath(key, 'outbound');
    if (!fs.existsSync(inbound)) ensureSchema(inbound, 'inbound');
    if (!fs.existsSync(outbound)) ensureSchema(outbound, 'outbound');
  }

  async destroy(key: MailboxSessionKey): Promise<void> {
    const inbound = sessionMailboxPath(key, 'inbound');
    this.migrated.delete(inbound);
    for (const side of ['inbound', 'outbound'] as const) {
      const db = sessionMailboxPath(key, side);
      for (const suffix of ['', '-journal', '-shm', '-wal']) fs.rmSync(`${db}${suffix}`, { force: true });
    }
  }

  /**
   * A container killed mid-transaction leaves `outbound.db-journal` behind
   * (journal_mode=DELETE). The host's read-only outbound handle cannot roll a
   * hot journal back, so every host read fails with SQLITE_READONLY_ROLLBACK
   * until a writable connection opens the DB. Only outbound reads can raise it:
   * the host opens inbound.db read-write.
   */
  isRecoverableResidue(err: unknown): boolean {
    return (err as { code?: unknown } | null)?.code === 'SQLITE_READONLY_ROLLBACK';
  }

  async runnerContext(_key: MailboxSessionKey): Promise<null> {
    return null;
  }

  async runnerEnvironment(_key: MailboxSessionKey): Promise<Record<string, string>> {
    return {};
  }

  async session<T>(key: MailboxSessionKey, action: (mailbox: MailboxSession) => T | Promise<T>): Promise<T> {
    const inboundPath = sessionMailboxPath(key, 'inbound');
    if (!(await this.exists(key))) throw new Error(`Mailbox is not prepared: ${key.agentGroupId}/${key.sessionId}`);
    const inbound = openInboundDb(inboundPath);
    let outbound: Database.Database | undefined;
    let outboundWriter: Database.Database | undefined;
    const readableOutbound = () => (outbound ??= openOutboundDb(sessionMailboxPath(key, 'outbound')));
    const writableOutbound = () => (outboundWriter ??= openOutboundDbRw(sessionMailboxPath(key, 'outbound')));
    try {
      if (!this.migrated.has(inboundPath)) {
        migrateMessagesInTable(inbound);
        const deliveredColumns = inbound.prepare("PRAGMA table_info('delivered')").all();
        if (deliveredColumns.length > 0) migrateDeliveredTable(inbound);
        this.migrated.add(inboundPath);
      }
      // Sequences are allocated per file (inbound writes scan messages_in,
      // direct outbound writes scan messages_out) — the host must never read
      // the container-owned outbound.db just to insert an inbound row; the
      // two-DB split exists to avoid exactly that cross-mount coupling.
      return await action({
        ...wrapSqliteInbound(inbound, undefined, { outboundPath: sessionMailboxPath(key, 'outbound') }),
        ...wrapSqliteOutbound(readableOutbound, writableOutbound, undefined, inbound, { inboundPath }),
      });
    } finally {
      inbound.close();
      outbound?.close();
      outboundWriter?.close();
    }
  }
}

function nextEvenAcross(inbound?: Database.Database, outbound?: Database.Database): number {
  const maximum = (db: Database.Database, table: 'messages_in' | 'messages_out') =>
    (db.prepare(`SELECT COALESCE(MAX(seq), 0) AS value FROM ${table}`).get() as { value: number }).value;
  const max = Math.max(inbound ? maximum(inbound, 'messages_in') : 0, outbound ? maximum(outbound, 'messages_out') : 0);
  return max < 2 ? 2 : max + 2 - (max % 2);
}
