/**
 * Overlay hook registration in the group's settings.json, driven through the
 * real `buildMounts` (which injects the hooks whenever DASHBOARD_PORT is set —
 * it defaults to 3737). Covers the Stop hook that holds a turn open while a PR
 * description explains an older head: registered once alongside the other
 * critique-gate hooks, idempotent across respawns, absent under
 * disable_overlays=1.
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
  BOT_HOLD_GATE_CMD,
  BOT_HOLD_GATE_MATCHER,
  EVAL_SANDBOX_GATE_CMD,
  EVAL_SANDBOX_GATE_MATCHER,
  GITHUB_COMMENT_BODY_GATE_CMD,
  GITHUB_COMMENT_BODY_GATE_MATCHER,
  PR_SIZE_BLOCK_GATE_CMD,
  PR_SIZE_GATE_CMD,
  REVIEW_LENGTH_GATE_CMD,
  REVIEW_LENGTH_GATE_MATCHER,
  STAND_DOWN_GATE_CMD,
  STAND_DOWN_GATE_MATCHER,
  TRIAGE_SEVERITY_HOOK_CMD,
  TRIAGE_SEVERITY_HOOK_MATCHER,
  buildMounts,
  ensureBotHoldGate,
  ensureEvalSandboxGate,
  ensureGithubCommentBodyGate,
  ensurePrDescriptionGate,
  ensureReviewLengthGate,
  ensureStandDownGate,
  ensureTriageSeverityHook,
} from './container-runner.js';
import type { AgentGroup, Session } from './types.js';

const GROUP_ID = 'ag-overlay-hook-registration';
const FOLDER = 'overlay-hook-registration';
const SESSION_ID = 'sess-overlay-hook-registration';

const containerConfig = {
  mcpServers: {},
  packages: { apt: [], npm: [] },
  additionalMounts: [],
  skills: [],
} as unknown as ContainerConfig;

const groupDir = path.resolve(GROUPS_DIR, FOLDER);
const claudeShared = path.join(DATA_DIR, 'v2-sessions', GROUP_ID, '.claude-shared');
const settingsFile = path.join(claudeShared, 'settings.json');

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

type HookEntry = { matcher?: string; hooks?: Array<{ command?: string }> };

async function settingsAfterSpawn(group: Partial<AgentGroup> = {}): Promise<Record<string, HookEntry[]>> {
  const agentGroup = { id: GROUP_ID, name: 'Overlay Hooks', folder: FOLDER, ...group } as AgentGroup;
  const session = { id: SESSION_ID, agent_group_id: GROUP_ID, agent_provider: null } as Session;
  await buildMounts(agentGroup, session, containerConfig, 'claude', {});
  return (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
}

const count = (entries: HookEntry[] | undefined, script: string): number =>
  (entries ?? []).filter((e) => e.hooks?.some((h) => h.command?.includes(script))).length;

describe('overlay hook registration', () => {
  it('registers gate-explain-on-stop.sh as a Stop hook next to the critique hooks, once', async () => {
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.Stop, 'gate-explain-on-stop.sh')).toBe(1);
    const entry = hooks.Stop.find((e) => e.hooks?.some((h) => h.command?.includes('gate-explain-on-stop.sh')));
    expect(entry?.hooks?.[0].command).toBe('bash /app/hooks/gate-explain-on-stop.sh');
    // Respawn: the hasCmd guard keeps it single.
    hooks = await settingsAfterSpawn();
    expect(count(hooks.Stop, 'gate-explain-on-stop.sh')).toBe(1);
  });

  it('registers gate-critique-on-deliver.sh on Bash only, once, and replaces an older send_message matcher', async () => {
    // The message doors run the script from the runner (delivery-gate.ts). A
    // hook that also matched send_message would run it twice per send, and the
    // script consumes a one-shot bypass on the allow path.
    let hooks = await settingsAfterSpawn();
    const gate = () =>
      hooks.PreToolUse.filter((e) => e.hooks?.some((h) => h.command?.includes('gate-critique-on-deliver.sh')));
    expect(gate()).toHaveLength(1);
    expect(gate()[0].matcher).toBe('Bash');
    // A group whose settings.json predates the move keeps the old matcher until a respawn rewrites it.
    const settings = JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> };
    for (const e of settings.hooks.PreToolUse) {
      if (e.hooks?.some((h) => h.command?.includes('gate-critique-on-deliver.sh')))
        e.matcher = 'mcp__nanoclaw__send_message|Bash';
    }
    fs.writeFileSync(settingsFile, JSON.stringify(settings));
    hooks = await settingsAfterSpawn();
    expect(gate()).toHaveLength(1);
    expect(gate()[0].matcher).toBe('Bash');
  });

  it('registers no critique recorder hook, and removes one an older host left', async () => {
    // The codex MCP bridge records each critique round for every provider
    // (critique-record.ts). The recorder counts rounds, so a hook beside the
    // bridge would count each round twice.
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PostToolUse, 'track-critique.sh')).toBe(0);
    const settings = JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> };
    settings.hooks.PostToolUse = [
      ...(settings.hooks.PostToolUse ?? []),
      {
        matcher: 'mcp__codex__codex|mcp__codex__codex-reply',
        hooks: [{ command: 'bash /app/hooks/track-critique.sh' }],
      },
    ];
    fs.writeFileSync(settingsFile, JSON.stringify(settings));
    hooks = await settingsAfterSpawn();
    expect(count(hooks.PostToolUse, 'track-critique.sh')).toBe(0);
  });

  it('registers gate-pr-description.sh as a PreToolUse Bash hook for every group, once', async () => {
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-pr-description.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-pr-description.sh')));
    expect(entry?.matcher).toBe('Bash');
    expect(entry?.hooks?.[0].command).toBe('bash /app/hooks/gate-pr-description.sh');
    hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-pr-description.sh')).toBe(1);
    // Not an overlay gate: a group with overlays disabled still keeps descriptions short.
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-pr-description.sh')).toBe(1);
  });

  it('registers the description gate without the dashboard hook block (DASHBOARD_PORT=0 path)', () => {
    // buildMounts calls ensurePrDescriptionGate outside the dashboard block; a bare
    // settings.json (what a group has when the dashboard hooks never ran) gets it.
    fs.writeFileSync(settingsFile, '{}');
    ensurePrDescriptionGate(settingsFile);
    ensurePrDescriptionGate(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-pr-description.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: 'Bash' });
  });

  it('registers gate-pr-size.sh as a PostToolUse Bash hook for every group, once', async () => {
    // A warning after the tool, never a PreToolUse refusal: the PR is created either way.
    // The timeout covers the hook's GitHub read of the PR's files (8 s at most).
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PostToolUse, 'gate-pr-size.sh')).toBe(1);
    expect(count(hooks.PreToolUse, 'gate-pr-size.sh')).toBe(0);
    const entry = hooks.PostToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-pr-size.sh')));
    expect(entry).toMatchObject({ matcher: 'Bash', hooks: [{ command: PR_SIZE_GATE_CMD, timeout: 10 }] });
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PostToolUse, 'gate-pr-size.sh')).toBe(1);
  });

  it('registers gate-pr-size-block.sh as a PreToolUse Bash hook for every group, once', async () => {
    // The refusal must run before `gh pr create`; the timeout covers its git reads (2 s each).
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-pr-size-block.sh')).toBe(1);
    expect(count(hooks.PostToolUse, 'gate-pr-size-block.sh')).toBe(0);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-pr-size-block.sh')));
    expect(entry).toMatchObject({ matcher: 'Bash', hooks: [{ command: PR_SIZE_BLOCK_GATE_CMD, timeout: 10 }] });
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-pr-size-block.sh')).toBe(1);
  });

  it('registers gate-eval-sandbox.sh as a PreToolUse hook for every group, once', async () => {
    // Self-scoped by the eval-sandbox marker, so every group carries it and only an
    // evaluation group feels it; the matcher covers Bash and every MCP tool.
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-eval-sandbox.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-eval-sandbox.sh')));
    expect(entry?.matcher).toBe(EVAL_SANDBOX_GATE_MATCHER);
    const matches = (tool: string) => new RegExp(`^(${entry?.matcher})$`).test(tool);
    expect(matches('mcp__slang-mcp__discord_send_message')).toBe(true);
    expect(matches('mcp__slang-mcp__github_create_or_update_file')).toBe(true);
    expect(matches('TodoWrite')).toBe(false);
    expect(entry?.hooks?.[0].command).toBe(EVAL_SANDBOX_GATE_CMD);
    hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-eval-sandbox.sh')).toBe(1);
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-eval-sandbox.sh')).toBe(1);
  });

  it('registers the eval-sandbox gate without the dashboard hook block, idempotently', () => {
    fs.writeFileSync(settingsFile, '{}');
    ensureEvalSandboxGate(settingsFile);
    ensureEvalSandboxGate(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-eval-sandbox.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: EVAL_SANDBOX_GATE_MATCHER });
  });

  it('registers gate-review-length.sh as a PreToolUse hook for every group, once', async () => {
    // Self-scoped by the review-length marker, so every group carries it and only a
    // group with the overlay has its review text capped.
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-review-length.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-review-length.sh')));
    expect(entry?.matcher).toBe(REVIEW_LENGTH_GATE_MATCHER);
    expect(entry?.matcher).toContain('mcp__github__submit_pending_pull_request_review');
    expect(entry?.hooks?.[0].command).toBe(REVIEW_LENGTH_GATE_CMD);
    hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-review-length.sh')).toBe(1);
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-review-length.sh')).toBe(1);
  });

  it('registers the review-length gate without the dashboard hook block, idempotently', () => {
    fs.writeFileSync(settingsFile, '{}');
    ensureReviewLengthGate(settingsFile);
    ensureReviewLengthGate(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-review-length.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: REVIEW_LENGTH_GATE_MATCHER });
  });

  it('registers gate-github-comment-body.sh as a PreToolUse hook for every group, once', async () => {
    // Not an overlay gate: every group, overlays or not, posts GitHub bodies the same way.
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-github-comment-body.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) =>
      e.hooks?.some((h) => h.command?.includes('gate-github-comment-body.sh')),
    );
    expect(entry?.matcher).toBe(GITHUB_COMMENT_BODY_GATE_MATCHER);
    expect(entry?.matcher?.split('|')[0]).toBe('Bash');
    expect(entry?.matcher).toContain('mcp__github__add_issue_comment');
    expect(entry?.hooks?.[0].command).toBe(GITHUB_COMMENT_BODY_GATE_CMD);
    hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-github-comment-body.sh')).toBe(1);
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-github-comment-body.sh')).toBe(1);
  });

  it('registers the GitHub comment-body gate without the dashboard hook block, idempotently', () => {
    fs.writeFileSync(settingsFile, '{}');
    ensureGithubCommentBodyGate(settingsFile);
    ensureGithubCommentBodyGate(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-github-comment-body.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: GITHUB_COMMENT_BODY_GATE_MATCHER });
  });

  it('registers gate-stand-down.sh as a PreToolUse send_message hook for every group, once', async () => {
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'gate-stand-down.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-stand-down.sh')));
    expect(entry).toMatchObject({ matcher: STAND_DOWN_GATE_MATCHER, hooks: [{ command: STAND_DOWN_GATE_CMD }] });
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-stand-down.sh')).toBe(1);
  });

  it('registers the stand-down gate without the dashboard hook block, idempotently', () => {
    fs.writeFileSync(settingsFile, '{}');
    ensureStandDownGate(settingsFile);
    ensureStandDownGate(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-stand-down.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: STAND_DOWN_GATE_MATCHER });
  });

  it('registers triage-severity.sh as a PreToolUse send_message hook for every group, once', async () => {
    let hooks = await settingsAfterSpawn();
    expect(count(hooks.PreToolUse, 'triage-severity.sh')).toBe(1);
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('triage-severity.sh')));
    expect(entry).toMatchObject({
      matcher: TRIAGE_SEVERITY_HOOK_MATCHER,
      hooks: [{ command: TRIAGE_SEVERITY_HOOK_CMD }],
    });
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'triage-severity.sh')).toBe(1);
  });

  it('registers the triage-severity hook without the dashboard hook block, idempotently', () => {
    fs.writeFileSync(settingsFile, '{}');
    ensureTriageSeverityHook(settingsFile);
    ensureTriageSeverityHook(settingsFile);
    const hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'triage-severity.sh')).toBe(1);
    expect(hooks.PreToolUse[0]).toMatchObject({ matcher: TRIAGE_SEVERITY_HOOK_MATCHER });
  });

  it('registers gate-bot-hold.sh on Bash and the GitHub MCP tools for every group, once', async () => {
    let hooks = await settingsAfterSpawn();
    const entry = hooks.PreToolUse.find((e) => e.hooks?.some((h) => h.command?.includes('gate-bot-hold.sh')));
    expect(entry).toMatchObject({ matcher: BOT_HOLD_GATE_MATCHER, hooks: [{ command: BOT_HOLD_GATE_CMD }] });
    hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.PreToolUse, 'gate-bot-hold.sh')).toBe(1);
    fs.writeFileSync(settingsFile, '{}');
    ensureBotHoldGate(settingsFile);
    ensureBotHoldGate(settingsFile);
    hooks = (JSON.parse(fs.readFileSync(settingsFile, 'utf-8')) as { hooks: Record<string, HookEntry[]> }).hooks;
    expect(count(hooks.PreToolUse, 'gate-bot-hold.sh')).toBe(1);
  });

  it('is not registered when overlays are disabled for the group', async () => {
    const hooks = await settingsAfterSpawn({ disable_overlays: 1 });
    expect(count(hooks.Stop, 'gate-explain-on-stop.sh')).toBe(0);
    expect(count(hooks.PostToolUse, 'track-critique.sh')).toBe(0);
  });
});
