import type { Migration } from './index.js';

/**
 * `fix_requests` — the maintainer requests that let a fixer coworker work on a
 * GitHub issue. A fixer opens a PR only when a maintainer asks for one: a
 * maintainer adds the fix label (`bot-fix` by default) or comments
 * `@<bot> fix` on the issue. The webhook records each request here before it
 * delivers the event, and a2a.send refuses a fresh fixer session on an issue
 * thread with no row (src/modules/agent-to-agent/fix-request-gate.ts).
 *
 * One row per GitHub delivery, so a replay of the same delivery (the webhook
 * inbox drain) does not add a second row, and every row names who asked.
 */
export const migration953: Migration = {
  version: 953,
  name: 'fix-requests',
  async up(db) {
    await db.exec(`
      CREATE TABLE IF NOT EXISTS fix_requests (
        repo         TEXT NOT NULL,
        issue_number INTEGER NOT NULL,
        delivery_id  TEXT NOT NULL,
        requested_by TEXT NOT NULL,
        source       TEXT NOT NULL,
        requested_at TEXT NOT NULL,
        PRIMARY KEY (repo, issue_number, delivery_id)
      );
    `);
  },
};
