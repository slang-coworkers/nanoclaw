import { describe, expect, it } from 'vitest';

import { CROSS_SESSION_CONTEXT_SCOPES, parseCrossSessionContextScope } from './scope.js';

describe('parseCrossSessionContextScope', () => {
  it('accepts each scope and maps "" to NULL (the default)', () => {
    for (const scope of CROSS_SESSION_CONTEXT_SCOPES) expect(parseCrossSessionContextScope(scope)).toBe(scope);
    expect(parseCrossSessionContextScope('')).toBeNull();
  });

  it('refuses anything else, naming the valid values', () => {
    for (const bad of ['off', 'Thread', 'none', ' thread']) {
      expect(() => parseCrossSessionContextScope(bad)).toThrow(/conversation, thread/);
    }
  });
});
