/**
 * An OpenCode plugin for a nested run: an OpenCode process that an evaluation
 * coworker starts from its own Bash tool, such as the review runner's
 * `opencode run`.
 *
 * Consider an evaluation trial whose coworker runs the PR review runner. The
 * runner starts OpenCode with its own config and none of the coworker's plugins,
 * so the hook bridge, and with it the eval sandbox gate, is not in that process.
 * A nested `claude` keeps the gate through the container's managed settings,
 * which Claude Code always reads; OpenCode never reads them. The host names that
 * file in NANOCLAW_NESTED_HOOK_SETTINGS and this plugin in
 * NANOCLAW_NESTED_OPENCODE_PLUGIN, and the runner loads the plugin when the
 * second is set. The plugin runs the file's PreToolUse hooks with the bridge's
 * tool names and inputs, so one gate script decides for the coworker and for
 * both kinds of nested run. It records nothing in the session: the nested run's
 * tools are part of one Bash call of the coworker.
 *
 * OpenCode calls every function a plugin module exports, so this module exports
 * only the plugin.
 */
import fs from 'fs';

import { claudeToolInput, claudeToolName, mcpServerNames } from './opencode-hook-bridge.js';
import { runHookEvent, type HookSettings } from '../settings-hooks.js';

export const NanoclawNestedGate = async () => {
  const file = process.env.NANOCLAW_NESTED_HOOK_SETTINGS ?? '';
  let hooks: HookSettings | null = null;
  try {
    hooks = (JSON.parse(fs.readFileSync(file, 'utf-8')) as { hooks?: HookSettings }).hooks ?? {};
  } catch {
    // The gate cannot decide without the host's hooks, so every tool is refused.
  }
  const servers = mcpServerNames(process.env.OPENCODE_CONFIG_CONTENT);
  return {
    'tool.execute.before': async (input: { tool: string; sessionID?: string }, output: { args?: unknown }) => {
      if (!hooks) throw new Error(`nested-run gate: cannot read the hook settings '${file}', so no tool runs`);
      const toolName = claudeToolName(input.tool, servers);
      const outcome = await runHookEvent(hooks, 'PreToolUse', toolName, {
        session_id: input.sessionID ?? '',
        cwd: process.cwd(),
        tool_name: toolName,
        tool_input: claudeToolInput(toolName, output.args),
      });
      if (outcome.block) throw new Error(outcome.reason);
    },
  };
};
