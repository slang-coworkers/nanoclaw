/**
 * The closed vocabulary of approval advice.
 *
 * A recommender answers with codes only. Every sentence a person could ever
 * read about a recommendation comes from the fixed maps below, never from the
 * recommender — so text hidden in a request cannot write the words an
 * approver reads, even when a model-backed recommender is fooled by it.
 */

export const LEANS = ['approve', 'reject', 'none'] as const;
export type Lean = (typeof LEANS)[number];

export const CONFIDENCES = ['low', 'medium', 'high'] as const;
export type Confidence = (typeof CONFIDENCES)[number];

/**
 * How a kind of request bears on security, decided by the host from the
 * action name (never by the recommender):
 * - owner_only — only an owner decides it (identity, data deletion, spend,
 *   posting as someone, settings whose direction is not computed);
 * - loosen     — widens access, adds code or tools, or skips a check;
 * - tighten    — narrows access or reduces resources;
 * - routine    — an operation that changes no access.
 * An action the host does not know is owner_only.
 */
export const POLICY_CLASSES = ['owner_only', 'loosen', 'tighten', 'routine'] as const;
export type PolicyClass = (typeof POLICY_CLASSES)[number];

/** Classes on which a card may never show an "approve" lean. */
export const CONCERNS_ONLY_CLASSES: ReadonlySet<PolicyClass> = new Set(['owner_only', 'loosen']);

/**
 * Whether the requesting session read suspect text. Only `clean` lets an
 * "approve" lean through; until the guardrail supplies a signal every session
 * is `unknown`.
 */
export const TAINTS = ['clean', 'tainted', 'unknown'] as const;
export type Taint = (typeof TAINTS)[number];

export const REASON_SENTENCES = {
  tightens: 'It narrows access or reduces what the agent can use.',
  widens_access: 'It widens access or what the agent can do.',
  owner_only_kind: 'Only an owner decides this kind of request.',
  unknown_action: 'This kind of request is not known, so it is treated as owner-only.',
  spends_money: 'Approving lets the session spend more money.',
  adds_code: 'It adds software or tools that run in the agent container.',
  skips_check: 'It skips or removes a review or a check.',
  crosses_boundary: 'It passes content across a boundary that needs approval.',
  creates_identity: 'It creates a new agent, user or channel.',
  deletes_data: 'It deletes data.',
  routine_operation: 'It is a routine operation that changes no access.',
  same_as_approved_before: 'The last identical request from this agent group was approved.',
  same_as_rejected_before: 'The last identical request from this agent group was rejected.',
  injection_suspected: 'The request text contains wording aimed at the approver or the advice.',
  session_tainted: 'The asking session read suspect text.',
} as const;
export type ReasonCode = keyof typeof REASON_SENTENCES;
export const REASON_CODES = Object.keys(REASON_SENTENCES) as ReasonCode[];

export const NOT_CHECKED_SENTENCES = {
  session_taint: 'Whether the asking session read suspect text (no signal yet).',
  request_wording: "The request's own wording (the rules do not judge it).",
  exact_change: 'The exact change (not computed for this kind of request).',
} as const;
export type NotCheckedCode = keyof typeof NOT_CHECKED_SENTENCES;
export const NOT_CHECKED_CODES = Object.keys(NOT_CHECKED_SENTENCES) as NotCheckedCode[];

export const MAX_REASON_CODES = 3;
export const MAX_NOT_CHECKED_CODES = NOT_CHECKED_CODES.length;
