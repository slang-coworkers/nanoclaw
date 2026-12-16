/**
 * The agreement report: how often the advice matched the person who decided.
 *
 * Agreement counts only decided approvals whose advice leaned approve or
 * reject; "none" is neither right nor wrong and is counted apart. It is shown
 * twice — for the lean a card would show, and for the recommender's raw lean
 * before the host's limits — plus every case where the advice leaned approve
 * and the person rejected, with their reason.
 */
import { REASON_SENTENCES, type ReasonCode } from './codes.js';
import type { RecommendationRow } from './store.js';

interface Tally {
  total: number;
  decided: number;
  agree: number;
  disagree: number;
  noLean: number;
}

function tally(rows: RecommendationRow[], leanOf: (row: RecommendationRow) => string | null): Tally {
  const t: Tally = { total: rows.length, decided: 0, agree: 0, disagree: 0, noLean: 0 };
  for (const row of rows) {
    if (!row.outcome) continue;
    t.decided++;
    const lean = leanOf(row);
    if (lean !== 'approve' && lean !== 'reject') t.noLean++;
    else if (lean === row.outcome) t.agree++;
    else t.disagree++;
  }
  return t;
}

function pct(part: number, whole: number): string {
  return whole === 0 ? '-' : `${Math.round((100 * part) / whole)}%`;
}

function line(label: string, t: Tally): string {
  const judged = t.agree + t.disagree;
  return (
    `${label}: ${t.total} cards, ${t.decided} decided, agreement ${pct(t.agree, judged)} ` +
    `(${t.agree}/${judged}), no lean ${t.noLean}`
  );
}

function groupBy(rows: RecommendationRow[], key: (row: RecommendationRow) => string): Map<string, RecommendationRow[]> {
  const groups = new Map<string, RecommendationRow[]>();
  for (const row of rows) {
    const k = key(row);
    groups.set(k, [...(groups.get(k) ?? []), row]);
  }
  return new Map([...groups.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)));
}

function percentile(values: number[], p: number): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))];
}

function reasons(row: RecommendationRow): string {
  try {
    const codes = JSON.parse(row.reason_codes ?? '[]') as ReasonCode[];
    return codes.map((code) => REASON_SENTENCES[code] ?? code).join(' ');
  } catch (err) {
    if (!(err instanceof SyntaxError)) throw err;
    return '(unreadable reason codes)';
  }
}

export function formatAdviceReport(rows: RecommendationRow[]): string {
  const out: string[] = [];
  out.push(`Approval advice report — ${rows.length} cards`);
  if (rows.length === 0) return out.join('\n');

  out.push(
    '',
    line(
      'All (shown lean)',
      tally(rows, (r) => r.lean),
    ),
  );
  out.push(
    line(
      'All (raw lean)',
      tally(rows, (r) => r.raw_lean),
    ),
  );

  out.push('', 'By class (shown lean):');
  for (const [cls, group] of groupBy(rows, (r) => r.policy_class))
    out.push(
      `  ${line(
        cls,
        tally(group, (r) => r.lean),
      )}`,
    );

  out.push('', 'By action (raw lean):');
  for (const [action, group] of groupBy(rows, (r) => r.action)) {
    out.push(
      `  ${line(
        action,
        tally(group, (r) => r.raw_lean),
      )}`,
    );
  }

  const holdout = rows.filter((r) => r.holdout === 1);
  out.push(
    '',
    line(
      'Holdout cards (raw lean)',
      tally(holdout, (r) => r.raw_lean),
    ),
  );

  out.push('', 'Status:');
  for (const [status, group] of groupBy(rows, (r) => r.status)) out.push(`  ${status}: ${group.length}`);
  const capped = rows.filter((r) => r.capped_by);
  if (capped.length > 0) {
    out.push('', 'Approve lean held back from the card:');
    for (const [by, group] of groupBy(capped, (r) => r.capped_by ?? '')) out.push(`  by ${by}: ${group.length}`);
  }
  const injection = rows.filter((r) => r.injection_suspected === 1).length;
  if (injection > 0) out.push('', `Injection wording suspected: ${injection}`);

  const latencies = rows.map((r) => r.latency_ms).filter((v): v is number => typeof v === 'number');
  out.push('', `Time taken: p50 ${percentile(latencies, 50) ?? '-'} ms, p95 ${percentile(latencies, 95) ?? '-'} ms`);

  const misses = rows.filter((r) => r.raw_lean === 'approve' && r.outcome === 'reject');
  out.push('', `Leaned approve, you rejected: ${misses.length}`);
  for (const r of misses) {
    out.push(`  ${r.created_at} ${r.action} (${r.policy_class}) — ${reasons(r)}`);
    out.push(`    your reason: ${r.reject_reason ?? '(none given)'}`);
  }
  return out.join('\n');
}
