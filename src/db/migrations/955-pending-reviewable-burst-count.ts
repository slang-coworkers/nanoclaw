import { addColumnIfMissing } from './column-guard.js';
import type { Migration } from './index.js';

/**
 * Push count for the review gate's quiet-period release
 * (`pending_reviewable_prs`, migrations 930 and 951).
 *
 *   burst_count  pushes since the PR's last release. The quiet period before
 *                the host sweep releases the row doubles with each one
 *                (quietPeriodMs in src/modules/pending-reviewable/store.ts).
 *
 * Existing rows start at 1, so a row already waiting is released 10 minutes
 * after its last park.
 */
export const migration955: Migration = {
  version: 955,
  name: 'pending-reviewable-burst-count',
  async up(db) {
    if (!(await db.hasTable('pending_reviewable_prs'))) return; // 930 owns the table
    await addColumnIfMissing(db, 'pending_reviewable_prs', 'burst_count INTEGER NOT NULL DEFAULT 1');
  },
};
