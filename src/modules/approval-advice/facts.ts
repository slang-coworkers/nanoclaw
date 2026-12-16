/**
 * The two inputs a recommender gets, kept apart:
 *
 * - AdviceFacts — built by the host from the action, the payload that would
 *   run, the session and the host's own record of earlier decisions. A
 *   recommender should decide from these.
 * - QuotedText  — the card's title and question as the requesting agent wrote
 *   them, cut to a fixed length. Untrusted: it may carry text the agent read
 *   somewhere and was steered by. It may make advice more careful, never less.
 */
import type { Classification } from './classes.js';
import type { PolicyClass, ReasonCode, Taint } from './codes.js';
import type { History } from './store.js';

export const MAX_QUOTED_TITLE = 120;
export const MAX_QUOTED_QUESTION = 600;

export interface AdviceFacts {
  action: string;
  kind: string;
  subject: string;
  policyClass: PolicyClass;
  kindCodes: ReasonCode[];
  knownAction: boolean;
  agentGroupId: string;
  sessionId: string;
  /** Until a prompt-injection guardrail supplies a per-session signal, always 'unknown'. */
  taint: Taint;
  wouldChange: Record<string, unknown> | null;
  /** Earlier human decisions on the same subject from the same agent group, newest first. */
  history: History;
}

export interface QuotedText {
  title: string;
  question: string;
}

export interface FactsInput {
  classification: Classification;
  agentGroupId: string;
  sessionId: string;
  title: string;
  question: string;
  history: History;
  taint?: Taint;
}

export function buildFacts(input: FactsInput): { facts: AdviceFacts; quoted: QuotedText } {
  const c = input.classification;
  return {
    facts: {
      action: c.action,
      kind: c.kind,
      subject: c.subject,
      policyClass: c.policyClass,
      kindCodes: [...c.kindCodes],
      knownAction: c.known,
      agentGroupId: input.agentGroupId,
      sessionId: input.sessionId,
      taint: input.taint ?? 'unknown',
      wouldChange: c.wouldChange,
      history: input.history,
    },
    quoted: {
      title: input.title.slice(0, MAX_QUOTED_TITLE),
      question: input.question.slice(0, MAX_QUOTED_QUESTION),
    },
  };
}
