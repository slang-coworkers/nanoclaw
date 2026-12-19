/**
 * An evaluation group's gates as managed settings. The group's settings.json is a
 * user-level file, which a nested `claude --setting-sources project` (the review
 * runner) does not read; Claude Code always reads /etc/claude-code/managed-settings.json.
 * These cases drive the real `buildMounts` and check that an eval-sandbox group gets
 * that file, read-only, with the same hook commands as its settings.json, and that
 * any other group gets neither the file nor the mount.
 */
import fs from 'fs';
import path from 'path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('./claude-composer.js', () => ({ composeCoworkerSpine: vi.fn(() => ({ text: '', hash: '' })) }));
vi.mock('./log.js', () => ({
  log: { debug: vi.fn(), info: vi.fn(), warn: vi.fn(), error: vi.fn(), fatal: vi.fn() },
}));

import { DATA_DIR, GROUPS_DIR } from './config.js';
import type { ContainerConfig } from './container-config.js';
import {
  EVAL_SANDBOX_GATE_CMD,
  EVAL_SANDBOX_GATE_MATCHER,
  MANAGED_SETTINGS_CONTAINER_PATH,
  REVIEW_LENGTH_GATE_CMD,
  REVIEW_LENGTH_POST_GATE_CMD,
  buildMounts,
  evalManagedSettings,
  nestedRunGateEnv,
} from './container-runner.js';
import type { AgentGroup, Session } from './types.js';

const GROUP_ID = 'ag-eval-managed-settings';
const FOLDER = 'eval-managed-settings';
const SESSION_ID = 'sess-eval-managed-settings';

const containerConfig = {
  mcpServers: {},
  packages: { apt: [], npm: [] },
  additionalMounts: [],
  skills: [],
} as unknown as ContainerConfig;

const groupDir = path.resolve(GROUPS_DIR, FOLDER);
const claudeShared = path.join(DATA_DIR, 'v2-sessions', GROUP_ID, '.claude-shared');
const settingsFile = path.join(claudeShared, 'settings.json');
const managedFile = path.join(DATA_DIR, 'v2-sessions', GROUP_ID, 'managed-settings.json');

type HookEntry = { matcher?: string; hooks?: Array<{ command?: string }> };

beforeEach(() => {
  fs.mkdirSync(path.join(DATA_DIR, 'v2-sessions', GROUP_ID, SESSION_ID), { recursive: true });
  fs.mkdirSync(claudeShared, { recursive: true });
  fs.writeFileSync(settingsFile, '{}');
  fs.mkdirSync(groupDir, { recursive: true });
  fs.writeFileSync(path.join(groupDir, 'container.json'), '{}');
  fs.writeFileSync(path.join(groupDir, 'CLAUDE.md'), '# composed\n');
});

afterEach(() => {
  fs.rmSync(groupDir, { recursive: true, force: true });
  fs.rmSync(path.join(DATA_DIR, 'v2-sessions', GROUP_ID), { recursive: true, force: true });
});

async function spawnMounts() {
  const agentGroup = { id: GROUP_ID, name: 'Eval Managed Settings', folder: FOLDER } as AgentGroup;
  const session = { id: SESSION_ID, agent_group_id: GROUP_ID, agent_provider: null } as Session;
  return buildMounts(agentGroup, session, containerConfig, 'claude', {});
}

const commands = (entries: HookEntry[] | undefined): string[] =>
  (entries ?? []).flatMap((e) => (e.hooks ?? []).map((h) => h.command ?? ''));

describe('eval managed settings', () => {
  it('gives a group without the eval-sandbox marker no managed settings', async () => {
    expect(evalManagedSettings(groupDir)).toBeNull();
    const mounts = await spawnMounts();
    expect(mounts.some((m) => m.containerPath === MANAGED_SETTINGS_CONTAINER_PATH)).toBe(false);
    expect(fs.existsSync(managedFile)).toBe(false);
  });

  it('mounts the eval-sandbox gate read-only for a marked group', async () => {
    fs.writeFileSync(path.join(groupDir, '.overlay-eval-sandbox'), 'eval-sandbox\n');
    const mounts = await spawnMounts();
    const mount = mounts.find((m) => m.containerPath === MANAGED_SETTINGS_CONTAINER_PATH);
    expect(mount).toMatchObject({ hostPath: managedFile, readonly: true, mountClass: 'group-state' });
    const managed = JSON.parse(fs.readFileSync(managedFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> };
    expect(managed.hooks.PreToolUse).toEqual([expect.objectContaining({ matcher: EVAL_SANDBOX_GATE_MATCHER })]);
    expect(commands(managed.hooks.PreToolUse)).toEqual([EVAL_SANDBOX_GATE_CMD]);
    expect(managed.hooks.PostToolUse).toBeUndefined();
  });

  it('adds the review-length gates when the group also has that overlay', async () => {
    fs.writeFileSync(path.join(groupDir, '.overlay-eval-sandbox'), 'eval-sandbox\n');
    fs.writeFileSync(path.join(groupDir, '.overlay-review-length'), 'review-length\n');
    await spawnMounts();
    const managed = JSON.parse(fs.readFileSync(managedFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> };
    expect(commands(managed.hooks.PreToolUse)).toEqual([EVAL_SANDBOX_GATE_CMD, REVIEW_LENGTH_GATE_CMD]);
    expect(commands(managed.hooks.PostToolUse)).toEqual([REVIEW_LENGTH_POST_GATE_CMD]);
  });

  it('uses the same hook commands and matchers as the group settings.json, so each runs once', async () => {
    fs.writeFileSync(path.join(groupDir, '.overlay-eval-sandbox'), 'eval-sandbox\n');
    fs.writeFileSync(path.join(groupDir, '.overlay-review-length'), 'review-length\n');
    await spawnMounts();
    const user = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    const managed = (JSON.parse(fs.readFileSync(managedFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    for (const event of ['PreToolUse', 'PostToolUse']) {
      for (const entry of managed[event]) {
        const twin = user[event].find((e) => e.matcher === entry.matcher);
        expect(commands(twin ? [twin] : [])).toEqual(commands([entry]));
      }
    }
  });

  it('removes the file when a group stops being an evaluation copy', async () => {
    fs.writeFileSync(path.join(groupDir, '.overlay-eval-sandbox'), 'eval-sandbox\n');
    await spawnMounts();
    expect(fs.existsSync(managedFile)).toBe(true);
    fs.rmSync(path.join(groupDir, '.overlay-eval-sandbox'));
    const mounts = await spawnMounts();
    expect(fs.existsSync(managedFile)).toBe(false);
    expect(mounts.some((m) => m.containerPath === MANAGED_SETTINGS_CONTAINER_PATH)).toBe(false);
  });
});

// A nested OpenCode reviewer reads no managed settings by itself; the env tells the
// review runner which plugin runs them, and that plugin must exist in the runner
// source the container mounts at /app/src.
describe('nestedRunGateEnv', () => {
  it('names the managed settings file and a plugin file that the /app/src mount carries', () => {
    const env = nestedRunGateEnv();
    expect(env.NANOCLAW_NESTED_HOOK_SETTINGS).toBe(MANAGED_SETTINGS_CONTAINER_PATH);
    expect(env.NANOCLAW_NESTED_OPENCODE_PLUGIN.startsWith('/app/src/')).toBe(true);
    const hostFile = path.join(
      process.cwd(),
      'container',
      'agent-runner',
      'src',
      env.NANOCLAW_NESTED_OPENCODE_PLUGIN.slice('/app/src/'.length),
    );
    expect(fs.existsSync(hostFile)).toBe(true);
  });
});
