/**
 * scripts/decisions-report.ts — what the decision model said in shadow mode, per workflow.
 *
 * Usage: pnpm exec tsx scripts/decisions-report.ts [--since <ISO date>]
 *
 * Reads every session's .claude/decisions.jsonl (written by
 * container/hooks/lib/decide.sh) and prints, per workflow: calls, how many got
 * answers, refusals, errors, latency, and for each question the answer spread
 * next to the caller's current outcome. Read-only.
 */
import fs from 'fs';
import path from 'path';

import { DATA_DIR } from '../src/config.js';

interface Line {
  at: string;
  workflow: string;
  answered: boolean;
  answers: Record<string, { type: string; noul?: number; choice?: string; score?: number }>;
  refused: string[];
  error: string | null;
  latency_ms: number;
  current?: string;
}

/** Bucket one answer: a choice by its key, a noul as yes/no at 0.5, a score rounded. */
export function bucket(a: Line['answers'][string]): string {
  if (a.type === 'choice') return String(a.choice);
  if (a.type === 'noul') return (a.noul ?? 0) >= 0.5 ? 'yes' : 'no';
  if (a.type === 'score') return `score ${Math.round(a.score ?? 0)}`;
  return a.type;
}

export function formatDecisionsReport(lines: Line[]): string {
  const out: string[] = [];
  const pct = (n: number, d: number) => (d ? `${Math.round((100 * n) / d)}%` : '-');
  for (const wf of [...new Set(lines.map((l) => l.workflow))].sort()) {
    const ls = lines.filter((l) => l.workflow === wf);
    const ok = ls.filter((l) => l.answered);
    const lat = ok.map((l) => l.latency_ms).sort((a, b) => a - b);
    const q = (p: number) => (lat.length ? lat[Math.min(lat.length - 1, Math.floor(p * lat.length))] : 0);
    out.push(
      `${wf}: ${ls.length} calls, ${ok.length} answered (${pct(ok.length, ls.length)}), p50 ${q(0.5)} ms, p95 ${q(0.95)} ms`,
    );
    const errors = new Map<string, number>();
    for (const l of ls) if (l.error) errors.set(l.error, (errors.get(l.error) ?? 0) + 1);
    for (const [e, n] of errors) out.push(`  error x${n}: ${e.slice(0, 120)}`);
    const keys = [...new Set(ok.flatMap((l) => [...Object.keys(l.answers), ...l.refused]))].sort();
    for (const k of keys) {
      const pairs = new Map<string, number>();
      for (const l of ok) {
        const a = l.answers[k] ? bucket(l.answers[k]) : l.refused.includes(k) ? 'refused' : null;
        if (!a) continue;
        const key = l.current ? `${a} | now: ${l.current}` : a;
        pairs.set(key, (pairs.get(key) ?? 0) + 1);
      }
      out.push(
        `  ${k}: ${[...pairs]
          .sort((x, y) => y[1] - x[1])
          .map(([p, n]) => `${p} x${n}`)
          .join('; ')}`,
      );
    }
  }
  return out.length ? out.join('\n') : 'No decisions recorded.';
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const i = process.argv.indexOf('--since');
  const since = i >= 0 ? process.argv[i + 1] : '';
  const root = path.join(DATA_DIR, 'v2-sessions');
  const lines: Line[] = [];
  for (const g of fs.existsSync(root) ? fs.readdirSync(root) : []) {
    for (const s of fs.readdirSync(path.join(root, g), { withFileTypes: true })) {
      const f = path.join(root, g, s.name, '.claude', 'decisions.jsonl');
      if (!s.isDirectory() || !fs.existsSync(f)) continue;
      for (const raw of fs.readFileSync(f, 'utf-8').split('\n')) {
        try {
          const l = JSON.parse(raw) as Line;
          if (!since || l.at >= since) lines.push(l);
        } catch {
          /* a blank or torn line */
        }
      }
    }
  }
  console.log(formatDecisionsReport(lines));
}
