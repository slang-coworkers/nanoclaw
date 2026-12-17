/**
 * Read/write helpers for the `fix_requests` table: the maintainer requests that
 * let a fixer coworker open a PR for a GitHub issue. Schema and rationale:
 * src/db/migrations/953-fix-requests.ts.
 *
 * Repo names are stored and compared in lower case, because GitHub repo names
 * are case-insensitive and agents type thread ids by hand.
 */
import { getDb } from './connection.js';

export type FixRequestSource = 'label' | 'comment';

export interface FixRequest {
  repo: string;
  issue_number: number;
  delivery_id: string;
  requested_by: string;
  source: FixRequestSource;
  requested_at: string;
}

/**
 * Record that `requestedBy` asked for a fix of `repo#issueNumber`. A second call
 * for the same delivery keeps the first row, so a replayed delivery is harmless.
 * Throws on a database error: the webhook then fails the delivery and the inbox
 * drain retries it, instead of losing the request.
 */
export async function recordFixRequest(req: {
  repo: string;
  issueNumber: number;
  deliveryId: string;
  requestedBy: string;
  source: FixRequestSource;
}): Promise<void> {
  const repo = req.repo.toLowerCase();
  await getDb().run(
    `INSERT INTO fix_requests (repo, issue_number, delivery_id, requested_by, source, requested_at)
     SELECT ?, ?, ?, ?, ?, ?
      WHERE NOT EXISTS (
        SELECT 1 FROM fix_requests WHERE repo = ? AND issue_number = ? AND delivery_id = ?)`,
    repo,
    req.issueNumber,
    req.deliveryId,
    req.requestedBy,
    req.source,
    new Date().toISOString(),
    repo,
    req.issueNumber,
    req.deliveryId,
  );
}

/**
 * Return the fix requests for `repo#issueNumber`, oldest first. Throws on a
 * database error, so the a2a guard fails closed and the delivery retries.
 */
export async function listFixRequests(repo: string, issueNumber: number): Promise<FixRequest[]> {
  return await getDb().all<FixRequest>(
    'SELECT * FROM fix_requests WHERE repo = ? AND issue_number = ? ORDER BY requested_at',
    repo.toLowerCase(),
    issueNumber,
  );
}
