/**
 * decideStuckAction recycles a container that has outlived CONTAINER_MAX_AGE_MS,
 * but only between turns: no claim in flight, no tool running, and no SDK event
 * for RECYCLE_QUIET_MS.
 */
import { describe, expect, it } from 'vitest';

import { parseIsoTimestamp } from './mailbox/model.js';
import { CONTAINER_MAX_AGE_MS, RECYCLE_QUIET_MS, decideStuckAction } from './reconcile-session.js';

const NOW = Date.parse('2026-12-14T12:00:00.000Z');
const OLD = NOW - CONTAINER_MAX_AGE_MS;
const QUIET = NOW - RECYCLE_QUIET_MS;

const idle = { now: NOW, heartbeatMtimeMs: QUIET, containerStartedAtMs: OLD, containerState: null, claims: [] };

describe('decideStuckAction: aged containers', () => {
  it('recycles an old container that is quiet between turns', () => {
    expect(decideStuckAction(idle)).toEqual({
      action: 'recycle-aged',
      containerAgeMs: CONTAINER_MAX_AGE_MS,
      quietMs: RECYCLE_QUIET_MS,
    });
  });

  it('keeps a container younger than the max age', () => {
    expect(decideStuckAction({ ...idle, containerStartedAtMs: OLD + 1 })).toEqual({ action: 'ok' });
  });

  it('keeps an old container that had an SDK event in the quiet window', () => {
    expect(decideStuckAction({ ...idle, heartbeatMtimeMs: QUIET + 1 })).toEqual({ action: 'ok' });
  });

  it('keeps an old container with a claim in flight', () => {
    const claims = [{ messageId: 'm1', statusChanged: new Date(NOW - 1000).toISOString() }];
    expect(decideStuckAction({ ...idle, claims })).toEqual({ action: 'ok' });
  });

  it('keeps an old container while a tool is running', () => {
    const containerState = {
      currentTool: 'Bash',
      toolDeclaredTimeoutMs: 2 * 60 * 60 * 1000,
      toolStartedAt: parseIsoTimestamp(new Date(QUIET).toISOString()),
      updatedAt: parseIsoTimestamp(new Date(QUIET).toISOString()),
    };
    expect(decideStuckAction({ ...idle, containerState })).toEqual({ action: 'ok' });
  });

  it('keeps an old container whose start time is unknown', () => {
    expect(decideStuckAction({ ...idle, containerStartedAtMs: undefined })).toEqual({ action: 'ok' });
  });
});
