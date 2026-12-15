import { describe, expect, it } from 'vitest';

import { trialRepositoryOf } from './eval-trial.js';

describe('trialRepositoryOf', () => {
  it('takes the repository from the oldest message that names one', () => {
    const task = JSON.stringify({
      text: 'Fix it.\n---\nEvaluation trial id: t#r1.\nTrial repository: o/slang-trial-ab12\n',
    });
    const later = JSON.stringify({ text: 'Trial repository: o/slang-trial-cd34' });
    expect(trialRepositoryOf([later, '{"text":"nudge"}', task])).toBe('o/slang-trial-ab12');
  });

  it('is empty when no message names a repository', () => {
    expect(trialRepositoryOf(['{"text":"hello"}'])).toBe('');
    expect(trialRepositoryOf([])).toBe('');
  });
});
