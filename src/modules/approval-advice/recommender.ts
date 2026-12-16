/**
 * One interface for every recommender (rules-only today; a model-backed one
 * later), and the runner that bounds it.
 *
 * A recommender gets the host facts and the quoted text, and returns a raw
 * answer the host then validates. It has no tools and no handle on the
 * approval: it cannot approve, reject, edit a card or delay one. The runner
 * gives it ADVICE_TIMEOUT_MS; past that, or on any error or bad answer, the
 * result is "no recommendation" and nothing else changes.
 */
import type { AdviceFacts, QuotedText } from './facts.js';
import { validateAdvice, type Advice } from './validate.js';

export interface Recommender {
  /** Stable id recorded with every result, e.g. 'rules-v1'. */
  readonly id: string;
  /** Return the raw answer, or null for "no recommendation". Must have no side effects. */
  recommend(facts: AdviceFacts, quoted: QuotedText, signal: AbortSignal): Promise<unknown>;
}

/** Always "no recommendation". */
export const nullRecommender: Recommender = {
  id: 'null',
  async recommend() {
    return null;
  },
};

export const ADVICE_TIMEOUT_MS = 5000;

export type RunStatus = 'ok' | 'skipped' | 'timeout' | 'bad_output' | 'error';

export interface RunResult {
  status: RunStatus;
  advice: Advice | null;
  latencyMs: number;
  /** Short diagnostic for the log; never shown to a person. */
  detail?: string;
}

const TIMED_OUT = Symbol('timed-out');

export async function runRecommender(
  recommender: Recommender,
  facts: AdviceFacts,
  quoted: QuotedText,
  timeoutMs: number = ADVICE_TIMEOUT_MS,
): Promise<RunResult> {
  const started = Date.now();
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<typeof TIMED_OUT>((resolve) => {
    timer = setTimeout(() => {
      controller.abort();
      resolve(TIMED_OUT);
    }, timeoutMs);
  });
  try {
    const pending = Promise.resolve().then(() => recommender.recommend(facts, quoted, controller.signal));
    // A late failure after the timeout has already answered must not surface
    // as an unhandled rejection.
    pending.catch(() => undefined);
    const raw = await Promise.race([pending, timeout]);
    const latencyMs = Date.now() - started;
    if (raw === TIMED_OUT) return { status: 'timeout', advice: null, latencyMs };
    if (raw === null) return { status: 'skipped', advice: null, latencyMs };
    const checked = validateAdvice(raw, facts);
    return checked.ok
      ? { status: 'ok', advice: checked.advice, latencyMs }
      : { status: 'bad_output', advice: null, latencyMs, detail: checked.error };
    // eslint-disable-next-line no-catch-all/no-catch-all -- any recommender failure is "no recommendation"; the approval flow never sees it
  } catch (err) {
    return {
      status: 'error',
      advice: null,
      latencyMs: Date.now() - started,
      detail: (err instanceof Error ? err.message : String(err)).slice(0, 200),
    };
  } finally {
    clearTimeout(timer);
  }
}
