import type { Migration } from './index.js';

/**
 * `bot_holds` — whether a person has put the hold label (`no-bot` by default) on a
 * GitHub issue or pull request; a2a.send starts no new session on a held item. The
 * webhook writes the row when someone adds or removes the label, or adds `bot-ok`.
 * `changed_at` is the item's `updated_at`, so a replayed older delivery cannot undo
 * a newer change.
 */
export const migration957: Migration = {
  version: 957,
  name: 'bot-holds',
  async up(db) {
    await db.exec(`
      CREATE TABLE IF NOT EXISTS bot_holds (
        repo        TEXT NOT NULL,
        number      INTEGER NOT NULL,
        held        INTEGER NOT NULL,
        changed_by  TEXT NOT NULL,
        changed_at  TEXT NOT NULL,
        delivery_id TEXT NOT NULL,
        PRIMARY KEY (repo, number)
      );
    `);
  },
};
