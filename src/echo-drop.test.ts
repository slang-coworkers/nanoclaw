import { afterEach, describe, expect, it } from 'vitest';

import { _resetEchoDropState, evaluateEchoDrop, extractText } from './modules/runaway/echo-drop.js';

afterEach(() => _resetEchoDropState());

describe('extractText', () => {
  it('pulls the text field from a JSON content blob', () => {
    expect(extractText(JSON.stringify({ text: 'hello', sender: 'a' }))).toBe('hello');
  });
  it('falls back to the raw string when not JSON', () => {
    expect(extractText('plain string')).toBe('plain string');
  });
  it('returns empty string when there is no text field', () => {
    expect(extractText(JSON.stringify({ sender: 'a' }))).toBe('');
  });
});

describe('evaluateEchoDrop — no-op patterns', () => {
  it('drops a bare "No response."', () => {
    const d = evaluateEchoDrop('sess-1', 'src', 'No response.');
    expect(d.drop).toBe(true);
    expect(d.reason).toBe('noop_pattern');
  });
  it('drops "No response requested" and acks and bare dots', () => {
    expect(evaluateEchoDrop('s', 'src', 'No response requested').drop).toBe(true);
    expect(evaluateEchoDrop('s', 'src', 'ack').drop).toBe(true);
    expect(evaluateEchoDrop('s', 'src', '...').drop).toBe(true);
    expect(evaluateEchoDrop('s', 'src', '   ').drop).toBe(true);
  });
  it('is case/space insensitive', () => {
    expect(evaluateEchoDrop('s', 'src', '  NO RESPONSE.  ').drop).toBe(true);
  });
});

describe('evaluateEchoDrop — loop detection', () => {
  it('does NOT drop a normal task message the first times, but drops on the Nth repeat', () => {
    const text = 'Please review PR #123 for the buffer-load fix.';
    const t0 = 1_000_000;
    // Same source spamming the same target: 1st and 2nd pass (N defaults to 3)
    expect(evaluateEchoDrop('sess-loop', 'src-a', text, t0).drop).toBe(false);
    expect(evaluateEchoDrop('sess-loop', 'src-a', text, t0 + 1000).drop).toBe(false);
    // 3rd identical occurrence within the window → loop drop
    const third = evaluateEchoDrop('sess-loop', 'src-a', text, t0 + 2000);
    expect(third.drop).toBe(true);
    expect(third.reason).toBe('loop_repeat');
  });

  it('does NOT count repeats outside the time window', () => {
    const text = 'distinct repeating note';
    const t0 = 2_000_000;
    expect(evaluateEchoDrop('sess-win', 'src-a', text, t0).drop).toBe(false);
    expect(evaluateEchoDrop('sess-win', 'src-a', text, t0 + 1000).drop).toBe(false);
    // 3rd occurrence but >120s later → window expired, prior two evicted
    expect(evaluateEchoDrop('sess-win', 'src-a', text, t0 + 200_000).drop).toBe(false);
  });

  it('isolates loop state per target session', () => {
    const text = 'same text different sessions';
    expect(evaluateEchoDrop('A', 'src-a', text).drop).toBe(false);
    expect(evaluateEchoDrop('A', 'src-a', text).drop).toBe(false);
    // Session B has only seen it once → not dropped
    expect(evaluateEchoDrop('B', 'src-a', text).drop).toBe(false);
  });

  it('does NOT trip on fan-in: N distinct sources sending identical text to one target', () => {
    // Regression: the loop key must include the source. Three coworkers each
    // reporting the same short status ("done") to one orchestrator within the
    // window must NOT drop the 3rd — that legitimate report has to wake it.
    const text = 'done';
    const t0 = 3_000_000;
    expect(evaluateEchoDrop('orchestrator', 'worker-1', text, t0).drop).toBe(false);
    expect(evaluateEchoDrop('orchestrator', 'worker-2', text, t0 + 100).drop).toBe(false);
    expect(evaluateEchoDrop('orchestrator', 'worker-3', text, t0 + 200).drop).toBe(false);
  });

  it('distinct task messages never trip the loop', () => {
    for (let i = 0; i < 10; i++) {
      expect(evaluateEchoDrop('sess-distinct', 'src-a', `unique task ${i}`).drop).toBe(false);
    }
  });
});

describe('evaluateEchoDrop — ancestor scope', () => {
  it('does not drop a bare acknowledgement: on the ancestor walk "ok" can be a real result', () => {
    for (const text of ['ok', 'OK.', 'okay', 'ack', 'Acknowledged.', 'noted']) {
      expect(evaluateEchoDrop('root', `child-${text}`, text, Date.now(), 'ancestor').drop).toBe(false);
    }
  });
  it('still drops explicit no-response notes, dots and empty text', () => {
    for (const text of ['No response.', 'no response needed', '(no response)', '...', '   ']) {
      const d = evaluateEchoDrop('root', 'child', text, Date.now(), 'ancestor');
      expect(d).toEqual({ drop: true, reason: 'noop_pattern' });
    }
  });
  it('still drops the Nth repeat, including a repeating "ok"', () => {
    const t0 = 2_000_000;
    expect(evaluateEchoDrop('root', 'child', 'ok', t0, 'ancestor').drop).toBe(false);
    expect(evaluateEchoDrop('root', 'child', 'ok', t0 + 1000, 'ancestor').drop).toBe(false);
    expect(evaluateEchoDrop('root', 'child', 'ok', t0 + 2000, 'ancestor')).toEqual({
      drop: true,
      reason: 'loop_repeat',
    });
  });
  it('keeps its loop history apart from the peer path for the same pair', () => {
    const t0 = 3_000_000;
    // One skip-level "done" via the ancestor walk, then two peer "done" replies:
    // the second peer reply is only the peer path's 2nd occurrence and must wake.
    expect(evaluateEchoDrop('A', 'C', 'done', t0, 'ancestor').drop).toBe(false);
    expect(evaluateEchoDrop('A', 'C', 'done', t0 + 1000, 'peer').drop).toBe(false);
    expect(evaluateEchoDrop('A', 'C', 'done', t0 + 2000, 'peer').drop).toBe(false);
    // And the reverse: peer history does not count toward the ancestor scope.
    expect(evaluateEchoDrop('A', 'C', 'done', t0 + 3000, 'ancestor').drop).toBe(false);
  });
  it('defaults to the peer scope, so existing callers keep their behaviour', () => {
    expect(evaluateEchoDrop('root', 'child', 'ok').drop).toBe(true);
  });
});
