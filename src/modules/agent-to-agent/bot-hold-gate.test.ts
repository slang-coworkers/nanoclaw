/**
 * Bot hold — a2a.send refuses a fresh coworker session on a GitHub issue or pull
 * request that carries the no-bot label (bot-hold-gate.ts). Drives the real
 * router: the triager hands shader-slang/slang#13500 to the fixer.
 */
import Database from 'better-sqlite3';
import fs from 'fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import './guard.js';
import { routeAgentMessage } from './agent-route.js';
import { createDestination } from './db/agent-destinations.js';
import { closeDb, createAgentGroup, initTestDb, runMigrations } from '../../db/index.js';
import { getDb } from '../../db/connection.js';
import { setBotHold } from '../../db/bot-holds.js';
import { recordFixRequest } from '../../db/fix-requests.js';
import { recordGhThreadOrigin } from '../../db/gh-thread-origin.js';
import { createSession } from '../../db/sessions.js';
import { inboundDbPath } from '../../mailbox/sqlite/paths.js';
import { initSessionFolder } from '../../session-manager.js';
import type { Session } from '../../types.js';

vi.mock('../../container-runner.js', () => ({
  wakeContainer: vi.fn().mockResolvedValue(undefined),
  isContainerRunning: vi.fn().mockReturnValue(false),
  getActiveContainerCount: vi.fn().mockReturnValue(0),
  killContainer: vi.fn(),
}));

vi.mock('../../config.js', async () => {
  const actual = await vi.importActual('../../config.js');
  return {
    ...actual,
    DATA_DIR: '/tmp/nanoclaw-test-a2a-bot-hold',
    GITHUB_WEBHOOK_BOT_MENTION: '@nv-slang-bot',
    ISSUE_FIX_REQUEST_LABEL: 'bot-fix',
    ISSUE_FIX_REQUEST_REPOS: ['*'],
    BOT_HOLD_LABEL: 'no-bot',
  };
});

const TEST_DIR = '/tmp/nanoclaw-test-a2a-bot-hold';
const TRIAGER = 'ag-triager';
const FIXER = 'ag-fixer';
const ISSUE = 'gh-issue-shader-slang/slang-13500';
const PR = 'gh-pr-shader-slang/slang-13501';

const now = () => new Date().toISOString();

function session(id: string, agentGroupId: string, threadId: string): Session {
  return {
    id,
    agent_group_id: agentGroupId,
    messaging_group_id: null,
    thread_id: threadId,
    agent_provider: null,
    status: 'active',
    container_status: 'stopped',
    last_active: null,
    created_at: now(),
  };
}

async function addSession(s: Session): Promise<Session> {
  await createSession(s);
  initSessionFolder(s.agent_group_id, s.id);
  return s;
}

function senderNotices(s: Session): string[] {
  const db = new Database(inboundDbPath(s.agent_group_id, s.id), { readonly: true });
  const rows = db.prepare("SELECT content FROM messages_in WHERE channel_type = 'system' ORDER BY seq").all() as Array<{
    content: string;
  }>;
  db.close();
  return rows.map((r) => JSON.parse(r.content).text as string);
}

async function fixerSessionsOn(threadId: string): Promise<Session[]> {
  return getDb().all<Session>('SELECT * FROM sessions WHERE agent_group_id = ? AND thread_id = ?', FIXER, threadId);
}

const handoff = (threadId: string, from = FIXER) => ({
  id: `out-${Math.random().toString(36).slice(2, 8)}`,
  platform_id: from,
  thread_id: threadId,
  content: JSON.stringify({ text: '[Triage handoff] shader-slang/slang#13500: Crash in specialization' }),
});

const hold = (held: boolean, changedAt: string, repo = 'shader-slang/slang', number = 13500) =>
  setBotHold({ repo, number, held, changedBy: 'maintainer', changedAt, deliveryId: `d-${changedAt}` });

describe('a2a.send — the no-bot label holds the bot back from an item', () => {
  let triager: Session;

  beforeEach(async () => {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });
    await runMigrations(await initTestDb());
    for (const [id, name, type] of [
      [TRIAGER, 'slang-triager', 'slang-triage'],
      [FIXER, 'slang-fixer', 'slang-fixer'],
    ]) {
      await createAgentGroup({ id, name, folder: name, agent_provider: null, coworker_type: type, created_at: now() });
    }
    await createDestination({
      agent_group_id: TRIAGER,
      local_name: 'slang-fixer',
      target_type: 'agent',
      target_id: FIXER,
      created_at: now(),
    });
    triager = await addSession(session('sess-triager', TRIAGER, ISSUE));
    for (const [threadId, kind, number] of [
      [ISSUE, 'issue', 13500],
      [PR, 'pr', 13501],
    ] as const) {
      await recordGhThreadOrigin({ threadId, repo: 'shader-slang/slang', number, kind, author: 'reporter' });
    }
    // A maintainer asked for a fix, so only the hold can refuse the handoff.
    await recordFixRequest({
      repo: 'shader-slang/slang',
      issueNumber: 13500,
      deliveryId: 'd-fix',
      requestedBy: 'maintainer',
      source: 'label',
    });
  });

  afterEach(async () => {
    await closeDb();
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
  });

  it('refuses a new session on a held issue and tells the sender to stop', async () => {
    await hold(true, '2026-12-22T10:00:00Z', 'Shader-Slang/Slang');
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);

    expect(await fixerSessionsOn(ISSUE)).toHaveLength(0);
    expect(senderNotices(triager)).toEqual([
      'Your message to slang-fixer was not delivered: shader-slang/slang#13500 has the no-bot label (maintainer). ' +
        'A person asked the bot to stay off this item: do no more work on it, post nothing on it, and stop.',
    ]);
  });

  it('holds a pull request thread the same way', async () => {
    await hold(true, '2026-12-22T10:00:00Z', 'shader-slang/slang', 13501);
    await routeAgentMessage(handoff(PR, FIXER), triager);
    expect(await fixerSessionsOn(PR)).toHaveLength(0);
  });

  it('delivers again once the label is removed', async () => {
    await hold(true, '2026-12-22T10:00:00Z');
    await hold(false, '2026-12-22T10:05:00Z');
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(1);
    expect(senderNotices(triager)).toEqual([]);
  });

  it('keeps delivering into a session that already exists, so the chain can be told to stop', async () => {
    await addSession(session('sess-fixer', FIXER, ISSUE));
    await hold(true, '2026-12-22T10:00:00Z');
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(1);
    expect(senderNotices(triager)).toEqual([]);
  });
});
