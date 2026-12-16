import { describe, expect, it } from 'vitest';

import { bucket, formatDecisionsReport } from './decisions-report.js';

const line = (over: object) => ({
  at: '2026-12-16T10:00:00Z',
  workflow: 'intake',
  answered: true,
  answers: {},
  refused: [],
  error: null,
  latency_ms: 300,
  ...over,
});

describe('decisions report', () => {
  it('buckets each answer type', () => {
    expect(bucket({ type: 'noul', noul: 0.96 })).toBe('yes');
    expect(bucket({ type: 'noul', noul: 0.2 })).toBe('no');
    expect(bucket({ type: 'choice', choice: 'none' })).toBe('none');
    expect(bucket({ type: 'score', score: 1.4 })).toBe('score 1');
  });

  it('prints per workflow the answered rate, errors, and answers next to the current outcome', () => {
    const text = formatDecisionsReport([
      line({ answers: { stand_down: { type: 'noul', noul: 0.9 } }, current: 'dispatched' }),
      line({ answers: { stand_down: { type: 'noul', noul: 0.9 } }, current: 'dispatched', latency_ms: 500 }),
      line({ answered: false, error: 'Model blocked by guardrail', latency_ms: 80 }),
    ]);
    expect(text).toContain('intake: 3 calls, 2 answered (67%)');
    expect(text).toContain('error x1: Model blocked by guardrail');
    expect(text).toContain('stand_down: yes | now: dispatched x2');
  });

  it('says so when nothing was recorded', () => {
    expect(formatDecisionsReport([])).toBe('No decisions recorded.');
  });
});
