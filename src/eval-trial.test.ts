import { describe, expect, it } from 'vitest';

import { trialIdOf, trialRepositoryOf } from './eval-trial.js';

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

describe('trialIdOf', () => {
  it('takes the trial id from the oldest message that names one', () => {
    const task = JSON.stringify({ text: 'Review it.\n---\nEvaluation trial id: slang-rev-0eb3530c1c#r2.\nYou are...' });
    const later = JSON.stringify({ text: 'Evaluation trial id: other#r1.' });
    expect(trialIdOf([later, '{"text":"nudge"}', task])).toBe('slang-rev-0eb3530c1c#r2');
  });

  it('is empty when no message names a trial', () => {
    expect(trialIdOf(['{"text":"Evaluation trial id: no-repeat."}'])).toBe('');
    expect(trialIdOf([])).toBe('');
  });
});
