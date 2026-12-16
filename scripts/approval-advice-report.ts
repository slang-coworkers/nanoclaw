/**
 * scripts/approval-advice-report.ts — print the approval-advice agreement report.
 *
 * Usage:
 *   pnpm exec tsx scripts/approval-advice-report.ts [--since <ISO date>]
 *
 * Reads the central DB's approval_recommendations table (written only while
 * NANOCLAW_APPROVAL_ADVICE=shadow) and prints, per class and per action, how
 * often the advice agreed with the person who decided, plus every case where
 * it leaned approve and the person rejected. Read-only.
 */
import { CENTRAL_DB_PATH } from '../src/config.js';
import { closeDb, initDb } from '../src/db/connection.js';
import { formatAdviceReport } from '../src/modules/approval-advice/report.js';
import { listRecommendations } from '../src/modules/approval-advice/store.js';

const args = process.argv.slice(2);
const sinceIndex = args.indexOf('--since');
const since = sinceIndex >= 0 ? args[sinceIndex + 1] : undefined;
if (sinceIndex >= 0 && (!since || Number.isNaN(Date.parse(since)))) {
  console.error('Usage: pnpm exec tsx scripts/approval-advice-report.ts [--since <ISO date>]');
  process.exit(2);
}

const db = await initDb(CENTRAL_DB_PATH, { role: 'tool' });
try {
  if (!(await db.hasTable('approval_recommendations'))) {
    console.log('No approval_recommendations table yet: the host has not run migration 956.');
  } else {
    const sinceIso = since ? new Date(since).toISOString() : undefined;
    console.log(formatAdviceReport(await listRecommendations(db, sinceIso)));
  }
} finally {
  await closeDb();
}
