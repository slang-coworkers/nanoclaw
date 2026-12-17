import fs from 'fs';
import path from 'path';

import { describe, expect, it } from 'vitest';

import {
  MODEL_POLICY_ENV_KEYS,
  containerJsonModel,
  creationWeights,
  installDefaultProvider,
  installDefaultWeights,
  isOpenWeightsModel,
  openWeightsModelGlobs,
  isOpenWeightsRole,
  decisionModel,
  decisionsUrl,
  modelPolicyEnv,
  modelPolicyViolations,
  parseModelWeights,
  resolveGroupModels,
  openCodeFallbackModel,
} from './model-policy.js';

// The NVIDIA install shape the fork runs (lego, prod): every role names an
// NVIDIA id; OpenCode ids carry the OpenCode provider prefix.
const ENV = {
  ANTHROPIC_MODEL: 'aws/anthropic/bedrock-claude-opus-5-5',
  ANTHROPIC_DEFAULT_HAIKU_MODEL: 'aws/anthropic/bedrock-claude-haiku-5-5',
  CODEX_MODEL: 'openai/openai/gpt-6.1-sol',
  OPENCODE_PROVIDER: 'openai',
  OPENCODE_MODEL: 'openai/aws/anthropic/bedrock-claude-opus-5-5',
  OPENCODE_SMALL_MODEL: 'openai/openai/openai/gpt-6-luna',
  PI_MODEL: 'aws/anthropic/bedrock-claude-sonnet-5-5',
};
// A group without the open-weights rule. An empty `weights` column follows the install default,
// which is open unless the install says otherwise, so a test of "no rule" names `any`.
const ANY = { weights: 'any' } as const;

describe('open-weights classification', () => {
  it('counts the open families as open and everything else as closed', () => {
    expect(isOpenWeightsModel('nvidia/zai-org/glm-5.3', ENV)).toBe(true);
    expect(isOpenWeightsModel('nvidia/moonshotai/kimi-k3', ENV)).toBe(true);
    expect(isOpenWeightsModel('nvidia/deepseek-ai/deepseek-v4.1-flash-1017', ENV)).toBe(true);
    expect(isOpenWeightsModel('openai/openai/gpt-6-luna', ENV)).toBe(false);
    expect(isOpenWeightsModel('aws/anthropic/bedrock-claude-opus-5-5', ENV)).toBe(false);
    // An unknown model must not pass an open-only rule.
    expect(isOpenWeightsModel('nvidia/new-vendor/model-x', ENV)).toBe(false);
  });

  it('takes the install list when one is set', () => {
    expect(
      isOpenWeightsModel('nvidia/new-vendor/model-x', { NANOCLAW_OPEN_WEIGHTS_PREFIXES: 'nvidia/new-vendor/' }),
    ).toBe(true);
  });

  it('accepts only "any" and "open" as weights, and reads an empty value as the install default', () => {
    expect(parseModelWeights('any', ENV)).toBe('any');
    expect(parseModelWeights('open', ENV)).toBe('open');
    expect(parseModelWeights(null, ENV)).toBe('open');
    expect(parseModelWeights('', { NANOCLAW_DEFAULT_WEIGHTS: 'any' })).toBe('any');
    expect(() => parseModelWeights('closed')).toThrow('weights must be');
  });
});

describe('a group under weights=any keeps what each provider used before', () => {
  it('claude: the SDK model, and Haiku for the small model and the router', () => {
    expect(resolveGroupModels('claude', ANY, ENV)).toEqual({
      provider: 'claude',
      weights: 'any',
      main: ENV.ANTHROPIC_MODEL,
      small: ENV.ANTHROPIC_DEFAULT_HAIKU_MODEL,
      router: ENV.ANTHROPIC_DEFAULT_HAIKU_MODEL,
      critic: ENV.CODEX_MODEL,
    });
  });

  it('opencode: its own settings, the luna router, and the install critic', () => {
    expect(resolveGroupModels('opencode', ANY, ENV)).toEqual({
      provider: 'opencode',
      weights: 'any',
      main: ENV.OPENCODE_MODEL,
      small: ENV.OPENCODE_SMALL_MODEL,
      router: 'openai/openai/gpt-6-luna',
      critic: ENV.CODEX_MODEL,
    });
  });

  it('codex ignores NANOCLAW_DEFAULT_MODEL, as its runner always did', () => {
    expect(resolveGroupModels('codex', ANY, { ...ENV, NANOCLAW_DEFAULT_MODEL: 'claude-x' }).main).toBe(ENV.CODEX_MODEL);
  });
});

describe('the install default', () => {
  it('is OpenCode with open weights when the install sets nothing', () => {
    expect(installDefaultWeights(ENV)).toBe('open');
    expect(installDefaultProvider(ENV)).toBe('opencode');
    // A group that names nothing runs the open defaults, and the policy lets it start.
    const r = resolveGroupModels(installDefaultProvider(ENV), {}, ENV);
    expect(r).toMatchObject({ provider: 'opencode', weights: 'open', main: 'openai/nvidia/zai-org/glm-5.3' });
    expect(modelPolicyViolations(r, ENV)).toEqual([]);
  });

  it('is Claude without the rule when NANOCLAW_DEFAULT_WEIGHTS=any', () => {
    const env = { ...ENV, NANOCLAW_DEFAULT_WEIGHTS: 'any' };
    expect(installDefaultWeights(env)).toBe('any');
    expect(installDefaultProvider(env)).toBe('claude');
    expect(resolveGroupModels('claude', {}, env).weights).toBe('any');
  });

  it('keeps an install that chose Claude (DEFAULT_AGENT_PROVIDER=claude) off the open rule', () => {
    const env = { ...ENV, DEFAULT_AGENT_PROVIDER: 'claude' };
    expect(installDefaultProvider(env)).toBe('claude');
    expect(installDefaultWeights(env)).toBe('any');
    // An explicit setting wins, even when the pair breaks the policy (the startup check reports it).
    expect(installDefaultWeights({ ...env, NANOCLAW_DEFAULT_WEIGHTS: 'open' })).toBe('open');
    // Another chosen provider keeps the open default.
    expect(installDefaultWeights({ ...ENV, DEFAULT_AGENT_PROVIDER: 'codex' })).toBe('open');
    expect(installDefaultProvider({ ...ENV, DEFAULT_AGENT_PROVIDER: 'Codex' })).toBe('codex');
  });

  it('refuses a weights setting other than any or open', () => {
    expect(() => installDefaultWeights({ NANOCLAW_DEFAULT_WEIGHTS: 'closed' })).toThrow(
      'NANOCLAW_DEFAULT_WEIGHTS must be "any" or "open", not "closed"',
    );
  });

  it('gives a group created on Claude weights=any, and leaves other new groups on the default', () => {
    expect(creationWeights('claude')).toBe('any');
    expect(creationWeights('Claude')).toBe('any');
    expect(creationWeights('opencode')).toBeNull();
    expect(creationWeights(null)).toBeNull();
  });
});

describe('a group setting', () => {
  it('wins for the codex doer, which used to ignore --model', () => {
    expect(resolveGroupModels('codex', { model: 'nvidia/moonshotai/kimi-k3' }, ENV).main).toBe(
      'nvidia/moonshotai/kimi-k3',
    );
  });

  it('wins over PI_MODEL for pi, which used to read the env first', () => {
    expect(resolveGroupModels('pi', { model: 'nvidia/zai-org/glm-5.3' }, ENV).main).toBe('nvidia/zai-org/glm-5.3');
  });

  it('gets the OpenCode provider prefix when it is a bare endpoint id', () => {
    const r = resolveGroupModels(
      'opencode',
      { model: 'nvidia/zai-org/glm-5.3', small_model: 'openai/nvidia/zai-org/glm-5.3-flash' },
      ENV,
    );
    expect(r.main).toBe('openai/nvidia/zai-org/glm-5.3');
    expect(r.small).toBe('openai/nvidia/zai-org/glm-5.3-flash');
  });

  it('sets the critic for one group only', () => {
    expect(resolveGroupModels('claude', { critic_model: 'nvidia/moonshotai/kimi-k3' }, ENV).critic).toBe(
      'nvidia/moonshotai/kimi-k3',
    );
  });
});

describe('weights=open', () => {
  it('gives an OpenCode group the open defaults: GLM 5.3 for main, Kimi K3 for critic, GLM flash for small and router', () => {
    const r = resolveGroupModels('opencode', { weights: 'open' }, ENV);
    expect(r).toEqual({
      provider: 'opencode',
      weights: 'open',
      main: 'openai/nvidia/zai-org/glm-5.3',
      small: 'openai/nvidia/zai-org/glm-5.3-flash',
      router: 'nvidia/zai-org/glm-5.3-flash',
      critic: 'nvidia/moonshotai/kimi-k3',
    });
    expect(modelPolicyViolations(r, ENV)).toEqual([]);
    expect(isOpenWeightsRole(r, 'main', ENV)).toBe(true);
  });

  it('takes the install open defaults when they are set', () => {
    const env = { ...ENV, NANOCLAW_OPEN_ROUTER_MODEL: 'nvidia/deepseek-ai/deepseek-v4.1-flash-1017' };
    expect(resolveGroupModels('codex', { weights: 'open' }, env).router).toBe(
      'nvidia/deepseek-ai/deepseek-v4.1-flash-1017',
    );
  });

  it('names each role set to a closed model', () => {
    const r = resolveGroupModels('opencode', { weights: 'open', critic_model: 'openai/openai/gpt-6.1-sol' }, ENV);
    expect(modelPolicyViolations(r, ENV)).toEqual([
      'critic model openai/openai/gpt-6.1-sol is not an open-weights model',
    ]);
  });

  it('refuses a Claude group, whose SDK and router call Claude models', () => {
    const problems = modelPolicyViolations(resolveGroupModels('claude', { weights: 'open' }, ENV), ENV);
    expect(problems).toHaveLength(1);
    expect(problems[0]).toContain('--agent-provider opencode');
  });

  it('keeps an install-wide NANOCLAW_DEFAULT_MODEL out of the container.json of an open group', () => {
    const env = { ...ENV, NANOCLAW_DEFAULT_MODEL: 'aws/anthropic/bedrock-claude-opus-5-5' };
    expect(containerJsonModel('opencode', { weights: 'open' }, env.NANOCLAW_DEFAULT_MODEL, env)).toBe(
      'openai/nvidia/zai-org/glm-5.3',
    );
    // A Claude group keeps the value it had before the policy.
    expect(containerJsonModel('claude', {}, 'claude-default', env)).toBe('claude-default');
  });
});

describe('container env', () => {
  it('writes the variables each provider reads', () => {
    expect(modelPolicyEnv(resolveGroupModels('opencode', { weights: 'open' }, ENV), ENV)).toEqual({
      NANOCLAW_MODEL_WEIGHTS: 'open',
      NANOCLAW_DECISION_MODEL: 'nvidia/nemotron-deciffusion/nemotron-deciffusion-8b',
      NANOCLAW_DECISIONS_URL: 'https://inference-api.nvidia.com/v1/systemone',
      NANOCLAW_CRITIC_MODEL: 'nvidia/moonshotai/kimi-k3',
      INTENT_ROUTER_OPENAI_MODEL: 'nvidia/zai-org/glm-5.3-flash',
      OPENCODE_MODEL: 'openai/nvidia/zai-org/glm-5.3',
      OPENCODE_SMALL_MODEL: 'openai/nvidia/zai-org/glm-5.3-flash',
      OPENCODE_FALLBACK_MODEL: 'openai/nvidia/moonshotai/kimi-k3',
      CODEX_MODEL: 'nvidia/moonshotai/kimi-k3',
      ANTHROPIC_MODEL: 'nvidia/zai-org/glm-5.3',
      ANTHROPIC_DEFAULT_OPUS_MODEL: 'nvidia/zai-org/glm-5.3',
      ANTHROPIC_DEFAULT_SONNET_MODEL: 'nvidia/zai-org/glm-5.3',
      ANTHROPIC_DEFAULT_HAIKU_MODEL: 'nvidia/zai-org/glm-5.3-flash',
      ANTHROPIC_SMALL_FAST_MODEL: 'nvidia/zai-org/glm-5.3-flash',
      CLAUDE_CODE_SUBAGENT_MODEL: 'nvidia/zai-org/glm-5.3',
      ANTHROPIC_FALLBACK_MODEL: 'nvidia/zai-org/glm-5.3-flash',
      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1',
    });
    expect(modelPolicyEnv(resolveGroupModels('codex', { ...ANY, model: 'nvidia/moonshotai/kimi-k3' }, ENV))).toEqual({
      NANOCLAW_MODEL_WEIGHTS: 'any',
      NANOCLAW_DECISION_MODEL: 'openai/gpt-6-luna-decisions',
      NANOCLAW_DECISIONS_URL: 'https://openrouter.ai/api/v1/decisions',
      NANOCLAW_CRITIC_MODEL: ENV.CODEX_MODEL,
      INTENT_ROUTER_OPENAI_MODEL: 'openai/openai/gpt-6-luna',
      CODEX_MODEL: 'nvidia/moonshotai/kimi-k3',
    });
    expect(modelPolicyEnv(resolveGroupModels('claude', { ...ANY, small_model: 'aws/anthropic/x' }, ENV))).toEqual({
      NANOCLAW_MODEL_WEIGHTS: 'any',
      NANOCLAW_DECISION_MODEL: 'openai/gpt-6-luna-decisions',
      NANOCLAW_DECISIONS_URL: 'https://openrouter.ai/api/v1/decisions',
      NANOCLAW_CRITIC_MODEL: ENV.CODEX_MODEL,
      ANTHROPIC_DEFAULT_HAIKU_MODEL: 'aws/anthropic/x',
    });
  });

  it('gives an open-weights group an open-weights decision model, and lets the install replace each default', () => {
    expect(decisionModel('open', {})).toBe('nvidia/nemotron-deciffusion/nemotron-deciffusion-8b');
    expect(decisionModel('any', {})).toBe('openai/gpt-6-luna-decisions');
    expect(decisionModel('open', { NANOCLAW_OPEN_DECISION_MODEL: 'cloudflare/clef' })).toBe('cloudflare/clef');
    expect(decisionModel('any', { NANOCLAW_CLOSED_DECISION_MODEL: ' x/y ' })).toBe('x/y');
  });

  it('sends each decision model to its own endpoint, and lets the install replace each default', () => {
    expect(decisionsUrl('open', {})).toBe('https://inference-api.nvidia.com/v1/systemone');
    expect(decisionsUrl('any', {})).toBe('https://openrouter.ai/api/v1/decisions');
    expect(decisionsUrl('open', { NANOCLAW_OPEN_DECISIONS_URL: ' https://example.test/d ' })).toBe(
      'https://example.test/d',
    );
    expect(decisionsUrl('any', { NANOCLAW_CLOSED_DECISIONS_URL: 'https://example.test/c' })).toBe(
      'https://example.test/c',
    );
    // An open-only gateway rule refuses any model off the open-weights list, so the open decision model must be on it.
    expect(isOpenWeightsModel(decisionModel('open', {}), {})).toBe(true);
    expect(isOpenWeightsModel(decisionModel('any', {}), {})).toBe(false);
  });

  it('points every Claude Code model variable of an open-weights group at its open models', () => {
    // Consider a skill that starts the `claude` CLI inside an open-weights group: the host forwards
    // the install's Claude settings into every container, so without these overrides the CLI would
    // ask for a closed model first, and fall back to another closed one.
    const claudeKeys = [
      'ANTHROPIC_MODEL',
      'ANTHROPIC_DEFAULT_OPUS_MODEL',
      'ANTHROPIC_DEFAULT_SONNET_MODEL',
      'ANTHROPIC_DEFAULT_HAIKU_MODEL',
      'ANTHROPIC_SMALL_FAST_MODEL',
      'CLAUDE_CODE_SUBAGENT_MODEL',
      'ANTHROPIC_FALLBACK_MODEL',
    ];
    for (const provider of ['opencode', 'codex', 'pi']) {
      const env = modelPolicyEnv(resolveGroupModels(provider, { weights: 'open' }, ENV), ENV);
      for (const key of claudeKeys) {
        expect(isOpenWeightsModel(env[key], ENV), `${provider} ${key}=${env[key]}`).toBe(true);
      }
      expect(env.ANTHROPIC_FALLBACK_MODEL).not.toBe(env.ANTHROPIC_MODEL);
      expect(env.CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC).toBe('1');
    }
    // A group's own open models win over the open defaults, without OpenCode's provider prefix.
    const own = modelPolicyEnv(
      resolveGroupModels(
        'opencode',
        { weights: 'open', model: 'nvidia/moonshotai/kimi-k3', small_model: 'nvidia/qwen/qwen4-small' },
        ENV,
      ),
      ENV,
    );
    expect(own.ANTHROPIC_MODEL).toBe('nvidia/moonshotai/kimi-k3');
    expect(own.ANTHROPIC_DEFAULT_HAIKU_MODEL).toBe('nvidia/qwen/qwen4-small');
    // Closed groups keep the install's Claude settings: the policy writes none of them, except the
    // Claude provider's own small model.
    for (const provider of ['opencode', 'codex', 'pi', 'claude']) {
      const env = modelPolicyEnv(resolveGroupModels(provider, ANY, ENV), ENV);
      for (const key of [
        ...claudeKeys.filter((k) => k !== 'ANTHROPIC_DEFAULT_HAIKU_MODEL'),
        'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC',
      ]) {
        expect(env[key], `${provider} ${key}`).toBeUndefined();
      }
    }
    expect(modelPolicyEnv(resolveGroupModels('opencode', ANY, ENV), ENV).ANTHROPIC_DEFAULT_HAIKU_MODEL).toBeUndefined();
  });

  it('keeps the closed Codex default away from an open-weights group, and leaves a closed group alone', () => {
    const open = modelPolicyEnv(resolveGroupModels('opencode', { weights: 'open' }, ENV));
    expect(open.CODEX_MODEL).toBe('nvidia/moonshotai/kimi-k3');
    expect(isOpenWeightsModel(open.CODEX_MODEL, ENV)).toBe(true);
    // The same install's closed groups keep the install's own Codex model.
    expect(modelPolicyEnv(resolveGroupModels('opencode', ANY, ENV)).CODEX_MODEL).toBeUndefined();
    expect(modelPolicyEnv(resolveGroupModels('claude', ANY, ENV)).CODEX_MODEL).toBeUndefined();
  });
});

describe('openWeightsModelGlobs', () => {
  const globMatch = (glob: string, id: string) =>
    new RegExp(
      `^${glob
        .split('*')
        .map((p) => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&'))
        .join('.*')}$`,
    ).test(id);
  const allowed = (id: string, env = {}) => openWeightsModelGlobs(env).some((g) => globMatch(g, id));

  it('lets through exactly the models isOpenWeightsModel accepts, with or without the openai alias', () => {
    for (const id of ['nvidia/zai-org/glm-5.3', 'nvidia/moonshotai/kimi-k3', 'openai/nvidia/zai-org/glm-5.3']) {
      expect(allowed(id)).toBe(true);
    }
    for (const id of ['aws/anthropic/bedrock-claude-opus-5-5', 'openai/openai/gpt-6-luna', 'nvidia/unknown/x', '']) {
      expect(allowed(id)).toBe(false);
    }
  });

  it('refuses a prefix with a wildcard, because isOpenWeightsModel reads prefixes literally', () => {
    expect(() => openWeightsModelGlobs({ NANOCLAW_OPEN_WEIGHTS_PREFIXES: 'nvidia/*' })).toThrow(
      /must not contain "\*"/,
    );
  });

  it('follows the install list of open families', () => {
    const env = { NANOCLAW_OPEN_WEIGHTS_PREFIXES: 'nvidia/acme/' };
    expect(openWeightsModelGlobs(env)).toEqual(['nvidia/acme/*', 'openai/nvidia/acme/*']);
    expect(allowed('nvidia/zai-org/glm-5.3', env)).toBe(false);
  });
});

describe('MODEL_POLICY_ENV_KEYS', () => {
  it('names every install setting the policy reads, and nothing else', () => {
    const source = fs.readFileSync(path.join(process.cwd(), 'src', 'model-policy.ts'), 'utf8');
    // Reads are `env.KEY` (not an assignment) and the OPEN_DEFAULTS `env: 'KEY'` entries.
    const reads = new Set([
      ...[...source.matchAll(/env\.([A-Z][A-Z0-9_]*)\b(?!\s*=[^=])/g)].map((m) => m[1]),
      ...[...source.matchAll(/env: '([A-Z][A-Z0-9_]*)'/g)].map((m) => m[1]),
    ]);
    expect([...reads].sort()).toEqual([...MODEL_POLICY_ENV_KEYS].sort());
  });
});

describe('openCodeFallbackModel', () => {
  it('maps Kimi K3.1 Pro to Kimi K3 and keeps the provider prefix', () => {
    expect(openCodeFallbackModel('openai/nvidia/moonshotai/kimi-k3.1-pro')).toBe('openai/nvidia/moonshotai/kimi-k3');
    expect(openCodeFallbackModel('nvidia/moonshotai/kimi-k3.1-pro')).toBe('nvidia/moonshotai/kimi-k3');
  });
  it('maps GLM 5.3 to Kimi K3', () => {
    expect(openCodeFallbackModel('openai/nvidia/zai-org/glm-5.3')).toBe('openai/nvidia/moonshotai/kimi-k3');
  });
  it('gives no fallback for a model without one', () => {
    expect(openCodeFallbackModel('openai/nvidia/zai-org/glm-5.3-flash')).toBeUndefined();
    expect(openCodeFallbackModel('openai/nvidia/moonshotai/kimi-k3')).toBeUndefined();
    expect(openCodeFallbackModel(undefined)).toBeUndefined();
  });
});
