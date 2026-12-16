import type { Migration } from './index.js';

/**
 * Shadow log of the approval-advice module (src/modules/approval-advice/).
 *
 * One row per approval card: the advice the recommender would give, written
 * when the card is requested, and the human's decision, written when the card
 * is resolved. Nothing in this table is ever shown on a card or read by the
 * approval flow — it exists to measure how often the advice agrees with the
 * person who decides, before any advice is shown.
 *
 * `raw_lean` is what the recommender answered; `lean` is what a card would
 * show after the host's limits (owner-only and loosening kinds never show
 * "approve"; neither does a session whose taint is not known to be clean).
 * `capped_by` names the limit that changed it. Payload values are never
 * stored: `would_change` holds a host-built summary without free text or
 * secrets, and `subject` / `input_hash` are hashes.
 *
 * The outcome columns stay NULL until a person decides; the first decision
 * recorded wins.
 */
export const migration955: Migration = {
  version: 956,
  name: 'approval-recommendations',
  async up(db) {
    await db.exec(`
      CREATE TABLE IF NOT EXISTS approval_recommendations (
        approval_id         TEXT PRIMARY KEY,
        action              TEXT NOT NULL,
        subject             TEXT NOT NULL,
        policy_class        TEXT NOT NULL,
        agent_group_id      TEXT NOT NULL,
        session_id          TEXT NOT NULL,
        mode                TEXT NOT NULL,
        recommender         TEXT NOT NULL,
        status              TEXT NOT NULL,
        raw_lean            TEXT,
        lean                TEXT,
        capped_by           TEXT,
        confidence          TEXT,
        reason_codes        TEXT,
        not_checked         TEXT,
        injection_suspected INTEGER NOT NULL DEFAULT 0,
        taint               TEXT NOT NULL,
        holdout             INTEGER NOT NULL DEFAULT 0,
        would_change        TEXT,
        input_hash          TEXT NOT NULL,
        latency_ms          INTEGER,
        created_at          TEXT NOT NULL,
        outcome             TEXT,
        decided_by          TEXT,
        reject_reason       TEXT,
        decided_at          TEXT
      );
      CREATE INDEX IF NOT EXISTS idx_approval_recommendations_subject
        ON approval_recommendations(subject, agent_group_id);
      CREATE INDEX IF NOT EXISTS idx_approval_recommendations_action
        ON approval_recommendations(action);
    `);
  },
};
