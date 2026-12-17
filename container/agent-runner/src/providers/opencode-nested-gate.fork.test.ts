import { afterEach, beforeEach, describe, expect, it } from 'bun:test';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { NanoclawNestedGate } from './opencode-nested-gate.js';

// Fork-owned. A reviewer that an evaluation coworker starts from Bash runs in its
// own OpenCode process without the hook bridge; this plugin keeps the hooks the
// host names for it. These tests pin the tool mapping and the block semantics.

let dir: string;
const saved = { hooks: process.env.NANOCLAW_NESTED_HOOK_SETTINGS, config: process.env.OPENCODE_CONFIG_CONTENT };

// A managed settings file whose PreToolUse hook records its stdin and refuses any Bash command
// that reads a pull request; returns the file's path.
function gateHooks(): string {
  const file = path.join(dir, 'gate.sh');
  fs.writeFileSync(
    file,
    `#!/bin/sh\nin=$(cat)\nprintf '%s\\n' "$in" >> ${dir}/calls\ncase "$in" in *'gh api repos/o/r/pulls'*) echo "refused: answer key" >&2; exit 2;; esac\n`,
    { mode: 0o755 },
  );
  const settings = path.join(dir, 'managed-settings.json');
  const hooks = { PreToolUse: [{ matcher: 'Bash|Read', hooks: [{ type: 'command', command: file }] }] };
  fs.writeFileSync(settings, JSON.stringify({ hooks }));
  return settings;
}

function calls(): Array<Record<string, unknown>> {
  const file = path.join(dir, 'calls');
  if (!fs.existsSync(file)) return [];
  return fs
    .readFileSync(file, 'utf-8')
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line));
}

beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), 'oc-nested-gate-'));
  delete process.env.OPENCODE_CONFIG_CONTENT;
});

afterEach(() => {
  fs.rmSync(dir, { recursive: true, force: true });
  for (const [key, value] of [
    ['NANOCLAW_NESTED_HOOK_SETTINGS', saved.hooks],
    ['OPENCODE_CONFIG_CONTENT', saved.config],
  ] as const) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
});

describe('NanoclawNestedGate', () => {
  it('blocks a tool call that the host hook refuses, with the hook reason', async () => {
    process.env.NANOCLAW_NESTED_HOOK_SETTINGS = gateHooks();
    const plugin = await NanoclawNestedGate();
    await expect(
      plugin['tool.execute.before'](
        { tool: 'bash', sessionID: 's1' },
        { args: { command: 'gh api repos/o/r/pulls/7/comments' } },
      ),
    ).rejects.toThrow('refused: answer key');
  });

  it('passes the hook the Claude Code tool name, snake_case input and the run directory', async () => {
    process.env.NANOCLAW_NESTED_HOOK_SETTINGS = gateHooks();
    const plugin = await NanoclawNestedGate();
    await plugin['tool.execute.before']({ tool: 'read', sessionID: 's1' }, { args: { filePath: 'src/a.cpp' } });
    expect(calls()).toEqual([
      expect.objectContaining({
        hook_event_name: 'PreToolUse',
        session_id: 's1',
        cwd: process.cwd(),
        tool_name: 'Read',
        tool_input: { file_path: 'src/a.cpp' },
      }),
    ]);
  });

  it('runs no hook for a tool the matcher does not select', async () => {
    process.env.NANOCLAW_NESTED_HOOK_SETTINGS = gateHooks();
    const plugin = await NanoclawNestedGate();
    await plugin['tool.execute.before']({ tool: 'glob' }, { args: { pattern: '**/*.h' } });
    expect(calls()).toEqual([]);
  });

  it('refuses every tool when the hook settings file is missing or not JSON', async () => {
    for (const content of [null, '{not json']) {
      const file = path.join(dir, 'managed-settings.json');
      fs.rmSync(file, { force: true });
      if (content !== null) fs.writeFileSync(file, content);
      process.env.NANOCLAW_NESTED_HOOK_SETTINGS = file;
      const plugin = await NanoclawNestedGate();
      await expect(plugin['tool.execute.before']({ tool: 'read' }, { args: { filePath: 'a' } })).rejects.toThrow(
        'cannot read the hook settings',
      );
    }
  });
});
