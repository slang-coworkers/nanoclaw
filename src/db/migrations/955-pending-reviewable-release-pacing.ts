import { addColumnIfMissing } from './column-guard.js';
import type { Migration } from './index.js';

/**
 * Release pacing for the review gate (`pending_reviewable_prs`, migrations 930
 * and 951; see src/modules/pending-reviewable/store.ts).
 *
 *   burst_count       pushes in the current burst. The quiet period before the
 *                     host sweep releases the row doubles with each one.
 *   last_released_at  when the PR was last released. Unlike `released_at`, a
 *                     newer push does not clear it, so the release spacing still
 *                     sees a review that may be running.
 *
 * Existing rows start at a burst of 1, so a row already waiting is released 10
 * minutes after its last park.
 */
export const migration955: Migration = {
  version: 955,
  name: 'pending-reviewable-release-pacing',
  async up(db) {
    if (!(await db.hasTable('pending_reviewable_prs'))) return; // 930 owns the table
    await addColumnIfMissing(db, 'pending_reviewable_prs', 'burst_count INTEGER NOT NULL DEFAULT 1');
    await addColumnIfMissing(db, 'pending_reviewable_prs', 'last_released_at TEXT');
  },
};
