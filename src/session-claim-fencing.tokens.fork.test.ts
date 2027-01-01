/**
 * Fork-only: the MCP proxy token registry (mcp-auth-proxy.ts) survives a host
 * restart, and adoption prunes the tokens of containers that did not survive.
 * A survivor whose adoption is deferred (its claim still leased to the crashed
 * host) is adopted by a later sweep and keeps presenting the token it was
 * spawned with, so that token must not be pruned.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

import type { SupervisedHandle, SupervisedSnapshot } from './drivers/session-events.js';

const snapshots: SupervisedSnapshot[] = [];
vi.mock('./drivers/index.js', () => ({
  getSessionDriver: () => ({
    listSessions: async () => [...snapshots],
    capabilities: () => ({}),
  }),
  isSessionEventsDriver: () => false,
}));

import {
  _resetAdoptionRetryStateForTesting,
  _setFinishFenceScheduleForTesting,
  adoptRunningSessions,
  isContainerRunning,
  killContainer,
  retryPendingAdoptions,
} from './container-runner.js';
import { registerHostInstance, renewHostInstanceLease, tryClaimSession } from './db/coordination.js';
import { initTestDb, closeDb, runMigrations, createAgentGroup, createSession } from './db/index.js';
import { resetGatewayProvider } from './gateway-providers/index.js';
import { _resetContainerTokenRegistryForTests, hasContainerToken, registerContainerToken } from './mcp-auth-proxy.js';

const OLD_HOST = 'previous-run';
const now = () => new Date().toISOString();

function runningSnapshot(sessionId: string, name: string): SupervisedSnapshot {
  const terminalCallbacks: Array<(failure?: unknown) => void> = [];
  const handle = {
    key: { installSlug: 'test-install', agentGroupId: 'ag-1', sessionId },
    name,
    async start() {},
    async stop() {
      for (const callback of terminalCallbacks) callback(undefined);
    },
    async status() {
      return { phase: 'running' };
    },
    onTerminal(callback: (failure?: unknown) => void) {
      terminalCallbacks.push(callback);
    },
  } as unknown as SupervisedHandle;
  return { handle, phase: 'running' } as SupervisedSnapshot;
}

beforeEach(async () => {
  resetGatewayProvider({
    kind: 'fixture',
    agentSkills: [],
    sessions: {
      ensure: async () => ({ contribution: { networkAccess: { endpoint: 'localhost', target: { kind: 'host' } } } }),
    },
    approvals: { subscribe: async () => {} },
  });
  snapshots.length = 0;
  _resetAdoptionRetryStateForTesting();
  _setFinishFenceScheduleForTesting();
  _resetContainerTokenRegistryForTests();
  const db = await initTestDb();
  await runMigrations(db);
  await createAgentGroup({
    id: 'ag-1',
    name: 'Test Agent',
    folder: 'test-agent',
    agent_provider: null,
    created_at: now(),
  });
  await createSession({
    id: 'sess-1',
    agent_group_id: 'ag-1',
    messaging_group_id: null,
    thread_id: null,
    agent_provider: null,
    status: 'active',
    container_status: 'running',
    last_active: now(),
    created_at: now(),
  });
});

afterEach(async () => {
  if (isContainerRunning('sess-1')) {
    killContainer('sess-1', 'test-teardown');
    await vi.waitFor(() => expect(isContainerRunning('sess-1')).toBe(false));
  }
  _resetContainerTokenRegistryForTests();
  await closeDb();
});

describe('MCP proxy tokens across a restart inside the old lease', () => {
  it('keeps the token of a survivor whose adoption is deferred, and prunes a dead container', async () => {
    const survivorToken = registerContainerToken('test-agent', [], 'container-survivor');
    const deadToken = registerContainerToken('test-agent', [], 'container-dead');
    await registerHostInstance({
      instanceId: OLD_HOST,
      installId: 'test-install',
      hostname: 'here',
      pid: 1,
      now: now(),
      leaseExpiresAt: new Date(Date.now() + 60_000).toISOString(),
    });
    await tryClaimSession({ sessionId: 'sess-1', instanceId: OLD_HOST, expectedIncarnation: 0, now: now() });
    snapshots.push(runningSnapshot('sess-1', 'container-survivor'));

    expect(await adoptRunningSessions()).toEqual({ adopted: 0, stopped: 0 });
    expect(hasContainerToken(survivorToken)).toBe(true);
    expect(hasContainerToken(deadToken)).toBe(false);

    await renewHostInstanceLease(OLD_HOST, new Date(Date.now() - 1_000).toISOString());
    await retryPendingAdoptions();
    expect(isContainerRunning('sess-1')).toBe(true);
    expect(hasContainerToken(survivorToken)).toBe(true);
  });
});
