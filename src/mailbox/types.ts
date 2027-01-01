import type {
  ContainerRecord,
  DestinationRecord,
  DirectOutboundWrite,
  FailureClass,
  InboundWrite,
  OutboundDelivery,
  ProcessingAckRecord,
  SessionRoutingRecord,
  TaskRecord as CanonicalTaskRecord,
  TaskWrite,
} from './model.js';

export type {
  ContainerRecord,
  DeliveryRecord,
  DestinationRecord,
  DirectOutboundWrite,
  InboundRecord,
  InboundStatus,
  InboundWrite,
  IsoTimestamp,
  OutboundDelivery,
  OutboundRecord,
  OutboundWrite,
  ProcessingAckRecord,
  ProcessingStatus,
  SessionRoutingRecord,
  StateRecord,
  TaskStatus,
  TaskWrite,
} from './model.js';

export interface MailboxSessionKey {
  agentGroupId: string;
  sessionId: string;
}

export type ProcessingAck = ProcessingAckRecord;
export type Destination = DestinationRecord;
export type SessionRouting = SessionRoutingRecord;
export type InboundMessage = InboundWrite;
export type DirectOutboundMessage = DirectOutboundWrite;

export interface MessageRetry {
  id: string;
  tries: number;
  processAfter: string | null;
}

/** A pending trigger row as the stuck-inbound retirement sees it (see getPendingTriggerRows). */
export interface PendingTriggerRow {
  id: string;
  kind: string;
  /** When the row fell due: the later of `timestamp` and `process_after` (normalized 'YYYY-MM-DD HH:MM:SS', UTC). */
  dueAt: string;
}

export interface InboundRoute {
  channelType: string | null;
  platformId: string | null;
  threadId: string | null;
}

/** A due trigger message, with the later of when the host received it and process_after. */
export interface DueMessage {
  messageId: string;
  dueSince: string;
}

export interface ProcessingClaim {
  messageId: string;
  statusChanged: string;
}

export type ContainerState = Omit<ContainerRecord, 'updatedAt'>;
export type OutboundMessage = OutboundDelivery;
export type Task = TaskWrite;

export interface TaskUpdate {
  prompt?: string;
  script?: string | null;
  scheduleTimezone?: string;
  recurrence?: string | null;
  processAfter?: string;
  // Explicit set of new_session in the stored content JSON.
  //   true  → persist `new_session: true`  (redundant w/ default, explicit opt-in)
  //   false → persist `new_session: false` (opt-out — reader resumes continuation)
  //   undefined → leave the stored value unchanged (caller-side "no-op").
  // Rationale: post-PR #107 the default is fresh-session-on; to preserve the
  // ability to opt out on an existing task, setting false must persist rather
  // than strip the key.
  newSession?: boolean;
}

export type TaskRecord = CanonicalTaskRecord;

/** A live occurrence captured by `holdTaskSeries`, with the status it had before the hold. */
export type HeldTaskRow = TaskWrite & { status: 'pending' | 'paused' };

/** `inFlight`: the series' recurrence sits on a running or not-yet-re-armed row, so it cannot move now. */
export type HeldTaskSeries = { inFlight: true } | { inFlight: false; rows: HeldTaskRow[] };

export interface TaskStats {
  /** Completed occurrences, gated and woke alike. */
  runs: number;
  /** Completed occurrences whose pre-task script answered wakeAgent:false. */
  gatedRuns: number;
  lastRun: string | null;
  failedRuns: number;
}

export interface RecurringMessage {
  id: string;
  content: string;
  recurrence: string;
  seriesId: string;
}

export interface MailboxHistoryMessage {
  timestamp: string;
  kind: string;
  content: string;
  /** Outbound only: the platform's id for the delivered message, when known. */
  platformMessageId?: string;
}

export interface MailboxTimelineMessage {
  timestamp: string;
  content: string;
  /** The platform's id for the message, when known. Lets a read of the platform's history skip it. */
  platformMessageId?: string;
}

export interface MailboxReclaimResult {
  action: 'none' | 'incremental' | 'vacuum' | 'skipped';
  reason?: string;
  fileBytesBefore: number;
  fileBytesAfter: number;
  freeBytesBefore: number;
  liveBytes: number;
  durationMs: number;
}

/** Host-visible inbound mailbox behavior. Storage layout and lifecycle are implementation-private. */
export type WakeEvidence = 'woken' | 'chatter' | 'none';

export interface InboundMailbox {
  setRouting(routing: SessionRouting): void;
  replaceDestinations(entries: Destination[]): void;
  insertMessage(message: InboundMessage): Promise<void>;
  countDueMessages(): number;
  /**
   * Earliest FUTURE `process_after` among pending trigger rows (ISO/SQLite
   * text), or null when nothing is scheduled. Lets the sweep skip a quiet
   * session without missing a timer. Optional so hand-rolled fakes need not
   * implement it — a mailbox without it is simply never skipped.
   */
  nextDueAt?(): string | null;
  /**
   * Drop consumed system frames and orphan `delivered` rows older than the
   * cutoff (host-owned history; see gcInboundHistory). Consumed `ncl` replies
   * go from the earlier `cliReplyCutoffIso` when one is given. Optional for fakes.
   */
  gcHistory?(
    cutoffIso: string,
    opts?: { cliReplyCutoffIso?: string },
  ): { systemRows: number; deliveredRows: number; more?: boolean };
  /**
   * Give freed pages of the HOST-OWNED inbound file back to the filesystem
   * (incremental_vacuum, or a bounded one-time VACUUM on legacy files). Only
   * the file's single writer may call this, and only while the session's
   * container is down. Optional for fakes; see mailbox/sqlite/reclaim.ts.
   */
  reclaimSpace?(): MailboxReclaimResult;
  /**
   * Mark pending `cli-resp-*` replies written before the cutoff `completed`
   * (their requester has given up; see expireOrphanedCliResponses). Returns
   * the number of rows closed. Optional for fakes.
   */
  expireOrphanedCliResponses?(cutoffIso: string): number;
  /**
   * Pending trigger rows, oldest first; with `passedOverMs`, only those the
   * session's runner has passed over for at least that long while consuming
   * newer work, and with `dueForMs`, only those due for at least that long
   * now (see getPendingTriggerRows). Optional for fakes.
   */
  getPendingTriggerRows?(opts?: { passedOverMs?: number; dueForMs?: number }): PendingTriggerRow[];
  /** The pending trigger messages a container would pick up now (system rows excluded). */
  getDueInboundMessages(): DueMessage[];
  markMessageFailed(messageId: string): void;
  retryWithBackoff(messageId: string, backoffSec: number): void;
  getMessageForRetry(messageId: string, status: 'pending' | 'processing'): MessageRetry | undefined;
  /**
   * Where an inbound chat row came from; undefined for any other kind of row.
   * Optional: a mailbox without it derives nothing from its rows.
   */
  getInboundRoute?(messageId: string): InboundRoute | undefined;
  applyProcessingAcks(acks: ProcessingAck[]): void;
  getDeliveredIds(): Set<string>;
  markDelivered(messageOutId: string, platformMessageId: string | null): void;
  markDeliveryFailed(messageOutId: string): void;
  getInboundSourceSessionId(messageId: string): string | null;
  /**
   * `threadId` scopes the peer-affinity fallback to one thread. Omitting it
   * resolves to most-recent-overall, which mis-routes when a parent dispatches
   * to the same peer agent group on two threads — see the SQLite
   * implementation's header for the multi-thread rationale.
   */
  getMostRecentPeerSourceSessionId(peerAgentGroupId: string, threadId?: string | null): string | null;
  /** True once another agent has messaged this session, answered or not. */
  hasMessagesFromOtherAgents(selfAgentGroupId: string): boolean;
  /** Whether anything woke this session, or it holds only silent chat (echoes ignored). */
  wakeEvidence(): WakeEvidence;
  insertTask(task: Task): Promise<void>;
  cancelTask(taskId?: string): number;
  pauseTask(taskId: string): number;
  resumeTask(taskId: string): number;
  deleteTask(taskId: string): number;
  updateTask(taskId: string, update: TaskUpdate): number;
  listLiveTasks(status?: 'pending' | 'paused'): TaskRecord[];
  getTask(taskId: string): TaskRecord | undefined;
  getTaskStats(seriesId: string): TaskStats;
  getCompletedRecurring(): RecurringMessage[];
  trailingFailedRuns(seriesId: string, onlyClass?: FailureClass): number;
  clearRecurrence(messageId: string): void;
  /**
   * Atomically insert a series' next occurrence and clear the recurrence on
   * the completed original — one durable step. Split writes tear on a crash:
   * an inserted next occurrence with the original's recurrence intact
   * re-clones the series on the following tick (duplicate runs), while the
   * reverse order silently kills the series. The same step drops the content
   * of the series' older finished occurrences, so a series keeps one copy of
   * its payload instead of one per run. Durable when the promise resolves,
   * like insertTask.
   */
  armNextTask(originalId: string, task: Task): Promise<void>;
  /** Pause a series' live rows in one step, returning them with their prior status (see `ncl tasks isolate`). */
  holdTaskSeries(seriesId: string): HeldTaskSeries;
  /** Return rows paused by `holdTaskSeries` to pending. */
  releaseHeldTaskRows(ids: readonly string[]): number;
  /** Insert held rows in one transaction, skipping row ids already present; returns rows inserted. */
  copyHeldTaskRows(rows: readonly HeldTaskRow[]): number;
  countLiveTasks(): number;
  prunePendingMessages(channelType: string, before: string, keep: number): number;
  getInboundHistory(limit: number): MailboxHistoryMessage[];
  getConversationRoot(): MailboxTimelineMessage | undefined;
  findTaskBySeriesSlug(slug: string): TaskRecord | undefined;
}

/** Host-visible outbound mailbox behavior. Storage layout and lifecycle are implementation-private. */
export interface OutboundMailbox {
  getTerminalProcessingAcks(): ProcessingAck[];
  getProcessingClaims(): ProcessingClaim[];
  /** The subset of `messageIds` holding a processing_ack row of any status. Optional for fakes. */
  getAckedMessageIds?(messageIds: readonly string[]): Set<string>;
  deleteOrphanProcessingClaims(): number;
  /**
   * Clear crash residue a runtime killed mid-write left behind (see
   * AgentMailbox.isRecoverableResidue). Call only while no runtime can be
   * writing the session (container-runner's mayHaveUnregisteredContainer);
   * isContainerRunning alone is not enough.
   */
  recoverResidue?(): void;
  getContainerState(): ContainerState | null;
  getDueMessages(excludeIds?: ReadonlySet<string>): OutboundMessage[];
  writeDirect(message: DirectOutboundMessage): Promise<void>;
  getOutboundHistory(limit: number): MailboxHistoryMessage[];
  getTopLevelOutbound(limit: number): MailboxTimelineMessage[];
  /** True once this session has messaged another agent, which routes its replies back here. */
  hasMessagesToOtherAgents(selfAgentGroupId: string): boolean;
}

export interface MailboxSession extends InboundMailbox, OutboundMailbox {}

export interface AgentMailbox {
  /** True only when this implementation already owns storage for the key. Must not provision it. */
  exists(key: MailboxSessionKey): Promise<boolean>;
  /** Authorize/provision this implementation's storage for a later session(). */
  prepare(key: MailboxSessionKey): void;
  destroy(key: MailboxSessionKey): Promise<void>;
  /**
   * True when `err` means crash residue blocks the host's reads of a session
   * (for SQLite, a hot journal left by a container killed mid-write, which the
   * read-only outbound handle cannot roll back), so OutboundMailbox.recoverResidue
   * would clear it. Optional: implementations without crash residue omit it.
   */
  isRecoverableResidue?(err: unknown): boolean;
  runnerContext(key: MailboxSessionKey): Promise<unknown>;
  /** Non-secret runner configuration only; never credentials, authorization material, or identity. */
  runnerEnvironment(key: MailboxSessionKey): Promise<Record<string, string>>;
  /**
   * Run one logical operation against a session's mailbox.
   *
   * Contract, both directions:
   * - session() never provisions storage by itself. Callers that intend to
   *   create/write call prepare() first; read-only callers check exists().
   * - Implementations may serialize session() per key while loading and
   *   committing their session state. Callers must therefore NEVER open a
   *   nested session() for the same key from inside an action —
   *   withMailboxSession enforces this. Sessions for other keys, or
   *   sequential sessions, are fine.
   * - The sync MailboxSession methods operate on implementation-managed
   *   session state; their effects need only be durable once session()
   *   resolves. The async writes (insertMessage, insertTask, writeDirect)
   *   must be durable when their own promise resolves — callers wake
   *   containers on the strength of them.
   */
  session<T>(key: MailboxSessionKey, action: (mailbox: MailboxSession) => T | Promise<T>): Promise<T>;
}

export type AgentMailboxFactory = () => AgentMailbox;
