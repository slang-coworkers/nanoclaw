/**
 * approval_recommendations reads and writes (migration 955).
 *
 * Only this module touches the table, and nothing in the approval flow reads
 * it: the response handler, the reject finalizer and the sweeps decide exactly
 * as they did before this module existed (a test pins that they do not import
 * it). One row per approval; advice is written once, the human outcome once.
 */
import type { DbDriver } from '../../db/driver.js';
import type { Confidence, Lean, PolicyClass, Taint } from './codes.js';

export type Outcome = 'approve' | 'reject';

export interface History {
  approved: number;
  rejected: number;
  /** The most recent decision, or null when there is none. */
  last: Outcome | null;
  /** Up to three most recent reject reasons, newest first. */
  lastRejectReasons: string[];
}

export const EMPTY_HISTORY: History = { approved: 0, rejected: 0, last: null, lastRejectReasons: [] };

const HISTORY_WINDOW = 20;

export interface RecommendationRecord {
  approvalId: string;
  action: string;
  subject: string;
  policyClass: PolicyClass;
  agentGroupId: string;
  sessionId: string;
  mode: string;
  recommender: string;
  status: string;
  rawLean: Lean | null;
  lean: Lean | null;
  cappedBy: string | null;
  confidence: Confidence | null;
  reasonCodes: string[] | null;
  notChecked: string[] | null;
  injectionSuspected: boolean;
  taint: Taint;
  holdout: boolean;
  wouldChange: Record<string, unknown> | null;
  inputHash: string;
  latencyMs: number | null;
  createdAt: string;
}

/** Write the advice for one approval. A second write for the same approval is ignored. */
export async function insertRecommendation(db: DbDriver, r: RecommendationRecord): Promise<boolean> {
  const res = await db.run(
    `INSERT INTO approval_recommendations
       (approval_id, action, subject, policy_class, agent_group_id, session_id, mode, recommender, status,
        raw_lean, lean, capped_by, confidence, reason_codes, not_checked, injection_suspected, taint, holdout,
        would_change, input_hash, latency_ms, created_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
     ON CONFLICT (approval_id) DO NOTHING`,
    r.approvalId,
    r.action,
    r.subject,
    r.policyClass,
    r.agentGroupId,
    r.sessionId,
    r.mode,
    r.recommender,
    r.status,
    r.rawLean,
    r.lean,
    r.cappedBy,
    r.confidence,
    r.reasonCodes ? JSON.stringify(r.reasonCodes) : null,
    r.notChecked ? JSON.stringify(r.notChecked) : null,
    r.injectionSuspected ? 1 : 0,
    r.taint,
    r.holdout ? 1 : 0,
    r.wouldChange ? JSON.stringify(r.wouldChange) : null,
    r.inputHash,
    r.latencyMs,
    r.createdAt,
  );
  return res.changes > 0;
}

export interface OutcomeWrite {
  approvalId: string;
  outcome: Outcome;
  decidedBy: string;
  rejectReason: string | null;
  decidedAt: string;
}

/** Record the human decision. The first decision recorded wins; false when no open row matched. */
export async function recordOutcome(db: DbDriver, w: OutcomeWrite): Promise<boolean> {
  const res = await db.run(
    `UPDATE approval_recommendations
        SET outcome = ?, decided_by = ?, reject_reason = ?, decided_at = ?
      WHERE approval_id = ? AND outcome IS NULL`,
    w.outcome,
    w.decidedBy,
    w.rejectReason,
    w.decidedAt,
    w.approvalId,
  );
  return res.changes > 0;
}

/** Earlier decisions on the same subject from the same agent group. */
export async function getHistory(db: DbDriver, subject: string, agentGroupId: string): Promise<History> {
  const rows = await db.all<{ outcome: string; reject_reason: string | null }>(
    `SELECT outcome, reject_reason FROM approval_recommendations
      WHERE subject = ? AND agent_group_id = ? AND outcome IS NOT NULL
      ORDER BY decided_at DESC
      LIMIT ${HISTORY_WINDOW}`,
    subject,
    agentGroupId,
  );
  const history: History = { approved: 0, rejected: 0, last: null, lastRejectReasons: [] };
  for (const row of rows) {
    const outcome = row.outcome === 'approve' ? 'approve' : row.outcome === 'reject' ? 'reject' : null;
    if (!outcome) continue;
    history.last ??= outcome;
    if (outcome === 'approve') history.approved++;
    else {
      history.rejected++;
      if (row.reject_reason && history.lastRejectReasons.length < 3) history.lastRejectReasons.push(row.reject_reason);
    }
  }
  return history;
}

export interface RecommendationRow {
  approval_id: string;
  action: string;
  subject: string;
  policy_class: string;
  agent_group_id: string;
  mode: string;
  recommender: string;
  status: string;
  raw_lean: string | null;
  lean: string | null;
  capped_by: string | null;
  confidence: string | null;
  reason_codes: string | null;
  injection_suspected: number;
  taint: string;
  holdout: number;
  latency_ms: number | null;
  created_at: string;
  outcome: string | null;
  reject_reason: string | null;
  decided_at: string | null;
}

export async function listRecommendations(db: DbDriver, sinceIso?: string): Promise<RecommendationRow[]> {
  const columns = `approval_id, action, subject, policy_class, agent_group_id, mode, recommender, status,
       raw_lean, lean, capped_by, confidence, reason_codes, injection_suspected, taint, holdout, latency_ms,
       created_at, outcome, reject_reason, decided_at`;
  return sinceIso
    ? db.all<RecommendationRow>(
        `SELECT ${columns} FROM approval_recommendations WHERE created_at >= ? ORDER BY created_at`,
        sinceIso,
      )
    : db.all<RecommendationRow>(`SELECT ${columns} FROM approval_recommendations ORDER BY created_at`);
}
