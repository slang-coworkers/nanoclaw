/**
 * Fix on request — a2a.send refuses a fresh fixer session on a GitHub issue
 * thread until a maintainer asks for a fix (fix-request-gate.ts). Drives the
 * real router: the triager hands shader-slang/slang#13500 to the fixer.
 */
import Database from 'better-sqlite3';
import fs from 'fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import './guard.js';
import { routeAgentMessage } from './agent-route.js';
import { createDestination } from './db/agent-destinations.js';
import { setMessagePolicy } from './db/agent-message-policies.js';
import { findUnrequestedFix, fixGateCoversRepo } from './fix-request-gate.js';
import { closeDb, createAgentGroup, initTestDb, runMigrations } from '../../db/index.js';
import { getDb } from '../../db/connection.js';
import { recordFixRequest } from '../../db/fix-requests.js';
import { recordGhThreadOrigin } from '../../db/gh-thread-origin.js';
import { createSession } from '../../db/sessions.js';
import { inboundDbPath } from '../../mailbox/sqlite/paths.js';
import { initSessionFolder } from '../../session-manager.js';
import type { Session } from '../../types.js';
import { requestApproval } from '../approvals/index.js';

vi.mock('../../container-runner.js', () => ({
  wakeContainer: vi.fn().mockResolvedValue(undefined),
  isContainerRunning: vi.fn().mockReturnValue(false),
  getActiveContainerCount: vi.fn().mockReturnValue(0),
  killContainer: vi.fn(),
}));

vi.mock('../approvals/index.js', async (importActual) => {
  const actual = await importActual<typeof import('../approvals/index.js')>();
  return { ...actual, requestApproval: vi.fn().mockResolvedValue(undefined) };
});

vi.mock('../../config.js', async () => {
  const actual = await vi.importActual('../../config.js');
  return {
    ...actual,
    DATA_DIR: '/tmp/nanoclaw-test-a2a-fix-request',
    GITHUB_WEBHOOK_BOT_MENTION: '@nv-slang-bot',
    ISSUE_FIX_REQUEST_LABEL: 'bot-fix',
    ISSUE_FIX_REQUEST_REPOS: ['*'],
  };
});

const TEST_DIR = '/tmp/nanoclaw-test-a2a-fix-request';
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

describe('a2a.send — a fixer starts on an issue only when a maintainer asks', () => {
  let triager: Session;

  beforeEach(async () => {
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
    fs.mkdirSync(TEST_DIR, { recursive: true });
    await runMigrations(await initTestDb());
    vi.mocked(requestApproval).mockClear();

    await createAgentGroup({
      id: TRIAGER,
      name: 'slang-triager',
      folder: 'slang-triager',
      agent_provider: null,
      coworker_type: 'slang-triage',
      created_at: now(),
    });
    await createAgentGroup({
      id: FIXER,
      name: 'slang-fixer',
      folder: 'slang-fixer',
      agent_provider: null,
      coworker_type: 'slang-fixer',
      created_at: now(),
    });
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
  });

  afterEach(async () => {
    await closeDb();
    if (fs.existsSync(TEST_DIR)) fs.rmSync(TEST_DIR, { recursive: true });
  });

  it('refuses the triage handoff when no maintainer asked, and tells the triager how to ask', async () => {
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);

    expect(await fixerSessionsOn(ISSUE)).toHaveLength(0);
    expect(requestApproval).not.toHaveBeenCalled();
    expect(senderNotices(triager)).toEqual([
      'Your message to slang-fixer was not delivered: no maintainer asked for a fix of shader-slang/slang#13500. ' +
        'A fix starts only when a maintainer asks for one: the bot-fix label on the issue, ' +
        'or a comment "@nv-slang-bot fix". Post the triage on the issue, say how to ask for a fix, ' +
        'and stop; the request reaches the chain as a GitHub event.',
    ]);
  });

  it('delivers the same handoff once a maintainer has asked, whatever the repo name case', async () => {
    await recordFixRequest({
      repo: 'Shader-Slang/Slang',
      issueNumber: 13500,
      deliveryId: 'd-label',
      requestedBy: 'maintainer',
      source: 'label',
    });
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(1);
    expect(senderNotices(triager)).toEqual([]);
  });

  it('a request for another issue does not open this one', async () => {
    await recordFixRequest({
      repo: 'shader-slang/slang',
      issueNumber: 13499,
      deliveryId: 'd-other',
      requestedBy: 'maintainer',
      source: 'comment',
    });
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(0);
  });

  it('refuses even when a policy row would hold the edge for approval', async () => {
    await setMessagePolicy(TRIAGER, FIXER, 'telegram:sam', now());
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(requestApproval).not.toHaveBeenCalled();
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(0);
  });

  it('does not gate a PR thread, nor a fixer session that already exists on the issue', async () => {
    await routeAgentMessage(handoff(PR, FIXER), triager);
    expect(await fixerSessionsOn(PR)).toHaveLength(1);

    await addSession(session('sess-fixer', FIXER, ISSUE));
    await routeAgentMessage(handoff(ISSUE, FIXER), triager);
    expect(await fixerSessionsOn(ISSUE)).toHaveLength(1);
    expect(senderNotices(triager)).toEqual([]);
  });

  it('findUnrequestedFix covers fixer types on gated repos only', async () => {
    expect(await findUnrequestedFix(FIXER, ISSUE, ['*'])).toMatchObject({ key: 'shader-slang/slang#13500' });
    expect(await findUnrequestedFix(TRIAGER, ISSUE, ['*'])).toBeNull();
    expect(await findUnrequestedFix(FIXER, ISSUE, ['shader-slang/slangpy'])).toBeNull();
    expect(await findUnrequestedFix(FIXER, ISSUE, ['none'])).toBeNull();
    expect(await findUnrequestedFix(FIXER, 'system:tasks:x', ['*'])).toBeNull();
  });

  it('fixGateCoversRepo reads `*`, `none` and repo names without case', () => {
    expect(fixGateCoversRepo('shader-slang/slang', ['*'])).toBe(true);
    expect(fixGateCoversRepo('Shader-Slang/SlangPy', ['shader-slang/slangpy'])).toBe(true);
    expect(fixGateCoversRepo('shader-slang/slang', ['shader-slang/slangpy'])).toBe(false);
    expect(fixGateCoversRepo('shader-slang/slang', ['none', '*'])).toBe(false);
  });
});
