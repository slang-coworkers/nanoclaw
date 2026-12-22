/**
 * Read/write helpers for the `bot_holds` table (src/db/migrations/957-bot-holds.ts).
 * Repo names are stored in lower case, as in fix_requests.
 */
import { getDb } from './connection.js';

/** The person who put the hold label on an item, and when. */
export type ActiveBotHold = { changed_by: string; changed_at: string };

export interface BotHoldChange {
  repo: string;
  number: number;
  held: boolean;
  changedBy: string;
  changedAt: string;
  deliveryId: string;
}

/**
 * Record whether `repo#number` is held, unless the stored change is newer. Throws on
 * a database error: the webhook then fails the delivery and the inbox drain retries it.
 */
export async function setBotHold(c: BotHoldChange): Promise<void> {
  const row = [c.repo.toLowerCase(), c.number, c.held ? 1 : 0, c.changedBy, c.changedAt, c.deliveryId];
  await getDb().run(
    `INSERT INTO bot_holds (repo, number, held, changed_by, changed_at, delivery_id) VALUES (?, ?, ?, ?, ?, ?)
     ON CONFLICT (repo, number) DO UPDATE SET held = excluded.held, changed_by = excluded.changed_by,
       changed_at = excluded.changed_at, delivery_id = excluded.delivery_id
     WHERE excluded.changed_at >= bot_holds.changed_at`,
    ...row,
  );
}

/** Return the hold on `repo#number` while the label is on it, else null. Throws on a database error. */
export async function getActiveBotHold(repo: string, number: number): Promise<ActiveBotHold | null> {
  const sql = 'SELECT changed_by, changed_at FROM bot_holds WHERE repo = ? AND number = ? AND held = 1';
  return (await getDb().get<ActiveBotHold>(sql, repo.toLowerCase(), number)) ?? null;
}
