/**
 * Approval advice — a recommended action for every approval card, advisory
 * only. The person who decides still clicks Approve or Reject; this module
 * cannot click, cannot answer, cannot change or delay a card, and a
 * recommendation never becomes a default.
 *
 * This build is SHADOW ONLY. With NANOCLAW_APPROVAL_ADVICE=shadow, each new
 * approval request gets advice from the rules-only recommender, logged to
 * `approval_recommendations` next to the human decision and reject reason.
 * Nothing is shown; cards are exactly as before. Any other value (or unset)
 * is off: no advice is computed and no outcome is recorded. A later change
 * adds showing advice, after the agreement report
 * (scripts/approval-advice-report.ts) has been read.
 *
 * Flow:
 *   requestApproval ─(row written, not awaited)→ adviseShadow
 *     classify (host) → history (host) → facts + quoted text
 *     → runRecommender (≤ 5 s, validated, capped) → insertRecommendation
 *   approval resolved → recordAdviceOutcome (outcome, approver, reject reason)
 *
 * Holdout: 1 approval in 10 (fixed by its id) is marked `holdout`. Advice is
 * still computed for it; once advice is shown, holdout cards will show none,
 * so the report can tell how far shown advice sways decisions.
 *
 * Credential-gateway holds (src/gateway-approval-coordinator.ts) use their own
 * card path and are not covered by this build.
 */
import { getDb } from '../../db/connection.js';
import { envValue } from '../../env.js';
import { log } from '../../log.js';
import {
  registerApprovalRequestedHandler,
  registerApprovalResolvedHandler,
  type ApprovalRequestedEvent,
  type ApprovalResolvedEvent,
} from '../approvals/index.js';
import { classify } from './classes.js';
import { buildFacts } from './facts.js';
import { sha256Hex, stableStringify } from './hash.js';
import { runRecommender, type Recommender } from './recommender.js';
import { rulesRecommender } from './rules.js';
import { getHistory, insertRecommendation, recordOutcome } from './store.js';

export const ADVICE_ENV = 'NANOCLAW_APPROVAL_ADVICE';

export type AdviceMode = 'off' | 'shadow';

let warnedValue: string | null = null;

/** Read at call time, so a change to the env file takes effect without a restart. */
export function adviceMode(): AdviceMode {
  const raw = (process.env[ADVICE_ENV] ?? envValue(ADVICE_ENV) ?? '').trim().toLowerCase();
  if (raw === 'shadow') return 'shadow';
  if (raw !== '' && raw !== 'off' && raw !== warnedValue) {
    warnedValue = raw;
    log.warn('Unknown approval-advice mode; advice is off', { [ADVICE_ENV]: raw, supported: ['off', 'shadow'] });
  }
  return 'off';
}

/** 1 approval in 10, fixed by its id. */
export function isHoldout(approvalId: string): boolean {
  return Number.parseInt(sha256Hex(approvalId).slice(0, 8), 16) % 10 === 0;
}

/** Compute and log advice for a new approval request. Never throws; shows nothing. */
export async function adviseShadow(
  event: ApprovalRequestedEvent,
  recommender: Recommender = rulesRecommender,
): Promise<void> {
  if (adviceMode() !== 'shadow') return;
  try {
    const db = getDb();
    const agentGroupId = event.session.agent_group_id;
    const classification = classify(event.action, event.payload);
    const history = await getHistory(db, classification.subject, agentGroupId);
    const { facts, quoted } = buildFacts({
      classification,
      agentGroupId,
      sessionId: event.session.id,
      title: event.title,
      question: event.question,
      history,
    });
    const result = await runRecommender(recommender, facts, quoted);
    const advice = result.advice;
    await insertRecommendation(db, {
      approvalId: event.approvalId,
      action: event.action,
      subject: classification.subject,
      policyClass: classification.policyClass,
      agentGroupId,
      sessionId: event.session.id,
      mode: 'shadow',
      recommender: recommender.id,
      status: result.status,
      rawLean: advice?.rawLean ?? null,
      lean: advice?.lean ?? null,
      cappedBy: advice?.cappedBy ?? null,
      confidence: advice?.confidence ?? null,
      reasonCodes: advice?.reasonCodes ?? null,
      notChecked: advice?.notChecked ?? null,
      injectionSuspected: advice?.injectionSuspected ?? false,
      taint: facts.taint,
      holdout: isHoldout(event.approvalId),
      wouldChange: classification.wouldChange,
      inputHash: sha256Hex(stableStringify({ facts, quoted })),
      latencyMs: result.latencyMs,
      createdAt: new Date().toISOString(),
    });
    log.info('Approval advice logged (shadow)', {
      approvalId: event.approvalId,
      action: event.action,
      policyClass: classification.policyClass,
      status: result.status,
      lean: advice?.lean ?? null,
      rawLean: advice?.rawLean ?? null,
      ...(result.detail ? { detail: result.detail } : {}),
    });
    // eslint-disable-next-line no-catch-all/no-catch-all -- advice is best-effort; a failure here must never reach the approval flow
  } catch (err) {
    log.error('Approval advice failed (shadow)', { approvalId: event.approvalId, action: event.action, err });
  }
}

/** Record the human decision next to the advice. Never throws; does nothing when advice is off. */
export async function recordAdviceOutcome(event: ApprovalResolvedEvent): Promise<void> {
  if (adviceMode() !== 'shadow') return;
  try {
    const recorded = await recordOutcome(getDb(), {
      approvalId: event.approval.approval_id,
      outcome: event.outcome,
      decidedBy: event.userId,
      rejectReason: event.outcome === 'reject' ? (event.reason ?? null) : null,
      decidedAt: new Date().toISOString(),
    });
    if (!recorded) {
      // Advice is written within milliseconds of the row, long before anyone
      // can click. No open row means the card predates shadow mode, or
      // something is wrong — worth seeing either way.
      log.warn('Approval decided with no open advice row (card made before advice was on?)', {
        approvalId: event.approval.approval_id,
        action: event.approval.action,
      });
    }
    // eslint-disable-next-line no-catch-all/no-catch-all -- recording is best-effort; resolution has already happened
  } catch (err) {
    log.error('Approval advice outcome not recorded', { approvalId: event.approval.approval_id, err });
  }
}

registerApprovalRequestedHandler((event) => adviseShadow(event));
registerApprovalResolvedHandler((event) => recordAdviceOutcome(event));
