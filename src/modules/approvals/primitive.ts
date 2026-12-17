/**
 * Approvals primitive — the public API that other modules call.
 *
 * Two surfaces:
 *   - `requestApproval()` — queue an approval request, deliver the card to
 *     the right admin DM, record the pending_approvals row. Used by any
 *     module that needs admin confirmation before doing something sensitive.
 *   - `registerApprovalHandler(action, handler)` — called at module import
 *     time. When the admin approves a pending row with matching `action`,
 *     the response handler dispatches into the registered callback. Optional
 *     modules (self-mod, future module gates) register here.
 *
 * Approver picking lives here too — it used to sit in src/access.ts and got
 * folded in with the PR #7 re-tier. The picks functions walk user_roles
 * (owner, global admin, scoped admin) and resolve to a reachable DM via the
 * permissions module's user-dm helper.
 *
 * Tier: default module. Permissions is an optional module, so importing from
 * it here is technically a tier inversion — but the host bundles both with
 * main, and the alternative (a third "permissions-primitive" default module
 * exposing just user-roles/user-dms) is more churn than it's worth. Revisit
 * if either module becomes genuinely optional (see REFACTOR_PLAN open q #3).
 */
import {
  CardTooLongError,
  cardQuestionTooLong,
  normalizeOptions,
  type RawOption,
} from '../../channels/ask-question.js';
import { getMessagingGroup } from '../../db/messaging-groups.js';
import { createPendingApproval, getSession, updatePendingApprovalDelivery } from '../../db/sessions.js';
import { getDeliveryAdapter } from '../../delivery.js';
import { requestWake } from '../../request-wake.js';
import { log } from '../../log.js';
import { writeSessionMessage } from '../../session-manager.js';
import type { MessagingGroup, PendingApproval, Session } from '../../types.js';
import { getAdminsOfAgentGroup, getGlobalAdmins, getOwners } from '../permissions/db/user-roles.js';
import { ensureUserDm } from '../permissions/user-dm.js';

/**
 * Card value for the "Reject with reason…" button. Selecting it doesn't
 * finalize the reject — it holds the row and captures the approver's next DM
 * as a one-line reason relayed to the requesting agent. See reason-capture.ts.
 */
export const REJECT_WITH_REASON_VALUE = 'reject_with_reason';

/**
 * Three-button approval UI. Plain Reject is the instant fast path; "Reject with
 * reason…" opts into the reason-capture flow. Shared by every module approval
 * (create_agent, install_packages, add_mcp_server). Gateway approvals use the
 * core gateway coordinator's two-button decision flow.
 */
const APPROVAL_OPTIONS: RawOption[] = [
  { label: 'Approve', selectedLabel: '✅ Approved', value: 'approve', style: 'primary' },
  { label: 'Reject', selectedLabel: '❌ Rejected', value: 'reject', style: 'danger' },
  { label: 'Reject with reason…', selectedLabel: '📝 Rejected (awaiting reason)', value: REJECT_WITH_REASON_VALUE },
];

// ── Approval handler registry ──
// Modules that want to be called back when an admin approves a pending row
// register here at import time, keyed by the `action` string they used in
// their `requestApproval()` calls.

export interface ApprovalHandlerContext {
  session: Session;
  payload: Record<string, unknown>;
  /**
   * The verified approval row — the grant an approved continuation carries
   * when it re-enters its guarded entry point. Still live here; resolution
   * deletes it after the handler returns, so a grant executes exactly once.
   */
  approval: PendingApproval;
  /** User ID of the admin who approved. Empty string if unknown. */
  userId: string;
  /** Send a system chat message to the requesting agent's session. */
  notify: (text: string) => Promise<void>;
}

export type ApprovalHandler = (ctx: ApprovalHandlerContext) => Promise<void>;

const approvalHandlers = new Map<string, ApprovalHandler>();

export function registerApprovalHandler(action: string, handler: ApprovalHandler): void {
  if (approvalHandlers.has(action)) {
    log.warn('Approval handler re-registered (overwriting)', { action });
  }
  approvalHandlers.set(action, handler);
}

export function getApprovalHandler(action: string): ApprovalHandler | undefined {
  return approvalHandlers.get(action);
}

// ── Approval-resolved callbacks ──
// Modules that want to observe approval resolution (any action, approve or
// reject) register here at import time. The response handler fires every
// registered callback after the admin's decision is applied — e.g. a module
// clearing an "awaiting approval" status indicator it set when the card went
// out. Callback errors are logged and isolated; they never block resolution.
//
// Only authorized clicks resolve an approval (the response handler's
// isAuthorizedApprovalClick gate runs first), so callbacks never fire for
// unauthorized responses.

export interface ApprovalResolvedEvent {
  approval: PendingApproval;
  session: Session;
  outcome: 'approve' | 'reject';
  /** Namespaced user ID (`<channel>:<handle>`) of the resolving admin. Empty string if unknown. */
  userId: string;
  /** The admin's one-line reason, when a reject came through "Reject with reason…" and a reason arrived. */
  reason?: string;
}

export type ApprovalResolvedHandler = (event: ApprovalResolvedEvent) => Promise<void> | void;

const approvalResolvedHandlers: ApprovalResolvedHandler[] = [];

export function registerApprovalResolvedHandler(handler: ApprovalResolvedHandler): void {
  approvalResolvedHandlers.push(handler);
}

/** Fire every registered approval-resolved callback. Called by the response handler. */
export async function notifyApprovalResolved(event: ApprovalResolvedEvent): Promise<void> {
  for (const handler of approvalResolvedHandlers) {
    try {
      await handler(event);
      // eslint-disable-next-line no-catch-all/no-catch-all -- isolation is the contract: one bad callback must not block resolution or other callbacks
    } catch (err) {
      log.error('Approval-resolved handler threw', {
        approvalId: event.approval.approval_id,
        action: event.approval.action,
        outcome: event.outcome,
        err,
      });
    }
  }
}

// ── Approval-requested callbacks ──
// Modules that want to observe new approval requests register here at import
// time (e.g. approval-advice, which logs a shadow recommendation). requestApproval
// fires them once the pending_approvals row exists and does NOT await them: an
// observer can never delay, change or block the card, and it gets no handle on
// the row's resolution. Callback errors are logged and isolated.

export interface ApprovalRequestedEvent {
  approvalId: string;
  action: string;
  /** The payload the registered handler receives on approve — what would actually run. */
  payload: Record<string, unknown>;
  title: string;
  question: string;
  agentName: string;
  session: Session;
  /** The identity the card is routed to; null when the row waits on the dashboard. */
  approverUserId: string | null;
  createdAt: string;
}

export type ApprovalRequestedHandler = (event: ApprovalRequestedEvent) => Promise<void> | void;

const approvalRequestedHandlers: ApprovalRequestedHandler[] = [];

export function registerApprovalRequestedHandler(handler: ApprovalRequestedHandler): void {
  approvalRequestedHandlers.push(handler);
}

/** Fire every registered approval-requested callback. Never throws. */
export async function notifyApprovalRequested(event: ApprovalRequestedEvent): Promise<void> {
  for (const handler of approvalRequestedHandlers) {
    try {
      await handler(event);
      // eslint-disable-next-line no-catch-all/no-catch-all -- isolation is the contract: an observer must never affect the request or other observers
    } catch (err) {
      log.error('Approval-requested handler threw', { approvalId: event.approvalId, action: event.action, err });
    }
  }
}

// ── Approver picking ──

/**
 * Ordered list of user IDs eligible to approve an action for the given agent
 * group. Preference: admins @ that group → global admins → owners.
 */
export async function pickApprover(agentGroupId: string | null): Promise<string[]> {
  const approvers: string[] = [];
  const seen = new Set<string>();
  const add = (id: string): void => {
    if (!seen.has(id)) {
      seen.add(id);
      approvers.push(id);
    }
  };

  if (agentGroupId) {
    for (const r of await getAdminsOfAgentGroup(agentGroupId)) add(r.user_id);
  }
  for (const r of await getGlobalAdmins()) add(r.user_id);
  for (const r of await getOwners()) add(r.user_id);

  return approvers;
}

/**
 * Walk the approver list and return the first (approverId, messagingGroup)
 * pair we can actually deliver to. Returns null if nobody is reachable.
 *
 * Tie-break: prefer approvers reachable on the same channel kind as the
 * origin; else first in list. A same-channel origin resolves through its
 * exact adapter instance.
 */
export async function pickApprovalDelivery(
  approvers: string[],
  originChannelType: string,
  originInstance?: string,
): Promise<{ userId: string; messagingGroup: MessagingGroup } | null> {
  if (originChannelType) {
    for (const userId of approvers) {
      if (channelTypeOf(userId) !== originChannelType) continue;
      const mg = await ensureUserDm(userId, originInstance === undefined ? undefined : { instance: originInstance });
      if (mg) return { userId, messagingGroup: mg };
    }
  }
  for (const userId of approvers) {
    if (originChannelType && channelTypeOf(userId) === originChannelType) continue;
    const mg = await ensureUserDm(userId);
    if (mg) return { userId, messagingGroup: mg };
  }
  return null;
}

function channelTypeOf(userId: string): string {
  const idx = userId.indexOf(':');
  return idx < 0 ? '' : userId.slice(0, idx);
}

/**
 * A card joins the requester's thread only when it lands in the requester's own
 * chat; a thread id from any other chat means nothing in the approver's DM.
 */
export function approvalCardThread(session: Session, target: MessagingGroup): string | null {
  return session.messaging_group_id === target.id ? session.thread_id : null;
}

// ── Request API ──

/** Send a system chat to the agent's session. Used by callers and by the response handler. */
export async function notifyAgent(session: Session, text: string): Promise<void> {
  await notifyAgentWithId(session, text);
}

/** A fresh id for a system chat to an agent's session. */
export function systemMessageId(): string {
  return `sys-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * Send a system chat to the agent's session, like notifyAgent, under `id`, and
 * return the id. A caller that tracks the message (to see when the runner
 * claims it) stores the id before sending, so a failed send leaves a record of
 * the attempt rather than the previous message's.
 */
export async function notifyAgentWithId(session: Session, text: string, id = systemMessageId()): Promise<string> {
  await writeSessionMessage(session.agent_group_id, session.id, {
    id,
    kind: 'chat',
    timestamp: new Date().toISOString(),
    // System notification — channelType='system' / platformId=null so the
    // formatter renders <system-notification> and the routing layer can
    // never resolve self as an a2a destination.
    platformId: null,
    channelType: 'system',
    threadId: null,
    content: JSON.stringify({ text, sender: 'system', senderId: 'system' }),
  });
  const fresh = await getSession(session.id);
  if (fresh) await requestWake(fresh, 'inbound-message');
  return id;
}

export interface RequestApprovalOptions {
  session: Session;
  agentName: string;
  /** Free-form action identifier. Must match the key the consumer registered via registerApprovalHandler. */
  action: string;
  /** JSON-serializable opaque payload. Carried on the pending_approvals row, handed to the handler on approve. */
  payload: Record<string, unknown>;
  /** Card title shown to the admin. */
  title: string;
  /** Card body shown to the admin. */
  question: string;
  /** Deliver the card to this specific user instead of all of the session group's admins. */
  approverUserId?: string;
}

/**
 * Queue an approval request. Picks an approver, delivers the card to their
 * DM, and records the pending_approvals row. Fire-and-forget from the
 * caller's perspective — the admin's response kicks off the registered
 * approval handler for this action via the response dispatcher.
 */
export async function requestApproval(opts: RequestApprovalOptions): Promise<void> {
  const { session, action, payload, title, question, agentName, approverUserId } = opts;

  // The approver must see the whole request: refuse what a card can't show in full.
  const tooLong = cardQuestionTooLong(title, question);
  if (tooLong) {
    await notifyAgent(session, `${action} failed: ${tooLong}. Shorten the request and try again.`);
    return;
  }

  const approvers = approverUserId ? [approverUserId] : await pickApprover(session.agent_group_id);
  if (approvers.length === 0) {
    await notifyAgent(session, `${action} failed: no owner or admin configured to approve.`);
    return;
  }

  const origin = session.messaging_group_id ? await getMessagingGroup(session.messaging_group_id) : undefined;
  const originChannelType = origin?.channel_type ?? '';

  // Resolve delivery BEFORE persisting so the row can record the identity the
  // card was routed to (upstream). A null target is NOT fatal here, which is the
  // fork's divergence: the row is still written and stays actionable from the
  // dashboard, so an install with no DM channel queues approvals instead of
  // failing them outright.
  const target = await pickApprovalDelivery(approvers, originChannelType, origin?.instance);

  const approvalId = `appr-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const normalizedOptions = normalizeOptions(APPROVAL_OPTIONS);
  const createdAt = new Date().toISOString();
  const payloadJson = JSON.stringify(payload);
  const created = await createPendingApproval({
    approval_id: approvalId,
    session_id: session.id,
    request_id: approvalId,
    action,
    payload: payloadJson,
    created_at: createdAt,
    agent_group_id: session.agent_group_id,
    channel_type: null,
    platform_id: null,
    platform_message_id: null,
    title,
    question,
    options_json: JSON.stringify(normalizedOptions),
    // The DM'd approver is the identity this card was routed to; recording it
    // makes resolution exact — only that user may decide the row.
    approver_user_id: approverUserId ?? target?.userId ?? null,
  });

  // Observers see the request once its row exists, with the payload exactly as
  // stored (what an approve handler will receive). Deferred past this turn and
  // never awaited: the card below goes out exactly as it would with no
  // observer registered, and before any observer code runs.
  if (created) {
    const event: ApprovalRequestedEvent = {
      approvalId,
      action,
      payload: JSON.parse(payloadJson) as Record<string, unknown>,
      title,
      question,
      agentName,
      session,
      approverUserId: approverUserId ?? target?.userId ?? null,
      createdAt,
    };
    setImmediate(() => void notifyApprovalRequested(event));
  }

  if (!target) {
    log.warn('No DM channel for approval delivery — row persisted for dashboard', { action, approvalId });
    await notifyAgent(session, `${action} pending — awaiting admin review via dashboard.`);
    return;
  }

  const adapter = getDeliveryAdapter();
  if (adapter) {
    try {
      await adapter.deliver(
        target.messagingGroup.channel_type,
        target.messagingGroup.platform_id,
        approvalCardThread(session, target.messagingGroup),
        'chat-sdk',
        JSON.stringify({
          type: 'ask_question',
          questionId: approvalId,
          title,
          question,
          options: APPROVAL_OPTIONS,
        }),
        undefined,
        target.messagingGroup.instance,
      );
      await updatePendingApprovalDelivery(approvalId, {
        channel_type: target.messagingGroup.channel_type,
        platform_id: target.messagingGroup.platform_id,
        platform_message_id: null,
      });
    } catch (err) {
      // nv-main keeps upstream's fail-closed delete in the DM-only case, but
      // this fork has a dashboard that can surface a persisted pending row, so
      // the row is retained (via updatePendingApprovalDelivery above) rather
      // than deleted — an admin can still act on it from the dashboard.
      log.error('Failed to deliver approval card — row persisted for dashboard', { action, approvalId, err });
      // A card the channel refused as too long says why, so the agent can shorten it.
      const reason = err instanceof CardTooLongError ? ` (${err.message})` : '';
      await notifyAgent(
        session,
        `${action} pending — DM delivery failed${reason}, awaiting admin review via dashboard.`,
      );
      return;
    }
  }

  log.info('Approval requested', { action, approvalId, agentName, approver: target.userId });
}
