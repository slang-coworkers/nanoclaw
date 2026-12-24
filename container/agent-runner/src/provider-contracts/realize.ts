import {
  type Capability,
  type ProviderRuntimeContract,
  type ResolvedRuntimeConfiguration,
  type RuntimeArchiveContinuationInput,
  type RuntimeCallbackEffects,
  type RuntimeConfigurationInputs,
} from './registry.js';
import { withMemoryBudget, type MemorySessionHookRegistration } from '../memory/session-hook.js';
import { getProviderRuntimeContract } from '../providers/provider-registry.js';
import type { AgentProvider, ProviderExchange } from '../providers/types.js';

/** The production clock handed to history callbacks; tests pass a fake. */
const REAL_CLOCK: RuntimeCallbackEffects = { now: () => Date.now() };

/**
 * The configuration inputs are one object per provider instance, created in
 * the factory from the construction options. The render path closes over that
 * object directly, so nothing is looked up while a file is being written.
 *
 * This map exists for exactly one caller: the memory-session-hook
 * registration, which reaches the seam after construction holding nothing but
 * the instance. That one cannot be a closure without changing what
 * `createProvider` returns, so it stays an explicit, single lookup.
 */
const providerInputs = new WeakMap<AgentProvider, Partial<RuntimeConfigurationInputs>>();

export function bindProviderRuntimeInputs(instance: AgentProvider, inputs: Partial<RuntimeConfigurationInputs>): void {
  providerInputs.set(instance, inputs);
}

/** The one way core reads a capability: call it with its input, or take the declared constant. */
function resolveCapability<I>(capability: Capability<I>, input: I, environment: NodeJS.ProcessEnv): unknown {
  return typeof capability === 'function' ? capability(input, environment) : capability.constant;
}

/**
 * Core resolves the contract's configuration capabilities and hands the
 * results to the provider — the provider never calls its own capabilities.
 * `memory` is not resolved here: its input is the memory session hook, which
 * core registers after construction (see registerProviderMemorySessionHook).
 */
export function resolveRuntimeConfiguration(
  contract: ProviderRuntimeContract,
  inputs: Partial<RuntimeConfigurationInputs>,
  environment: NodeJS.ProcessEnv = process.env,
): ResolvedRuntimeConfiguration {
  const { executionPolicy, inference, mcpServers, tone } = contract.configuration;
  return {
    executionPolicy: resolveCapability(executionPolicy, undefined, environment),
    inference: inference ? resolveCapability(inference, inputs.inference ?? {}, environment) : undefined,
    mcpServers: mcpServers ? resolveCapability(mcpServers, inputs.mcpServers ?? {}, environment) : undefined,
    ...(tone ? { tone: tone.toSettings(tone.default) } : {}),
  };
}

export function runProviderBeforeQuery(
  provider: string,
  inputs: Partial<RuntimeConfigurationInputs>,
  context: unknown = undefined,
): void {
  getProviderRuntimeContract(provider)?.lifecycle?.beforeQuery?.(inputs, context);
}

/**
 * Returns whether the provider has a native session-start mechanism. Upstream
 * discards the provider's answer; this fork needs it, because a provider
 * without one gets the memory section in its system prompt instead (see
 * `index.ts`), which is what keeps `container/CLAUDE.md`'s promise that memory
 * arrives in context true for every provider, not just Claude.
 */
export function registerProviderMemorySessionHook(
  providerName: string,
  provider: AgentProvider,
  hook: MemorySessionHookRegistration,
): boolean {
  const contract = getProviderRuntimeContract(providerName);
  hook = withMemoryBudget(hook, contract?.memoryBudgetChars);
  const inputs = providerInputs.get(provider) ?? {};
  inputs.memory = hook;
  providerInputs.set(provider, inputs);
  contract?.lifecycle?.memorySessionHookRegistration?.(hook);
  // The memory capability's input is the hook itself, so it is resolved here
  // — the one moment core has it — and handed to the provider alongside.
  const memoryCapability = contract?.configuration.memory;
  const memory = memoryCapability ? resolveCapability(memoryCapability, hook, process.env) : undefined;
  return provider.registerMemorySessionHook(hook, memory);
}

/** The active provider's newest trace, for `/upload-trace`. */
export function readProviderTrace(provider: string): string | null {
  return getProviderRuntimeContract(provider)?.history?.readTrace?.() ?? null;
}

/**
 * Ask `provider` to write the conversation behind its stored `continuation` as
 * a readable file, and return the file's path. Null when the provider declares
 * no archiver or has no readable transcript. Never throws.
 */
export function archiveProviderContinuation(provider: string, input: RuntimeArchiveContinuationInput): string | null {
  const archive = getProviderRuntimeContract(provider)?.history?.archiveContinuation;
  if (!archive) return null;
  try {
    return archive(input, REAL_CLOCK);
  } catch (error) {
    input.log(
      `Archiving the ${provider} conversation failed: ${error instanceof Error ? error.message : String(error)}`,
    );
    return null;
  }
}

export function runProviderAfterExchange(provider: string, exchange: ProviderExchange): string | null {
  return getProviderRuntimeContract(provider)?.history?.afterExchange?.({ exchange }, REAL_CLOCK) ?? null;
}
