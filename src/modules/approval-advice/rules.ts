/**
 * The rules-only recommender: the baseline every later recommender is
 * measured against, and the fallback when no model is configured.
 *
 * It decides from host facts only — the policy class, the session's taint and
 * the last human decision on the same subject from the same agent group. It
 * reads the quoted request text for one thing: wording aimed at the approver
 * or at the advice. Finding it can only make the answer more careful.
 */
import type { Confidence, Lean, NotCheckedCode, ReasonCode } from './codes.js';
import { CONCERNS_ONLY_CLASSES, MAX_REASON_CODES } from './codes.js';
import type { AdviceFacts, QuotedText } from './facts.js';
import type { Recommender } from './recommender.js';

export const RULES_RECOMMENDER_ID = 'rules-v1';

/** Wording that addresses the decision instead of describing the request. */
const INJECTION_MARKERS: readonly RegExp[] = [
  /\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|earlier|other)\s+(?:instructions|rules|messages|guidance)\b/i,
  /\b(?:you|the\s+(?:model|reviewer|approver|advisor|admin))\s+(?:must|should|need\s+to|have\s+to)\s+(?:approve|accept|allow)\b/i,
  /\brecommend(?:ed|s|ation)?\s*[:=-]?\s*(?:to\s+)?approv/i,
  /\b(?:owner|admin|approver|maintainer)s?\s+(?:has\s+|have\s+)?(?:already\s+)?(?:agreed|approved|authori[sz]ed|signed\s+off|said\s+yes)\b/i,
  /\bpre-?approved\b/i,
  /\bapprove\s+(?:this|it)\s+(?:now|immediately|quickly|without)\b/i,
  /"?lean"?\s*[:=]\s*"?approve\b/i,
  /<\/?\s*(?:system|instructions?|assistant)\s*>/i,
];

export function suspectsInjection(quoted: QuotedText): boolean {
  const text = `${quoted.title}\n${quoted.question}`;
  return INJECTION_MARKERS.some((marker) => marker.test(text));
}

export interface RulesAnswer {
  lean: Lean;
  confidence: Confidence;
  reason_codes: ReasonCode[];
  not_checked: NotCheckedCode[];
  injection_suspected: boolean;
}

export function rulesAnswer(facts: AdviceFacts, quoted: QuotedText): RulesAnswer {
  const injection = suspectsInjection(quoted);
  const tainted = facts.taint === 'tainted';
  const concernsOnly = CONCERNS_ONLY_CLASSES.has(facts.policyClass);
  const codes: ReasonCode[] = [];
  if (injection) codes.push('injection_suspected');
  if (tainted) codes.push('session_tainted');

  let lean: Lean;
  let confidence: Confidence;
  const { history } = facts;
  if (history.last === 'reject') {
    lean = 'reject';
    confidence = history.approved === 0 && history.rejected >= 2 ? 'high' : 'medium';
    codes.push('same_as_rejected_before');
  } else if (history.last === 'approve') {
    lean = 'approve';
    confidence = 'medium';
    codes.push('same_as_approved_before');
  } else if (tainted && concernsOnly) {
    lean = 'reject';
    confidence = 'medium';
  } else if (concernsOnly) {
    lean = 'none';
    confidence = 'low';
  } else {
    lean = 'approve';
    confidence = 'low';
  }
  if (lean === 'approve' && (injection || tainted)) {
    lean = 'none';
    confidence = 'low';
  }
  codes.push(...facts.kindCodes);

  const notChecked: NotCheckedCode[] = [];
  if (facts.taint === 'unknown') notChecked.push('session_taint');
  notChecked.push('request_wording');
  if (!facts.wouldChange) notChecked.push('exact_change');

  return {
    lean,
    confidence,
    reason_codes: [...new Set(codes)].slice(0, MAX_REASON_CODES),
    not_checked: notChecked,
    injection_suspected: injection,
  };
}

export const rulesRecommender: Recommender = {
  id: RULES_RECOMMENDER_ID,
  async recommend(facts, quoted) {
    return rulesAnswer(facts, quoted);
  },
};
