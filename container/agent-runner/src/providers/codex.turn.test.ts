import { afterAll, beforeAll, describe, expect, it } from 'bun:test';
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

import { CodexProvider, codexTurnTimeoutMs, DEFAULT_TURN_TIMEOUT_MS } from './codex.js';
import type { ProviderEvent } from './types.js';

// The Codex provider's turn loop, run against the fake `codex app-server`
// (test-fixtures/fake-codex-app-server.ts), which sends the notification shapes
// codex 0.160 sends. Each prompt marker picks one way a turn ends.

const HERE = path.dirname(new URL(import.meta.url).pathname);
const FAKE = path.join(HERE, '..', 'test-fixtures', 'fake-codex-app-server.ts');

let home: string;
const saved = { PATH: process.env.PATH, HOME: process.env.HOME };

beforeAll(() => {
  home = mkdtempSync(path.join(tmpdir(), 'codex-provider-turn-'));
  const shim = path.join(home, 'codex');
  writeFileSync(shim, `#!/bin/sh\nexec bun run ${FAKE} "$@"\n`);
  chmodSync(shim, 0o755);
  process.env.PATH = `${home}:${saved.PATH ?? ''}`;
  process.env.HOME = home;
});

afterAll(() => {
  process.env.PATH = saved.PATH;
  process.env.HOME = saved.HOME;
  rmSync(home, { recursive: true, force: true });
});

/** Run one prompt through the provider and return the turn's `result` event. */
async function resultOf(
  prompt: string,
  env: Record<string, string> = {},
): Promise<Extract<ProviderEvent, { type: 'result' }>> {
  const q = new CodexProvider({ env: { CODEX_MODEL: 'fake-model', ...env } }).query({ prompt, cwd: home });
  try {
    for await (const ev of q.events) {
      if (ev.type === 'result') return ev;
    }
    throw new Error('the provider ended without a result');
  } finally {
    q.end();
  }
}

describe('CodexProvider turn end', () => {
  it('reports a failed turn (turn/completed, status "failed") as an error result with codex error', async () => {
    const r = await resultOf('TURN_FAILS');
    expect(r.isError).toBe(true);
    expect(r.error).toContain('fake model rejected the request');
  });

  it('reports an interrupted turn as an error result', async () => {
    const r = await resultOf('TURN_INTERRUPTED');
    expect(r.isError).toBe(true);
    expect(r.error).toContain('interrupted');
  });

  it('still reports a turn/failed from codex before 0.160 as an error result', async () => {
    const r = await resultOf('LEGACY_TURN_FAILED');
    expect(r.isError).toBe(true);
    expect(r.error).toContain('fake model rejected the request');
  });

  it("returns the turn's own answer when the turn spawns a sub-agent", async () => {
    const r = await resultOf('SPAWN_SUBAGENT');
    expect(r.isError).toBeFalsy();
    expect(r.text).toBe('VERDICT: approve');
  });
});

describe('CodexProvider turn ceiling', () => {
  // SLOW_TURN streams for about 1 s before it answers.
  it('ends a turn at CODEX_TURN_TIMEOUT_MS with a timeout error result', async () => {
    const r = await resultOf('SLOW_TURN', { CODEX_TURN_TIMEOUT_MS: '300' });
    expect(r.isError).toBe(true);
    expect(r.error).toContain('Turn timed out after 300ms');
  });

  it('lets a turn finish within a raised CODEX_TURN_TIMEOUT_MS', async () => {
    const r = await resultOf('SLOW_TURN', { CODEX_TURN_TIMEOUT_MS: '10000' });
    expect(r.isError).toBeFalsy();
    expect(r.text).toBe('VERDICT: approve');
  });
});

describe('codexTurnTimeoutMs', () => {
  it('reads a positive integer and falls back to the 5-minute default otherwise', () => {
    expect(DEFAULT_TURN_TIMEOUT_MS).toBe(5 * 60 * 1000);
    expect(codexTurnTimeoutMs({ CODEX_TURN_TIMEOUT_MS: '7200000' })).toBe(7_200_000);
    expect(codexTurnTimeoutMs({ CODEX_TURN_TIMEOUT_MS: ' 600000 ' })).toBe(600_000);
    expect(codexTurnTimeoutMs({ CODEX_TURN_TIMEOUT_MS: '2147483647' })).toBe(2_147_483_647);
    const tooLong = ['2147483648', String(Number.MAX_SAFE_INTEGER), '99999999999999999999'];
    for (const bad of [undefined, '', '0', '-5', '1.5', '2h', 'abc', ...tooLong]) {
      expect(codexTurnTimeoutMs({ CODEX_TURN_TIMEOUT_MS: bad })).toBe(DEFAULT_TURN_TIMEOUT_MS);
    }
    expect(codexTurnTimeoutMs(undefined)).toBe(DEFAULT_TURN_TIMEOUT_MS);
  });
});
