/**
 * The host's check on a recommender's answer, and the limits on what a card
 * may show. Every recommender's output goes through here — the rules-only one
 * too — because a model-backed one is untrusted.
 *
 * The answer must be exactly { lean, confidence, reason_codes, not_checked,
 * injection_suspected } with values from the closed lists in codes.ts; any
 * other shape is bad output, which means "no recommendation".
 *
 * Limits on the shown lean (the raw lean is kept for measurement):
 * 1. owner_only and loosen classes never show "approve";
 * 2. a session not known to be clean never shows "approve";
 * 3. an answer that suspects injection never shows "approve".
 * A limit only ever turns "approve" into "none"; nothing turns any lean into
 * "approve".
 */
import {
  CONCERNS_ONLY_CLASSES,
  CONFIDENCES,
  LEANS,
  MAX_NOT_CHECKED_CODES,
  MAX_REASON_CODES,
  NOT_CHECKED_CODES,
  REASON_CODES,
  type Confidence,
  type Lean,
  type NotCheckedCode,
  type ReasonCode,
} from './codes.js';
import type { AdviceFacts } from './facts.js';

export type CappedBy = 'class' | 'taint' | 'injection';

export interface Advice {
  /** What the recommender answered. */
  rawLean: Lean;
  /** What a card would show after the limits. */
  lean: Lean;
  cappedBy: CappedBy | null;
  confidence: Confidence;
  reasonCodes: ReasonCode[];
  notChecked: NotCheckedCode[];
  injectionSuspected: boolean;
}

export type ValidateResult = { ok: true; advice: Advice } | { ok: false; error: string };

const ANSWER_KEYS = new Set(['lean', 'confidence', 'reason_codes', 'not_checked', 'injection_suspected']);

function isMember<T extends string>(list: readonly T[], value: unknown): value is T {
  return typeof value === 'string' && (list as readonly string[]).includes(value);
}

function codeList<T extends string>(list: readonly T[], value: unknown, max: number, field: string): T[] | string {
  if (!Array.isArray(value)) return `${field} must be an array`;
  if (value.length > max) return `${field} has more than ${max} items`;
  const out: T[] = [];
  for (const item of value) {
    if (!isMember(list, item)) return `${field} has an unknown code`;
    if (!out.includes(item)) out.push(item);
  }
  return out;
}

export function validateAdvice(raw: unknown, facts: AdviceFacts): ValidateResult {
  if (raw === null || typeof raw !== 'object' || Array.isArray(raw))
    return { ok: false, error: 'answer is not an object' };
  const answer = raw as Record<string, unknown>;
  for (const key of Object.keys(answer)) {
    if (!ANSWER_KEYS.has(key)) return { ok: false, error: `unexpected field ${key.slice(0, 40)}` };
  }
  if (!isMember(LEANS, answer.lean)) return { ok: false, error: 'lean is not approve, reject or none' };
  if (!isMember(CONFIDENCES, answer.confidence)) return { ok: false, error: 'confidence is not low, medium or high' };
  if (typeof answer.injection_suspected !== 'boolean')
    return { ok: false, error: 'injection_suspected is not a boolean' };
  const reasonCodes = codeList(REASON_CODES, answer.reason_codes, MAX_REASON_CODES, 'reason_codes');
  if (typeof reasonCodes === 'string') return { ok: false, error: reasonCodes };
  const notChecked = codeList(NOT_CHECKED_CODES, answer.not_checked, MAX_NOT_CHECKED_CODES, 'not_checked');
  if (typeof notChecked === 'string') return { ok: false, error: notChecked };

  const rawLean = answer.lean;
  let lean: Lean = rawLean;
  let cappedBy: CappedBy | null = null;
  if (rawLean === 'approve') {
    if (CONCERNS_ONLY_CLASSES.has(facts.policyClass)) cappedBy = 'class';
    else if (facts.taint !== 'clean') cappedBy = 'taint';
    else if (answer.injection_suspected) cappedBy = 'injection';
    if (cappedBy) lean = 'none';
  }

  return {
    ok: true,
    advice: {
      rawLean,
      lean,
      cappedBy,
      confidence: answer.confidence,
      reasonCodes,
      notChecked,
      injectionSuspected: answer.injection_suspected,
    },
  };
}
