import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { getActiveBotHold, setBotHold } from './bot-holds.js';
import { closeDb, initTestDb, runMigrations } from './index.js';

const change = (held: boolean, changedAt: string, repo = 'shader-slang/slang') => ({
  repo,
  number: 13500,
  held,
  changedBy: 'maintainer',
  changedAt,
  deliveryId: `d-${changedAt}`,
});

describe('bot_holds', () => {
  beforeEach(async () => {
    await runMigrations(await initTestDb());
  });

  afterEach(async () => {
    await closeDb();
  });

  it('reports a hold while the label is on, whatever the repo name case', async () => {
    await setBotHold(change(true, '2026-12-22T10:00:00Z', 'Shader-Slang/Slang'));
    expect(await getActiveBotHold('shader-slang/SLANG', 13500)).toEqual({
      changed_by: 'maintainer',
      changed_at: '2026-12-22T10:00:00Z',
    });
    await setBotHold(change(false, '2026-12-22T10:05:00Z'));
    expect(await getActiveBotHold('shader-slang/slang', 13500)).toBeNull();
  });

  it('ignores a replayed older change, so it cannot undo a newer one', async () => {
    await setBotHold(change(true, '2026-12-22T10:05:00Z'));
    await setBotHold(change(false, '2026-12-22T10:00:00Z'));
    expect(await getActiveBotHold('shader-slang/slang', 13500)).toMatchObject({ changed_at: '2026-12-22T10:05:00Z' });
  });
});
