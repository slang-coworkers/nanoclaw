/**
 * Host-side classification of an approval request: its policy class, the
 * reasons that come with its kind, a subject key for "the same request
 * before", and a summary of what would change.
 *
 * Everything here is computed from the action name and the payload the
 * registered handler would run on approve — never from the card text, which
 * the requesting agent wrote. The summary keeps no free text and no values
 * that may hold secrets (command arguments, server config, message content);
 * those reach the subject key only as a hash.
 */
import { shortHash } from './hash.js';
import type { PolicyClass, ReasonCode } from './codes.js';

export interface ActionRule {
  policyClass: PolicyClass;
  kindCodes: ReasonCode[];
}

const OWNER_ONLY: ActionRule = { policyClass: 'owner_only', kindCodes: ['owner_only_kind'] };
const TIGHTEN: ActionRule = { policyClass: 'tighten', kindCodes: ['tightens'] };
const ROUTINE: ActionRule = { policyClass: 'routine', kindCodes: ['routine_operation'] };
const UNKNOWN: ActionRule = { policyClass: 'owner_only', kindCodes: ['unknown_action'] };

/** Module approval actions (the `action` passed to requestApproval). */
export const ACTION_RULES: Readonly<Record<string, ActionRule>> = {
  install_packages: { policyClass: 'loosen', kindCodes: ['adds_code'] },
  add_mcp_server: { policyClass: 'loosen', kindCodes: ['adds_code', 'widens_access'] },
  create_agent: { policyClass: 'owner_only', kindCodes: ['creates_identity'] },
  a2a_message_gate: { policyClass: 'loosen', kindCodes: ['crosses_boundary'] },
  cost_decision: { policyClass: 'owner_only', kindCodes: ['spends_money'] },
  critique_gate_bypass: { policyClass: 'loosen', kindCodes: ['skips_check'] },
  stop_runaway_session: { policyClass: 'tighten', kindCodes: ['tightens'] },
};

/**
 * `ncl` commands that reach a card (access 'approval'), keyed by command name.
 * A command whose effect depends on values the host does not compare yet
 * (scalar config updates, allow-list replacement, wiring updates) is
 * owner_only until it does.
 */
export const CLI_COMMAND_RULES: Readonly<Record<string, ActionRule>> = {
  'destinations-add': { policyClass: 'loosen', kindCodes: ['widens_access'] },
  'destinations-remove': TIGHTEN,
  'groups-config-add-mcp-server': { policyClass: 'loosen', kindCodes: ['adds_code', 'widens_access'] },
  'groups-config-add-mount': { policyClass: 'loosen', kindCodes: ['widens_access'] },
  'groups-config-add-package': { policyClass: 'loosen', kindCodes: ['adds_code'] },
  'groups-config-remove-mcp-server': TIGHTEN,
  'groups-config-remove-mount': TIGHTEN,
  'groups-config-remove-package': TIGHTEN,
  'groups-config-update': OWNER_ONLY,
  'groups-coworker-type-set': OWNER_ONLY,
  'groups-create': { policyClass: 'owner_only', kindCodes: ['creates_identity'] },
  'groups-delete': { policyClass: 'owner_only', kindCodes: ['deletes_data'] },
  'groups-mcp-tools-set': OWNER_ONLY,
  'groups-restart': ROUTINE,
  'groups-update': OWNER_ONLY,
  'members-add': { policyClass: 'loosen', kindCodes: ['widens_access'] },
  'members-remove': TIGHTEN,
  'messaging-groups-create': { policyClass: 'owner_only', kindCodes: ['creates_identity'] },
  'messaging-groups-delete': { policyClass: 'owner_only', kindCodes: ['deletes_data'] },
  'messaging-groups-send': OWNER_ONLY,
  'messaging-groups-update': OWNER_ONLY,
  'policies-remove': { policyClass: 'loosen', kindCodes: ['skips_check'] },
  'policies-set': TIGHTEN,
  'pr-mappings-remap': OWNER_ONLY,
  'roles-grant': { policyClass: 'loosen', kindCodes: ['widens_access'] },
  'roles-revoke': TIGHTEN,
  'sessions-replay-failed': ROUTINE,
  'sessions-update': OWNER_ONLY,
  'users-create': { policyClass: 'owner_only', kindCodes: ['creates_identity'] },
  'users-update': OWNER_ONLY,
  'wirings-create': { policyClass: 'loosen', kindCodes: ['widens_access'] },
  'wirings-delete': TIGHTEN,
  'wirings-update': OWNER_ONLY,
};

export interface Classification {
  action: string;
  /** The action, or `cli_command:<command>` for an ncl command. */
  kind: string;
  policyClass: PolicyClass;
  kindCodes: ReasonCode[];
  /** False when the host has no rule for this kind (then it is owner_only). */
  known: boolean;
  /** `<kind>#<hash>`: equal for requests that would run the same thing. */
  subject: string;
  /** What would change, without free text or secret-bearing values; null when not computed. */
  wouldChange: Record<string, unknown> | null;
}

const MAX_NAME = 100;
const MAX_LIST = 20;

function str(value: unknown, max = MAX_NAME): string | null {
  return typeof value === 'string' ? value.slice(0, max) : null;
}

function num(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function strList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value
    .filter((item): item is string => typeof item === 'string')
    .map((item) => item.slice(0, MAX_NAME))
    .sort()
    .slice(0, MAX_LIST);
}

function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function cliFrame(payload: Record<string, unknown>): { command: string | null; args: Record<string, unknown> } {
  const frame = record(payload.frame);
  return { command: typeof frame.command === 'string' ? frame.command : null, args: record(frame.args) };
}

/** What makes two requests of a kind "the same", and a safe summary of the change. */
function identityAndChange(
  action: string,
  payload: Record<string, unknown>,
): { identity: unknown; wouldChange: Record<string, unknown> | null } {
  switch (action) {
    case 'cli_command': {
      const { command, args } = cliFrame(payload);
      return { identity: { command, args }, wouldChange: { command, arg_keys: Object.keys(args).sort() } };
    }
    case 'install_packages': {
      const apt = strList(payload.apt);
      const npm = strList(payload.npm);
      return { identity: { apt, npm }, wouldChange: { apt, npm } };
    }
    case 'add_mcp_server': {
      const { name, command, args, url, type } = payload;
      return {
        identity: { name, command, args, url, type },
        wouldChange: { server: str(name), config_keys: Object.keys(payload).sort() },
      };
    }
    case 'create_agent': {
      const name = str(payload.name);
      const template = str(payload.template);
      return { identity: { name, template }, wouldChange: { agent: name, template } };
    }
    case 'a2a_message_gate': {
      const to = str(payload.platform_id);
      return { identity: { to }, wouldChange: { to_agent_group: to } };
    }
    case 'cost_decision':
      return { identity: {}, wouldChange: { spent_usd: num(payload.spentUsd), ceiling_usd: num(payload.capUsd) } };
    case 'critique_gate_bypass': {
      const repo = str(payload.repo);
      return { identity: { repo }, wouldChange: { repo, pr_number: num(payload.prNumber) } };
    }
    case 'stop_runaway_session':
      return {
        identity: {},
        wouldChange: {
          session: str(payload.sessionId),
          turns: num(payload.turns),
          output_bytes: num(payload.outputBytes),
        },
      };
    default:
      return { identity: payload, wouldChange: null };
  }
}

export function classify(action: string, payload: Record<string, unknown>): Classification {
  let kind = action;
  let rule: ActionRule | undefined;
  if (action === 'cli_command') {
    const { command } = cliFrame(payload);
    kind = `cli_command:${command ?? '?'}`;
    if (command && Object.hasOwn(CLI_COMMAND_RULES, command)) rule = CLI_COMMAND_RULES[command];
  } else if (Object.hasOwn(ACTION_RULES, action)) {
    rule = ACTION_RULES[action];
  }
  const { identity, wouldChange } = identityAndChange(action, payload);
  const effective = rule ?? UNKNOWN;
  return {
    action,
    kind,
    policyClass: effective.policyClass,
    kindCodes: [...effective.kindCodes],
    known: rule !== undefined,
    subject: `${kind}#${shortHash(identity)}`,
    wouldChange,
  };
}
