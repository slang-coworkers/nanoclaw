/**
 * pending_reviewable_prs write/read path — the host-side review gate's park queue.
 *
 * A reviewable PR event is parked here (keyed on repo, pr_number) instead of
 * being delivered immediately, when REVIEW_QUIET_GATE is on. The host sweep
 * releases it once the author has stopped pushing for a quiet period (see
 * quietPeriodMs). Each newer push replaces the parked head and restarts the
 * wait, and the wait doubles with every push in the same burst, so a PR that is
 * still being iterated on is reviewed once, on its settled head. CI status is
 * not consulted: a PR whose CI fails still needs a review.
 *
 * Releases are also spaced RELEASE_SPACING_MS apart, oldest due first, because
 * the reviewer runs one review at a time. A burst of ready PRs then waits here,
 * where a newer push still replaces its head, instead of in reviewer sessions.
 *
 * "Newer" is decided by the event's `pull_request.updated_at`, not by arrival
 * order. GitHub can deliver events out of order, and a redelivery from the
 * App's delivery log arrives late with its original payload, so the latest
 * arrival may be the oldest event. The row therefore records the
 * `pr_updated_at` of the event that wrote it, and a release marks the row
 * (`released_at`) instead of deleting it, so the newest event the host has seen
 * for a PR is still known after its review runs. The merged/closed handler
 * deletes the row (deleteParked), so the table holds at most one row per open
 * PR. Migration 951 has the incident that motivated this.
 *
 * `burst_count` counts the pushes in a burst. A park that replaces an
 * unreleased row at a different head adds one. A park after a release also
 * adds one while that release's review may still be running (REVIEW_WINDOW_MS),
 * because the push makes that review stale; after the window it starts again at
 * one. A PR pushed every 15 minutes therefore waits 10, 20, 40, ... minutes
 * instead of being reviewed, and the review discarded, on every push.
 *
 * All functions log and return an empty or `failed` result (never throw) on a
 * database error, matching prMappingExists's defensive convention.
 */
import type { DbDriver } from '../../db/driver.js';
import { log } from '../../log.js';

/**
 * Quiet period before a parked PR is released for review: 10 minutes for a
 * single push, doubling with each further push in the burst, capped at 2
 * hours. A PR pushed once is reviewed soon; a PR its author is still pushing
 * to is not reviewed on every intermediate head.
 */
const QUIET_BASE_MS = 10 * 60_000;
const QUIET_CAP_MS = 120 * 60_000;

/** How long a released review may run: the reviewer workflow's budget from dispatch. */
const REVIEW_WINDOW_MS = 120 * 60_000;

/**
 * Minimum time between two releases, across all repos. A review runs its reviewers one
 * after another for about an hour, and two reviews at once trip the inference API's
 * per-IP rate limit, so a faster release rate only queues work in reviewer sessions.
 */
const RELEASE_SPACING_MS = 60 * 60_000;

/** Return the quiet period for a burst of `burstCount` pushes: min(10 min × 2^(count−1), 120 min). */
export function quietPeriodMs(burstCount: number): number {
  return Math.min(QUIET_BASE_MS * 2 ** (burstCount - 1), QUIET_CAP_MS);
}

export interface ParkedReviewable {
  repo: string;
  prNumber: number;
  headSha: string;
  reason: string;
  /**
   * `pull_request.updated_at` of the event, as `Date#toISOString()`. Two keys
   * in that one format compare correctly as strings, which is how the park
   * write orders events.
   */
  prUpdatedAt: string;
  /** JSON blob of the fields deliverGitHubPrReviewable needs at release time. */
  rawEventJson: string;
}

/**
 * Outcome of a park write: `parked` when this event now owns the PR's row,
 * `superseded` when the row already holds a newer event, `failed` on a
 * database error (logged).
 */
export type ParkResult = 'parked' | 'superseded' | 'failed';

/**
 * Park a reviewable PR unless the host already holds a newer event for it.
 *
 * The conditional upsert replaces the existing row when:
 *  - the incoming event is strictly newer (`pr_updated_at` greater), or
 *  - it is exactly as new and the row is still waiting for release. This keeps a
 *    same-delivery retry idempotent, and two pushes within the same second
 *    keep arrival order, as before, because the payload cannot order them, or
 *  - the row has no `pr_updated_at` (parked before migration 951 from a body
 *    without a readable timestamp), so nothing is known to be newer.
 *
 * A released row is replaced only by a strictly newer event, so a replay of
 * the event that was already reviewed does not park the PR again.
 *
 * Consider a PR parked at head B by a `synchronize` with updated_at 18:51:44Z.
 * A redelivered `synchronize` for the earlier head A (updated_at 18:20:18Z)
 * arrives afterwards. The upsert's WHERE clause is false, the row keeps head
 * B, and this returns `superseded`.
 */
export async function parkReviewable(db: DbDriver, p: ParkedReviewable): Promise<ParkResult> {
  try {
    const result = await db.run(
      `INSERT INTO pending_reviewable_prs
         (repo, pr_number, head_sha, reason, raw_event_json, parked_at, pr_updated_at, released_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
       ON CONFLICT (repo, pr_number) DO UPDATE SET
         head_sha       = excluded.head_sha,
         reason         = excluded.reason,
         raw_event_json = excluded.raw_event_json,
         parked_at      = excluded.parked_at,
         pr_updated_at  = excluded.pr_updated_at,
         burst_count    = CASE
                            WHEN pending_reviewable_prs.released_at IS NOT NULL
                             AND pending_reviewable_prs.released_at <= ? THEN 1
                            WHEN pending_reviewable_prs.head_sha = excluded.head_sha
                              THEN pending_reviewable_prs.burst_count
                            ELSE pending_reviewable_prs.burst_count + 1
                          END,
         released_at    = NULL
       WHERE pending_reviewable_prs.pr_updated_at IS NULL
          OR excluded.pr_updated_at > pending_reviewable_prs.pr_updated_at
          OR (excluded.pr_updated_at = pending_reviewable_prs.pr_updated_at
              AND pending_reviewable_prs.released_at IS NULL)`,
      p.repo,
      p.prNumber,
      p.headSha,
      p.reason,
      p.rawEventJson,
      new Date().toISOString(),
      p.prUpdatedAt,
      new Date(Date.now() - REVIEW_WINDOW_MS).toISOString(),
    );
    if (result.changes === 0) {
      log.info('ci-gate: ignored a reviewable PR event older than the one already held', {
        repo: p.repo,
        pr: p.prNumber,
        head: p.headSha.slice(0, 12),
        reason: p.reason,
        prUpdatedAt: p.prUpdatedAt,
      });
      return 'superseded';
    }
    log.info('ci-gate: parked reviewable PR until its pushes go quiet', {
      repo: p.repo,
      pr: p.prNumber,
      head: p.headSha.slice(0, 12),
      reason: p.reason,
      prUpdatedAt: p.prUpdatedAt,
    });
    return 'parked';
  } catch (e) {
    log.warn('ci-gate: failed to park reviewable PR', { repo: p.repo, pr: p.prNumber, err: String(e).slice(0, 200) });
    return 'failed';
  }
}

/**
 * Return the parked PR to release at `nowMs`, or null. Nothing is released within
 * RELEASE_SPACING_MS of the previous release; otherwise the result is the unreleased row
 * whose quiet period ended first. The table holds at most one row per open PR, so the
 * selection runs here rather than in SQL, where the doubling would need engine-specific
 * date arithmetic.
 */
export async function findNextRelease(
  db: DbDriver,
  nowMs: number,
): Promise<Pick<ParkedReviewable, 'repo' | 'prNumber' | 'headSha' | 'rawEventJson'> | null> {
  try {
    const rows = await db.all<{
      repo: string;
      pr_number: number;
      head_sha: string;
      raw_event_json: string;
      parked_at: string;
      burst_count: number;
      released_at: string | null;
      last_released_at: string | null;
    }>(
      `SELECT repo, pr_number, head_sha, raw_event_json, parked_at, burst_count, released_at, last_released_at
         FROM pending_reviewable_prs`,
    );
    const lastRelease = Math.max(0, ...rows.map((r) => (r.last_released_at ? Date.parse(r.last_released_at) : 0)));
    if (nowMs - lastRelease < RELEASE_SPACING_MS) return null;
    const dueAt = (r: (typeof rows)[number]) => Date.parse(r.parked_at) + quietPeriodMs(r.burst_count);
    const next = rows.filter((r) => r.released_at === null && dueAt(r) <= nowMs).sort((a, b) => dueAt(a) - dueAt(b))[0];
    return next
      ? { repo: next.repo, prNumber: next.pr_number, headSha: next.head_sha, rawEventJson: next.raw_event_json }
      : null;
  } catch (e) {
    log.warn('ci-gate: failed to read parked PRs', { err: String(e).slice(0, 200) });
    return null;
  }
}

/**
 * Mark the PR's row released after its review was delivered. The row stays so
 * that parkReviewable can still tell an old replayed event from a new push.
 * The update matches only the head that was released: if a newer push replaced
 * the row while the release was being delivered, that newer park stays
 * waiting for its own quiet period.
 */
export async function markParkReleased(db: DbDriver, repo: string, prNumber: number, headSha: string): Promise<void> {
  try {
    const now = new Date().toISOString();
    await db.run(
      `UPDATE pending_reviewable_prs SET released_at = ?, last_released_at = ?
        WHERE repo = ? AND pr_number = ? AND head_sha = ? AND released_at IS NULL`,
      now,
      now,
      repo,
      prNumber,
      headSha,
    );
  } catch (e) {
    log.warn('ci-gate: failed to mark parked PR released', { repo, pr: prNumber, err: String(e).slice(0, 200) });
  }
}

/** Remove a PR's row once the PR is merged or closed. Idempotent. */
export async function deleteParked(db: DbDriver, repo: string, prNumber: number): Promise<void> {
  try {
    await db.run('DELETE FROM pending_reviewable_prs WHERE repo = ? AND pr_number = ?', repo, prNumber);
  } catch {
    /* table missing pre-migration — nothing to delete */
  }
}
