/**
 * handleAppendLearning sends the agent nothing when a learning is saved.
 *
 * The append_learning tool already tells the agent the learning was submitted.
 * A host "Learning saved" notice woke the agent, often after its final reply,
 * and agents answered it with a second reply outside their thread. A refused
 * learning still notifies.
 */
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { Session } from '../../types.js';

const { mockWrite, mockWake } = vi.hoisted(() => ({
  mockWrite: vi.fn(),
  mockWake: vi.fn().mockResolvedValue(undefined),
}));

let _tmp = '';
vi.mock('../../config.js', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../config.js')>()),
  get SHARED_DIR() {
    return _tmp;
  },
}));
vi.mock('../../session-manager.js', () => ({
  writeSessionMessage: (...a: unknown[]) => mockWrite(...a),
}));
vi.mock('../../container-runner.js', () => ({ wakeContainer: mockWake }));
vi.mock('../../db/sessions.js', () => ({
  getSession: async (id: string) => ({ id }),
}));

import { handleAppendLearning } from './append-learning.js';

const session = { id: 'sess-1', agent_group_id: 'ag-1', thread_id: 'thread-1' } as unknown as Session;

beforeEach(() => {
  _tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'learn-notice-'));
  mockWrite.mockReset();
  mockWake.mockClear();
});
afterEach(() => {
  fs.rmSync(_tmp, { recursive: true, force: true });
});

describe('append_learning notices', () => {
  it('saves the learning and neither writes to the session nor wakes it', async () => {
    await handleAppendLearning({ title: 'A title', content: 'Body.' }, session);
    expect(fs.readFileSync(path.join(_tmp, 'learnings', 'INDEX.md'), 'utf8')).toContain('[a title](');
    expect(mockWrite).not.toHaveBeenCalled();
    expect(mockWake).not.toHaveBeenCalled();
  });

  it('still tells the agent, and wakes it, when the learning is refused', async () => {
    await handleAppendLearning({ title: '', content: '' }, session);
    expect(mockWrite).toHaveBeenCalledTimes(1);
    expect(JSON.parse(mockWrite.mock.calls[0][2].content).text).toMatch(/^append_learning failed/);
    expect(mockWake).toHaveBeenCalledTimes(1);
  });
});
