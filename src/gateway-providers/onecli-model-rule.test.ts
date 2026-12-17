import { describe, expect, it } from 'vitest';

import {
  CLOSED_VENDOR_HOSTS,
  desiredOpenModelRules,
  ensureOpenModelRule,
  inferenceHostsOf,
  openModelRuleName,
} from './onecli-model-rule.js';

type Rule = Record<string, unknown> & { id: string; name: string; priority: number };

/**
 * A gateway with the v2 policy API: a draft list, a published list, ordering, and a publish
 * that copies the draft. `refuseBodyConditions` models a gateway older than onecli-cost v4.
 */
function policyGateway(
  opts: {
    agents?: string[];
    noPolicyApi?: boolean;
    refuseBodyConditions?: boolean;
    refuseQueryTarget?: boolean;
    publishIsIgnored?: boolean;
  } = {},
) {
  const agents = (opts.agents ?? ['g1']).map((identifier) => ({ id: `id-${identifier}`, identifier }));
  let draft: Rule[] = [];
  let published: Rule[] = [];
  let nextId = 1;
  const writes: string[] = [];
  const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  const renumber = () => draft.forEach((r, i) => (r.priority = i + 1));
  const fetchImpl = (async (url: string, init: RequestInit = {}) => {
    const { pathname, searchParams } = new URL(url);
    const method = init.method ?? 'GET';
    const body = init.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
    if (method !== 'GET') writes.push(`${method} ${pathname}`);
    if (pathname === '/v1/agents') return json(agents);
    if (opts.noPolicyApi) return json({ error: { message: 'Unrecognized request URL' } }, 404);
    if (pathname === '/v1/policy/rules' && method === 'GET') {
      const list = searchParams.get('status') === 'published' ? published : draft;
      return json(list.map((r) => structuredClone(r)));
    }
    if (pathname === '/v1/policy/rules' && method === 'POST') {
      if (opts.refuseBodyConditions) return json({ error: { message: 'invalid operator' } }, 422);
      const conditions = (body.conditions ?? []) as Array<{ target?: string }>;
      if (opts.refuseQueryTarget && conditions.some((c) => c.target === 'query')) {
        return json({ error: { message: 'invalid target' } }, 422);
      }
      draft.push({ ...structuredClone(body), id: `r${nextId++}`, priority: 0, isDefault: false } as unknown as Rule);
      renumber();
      return json({ id: draft[draft.length - 1]!.id }, 201);
    }
    const one = pathname.match(/^\/v1\/policy\/rules\/([^/]+)$/);
    if (one && method === 'PATCH') {
      const rule = draft.find((r) => r.id === one[1]);
      if (!rule) return json({}, 404);
      Object.assign(rule, structuredClone(body));
      return json(rule);
    }
    if (one && method === 'DELETE') {
      if (!draft.some((r) => r.id === one[1])) return json({}, 404);
      draft = draft.filter((r) => r.id !== one[1]);
      renumber();
      return json({});
    }
    if (pathname === '/v1/policy/rules/order' && method === 'PUT') {
      const ids = body.orderedIds as string[];
      draft = ids.map((id) => draft.find((r) => r.id === id)!);
      renumber();
      return json(draft);
    }
    if (pathname === '/v1/policy/publish' && method === 'POST') {
      if (!opts.publishIsIgnored) published = structuredClone(draft);
      return json({ generation: 1, ruleCount: published.length });
    }
    return json({}, 404);
  }) as unknown as typeof fetch;
  return {
    fetchImpl,
    writes,
    draft: () => draft,
    published: () => published,
    seed: (rule: Partial<Rule>) => {
      draft.push({ id: `r${nextId++}`, name: 'other', priority: 0, isDefault: false, ...rule } as Rule);
      renumber();
    },
    dropPublished: () => (published = []),
  };
}

const HOSTS = ['inference-api.nvidia.com'];
const GLOBS = ['nvidia/zai-org/*', 'openai/nvidia/zai-org/*'];
const ruleNames = (identifier: string) => [
  openModelRuleName(identifier),
  `${openModelRuleName(identifier)} routes`,
  `${openModelRuleName(identifier)} query`,
  `${openModelRuleName(identifier)} closed hosts`,
];
const RULE_COUNT = ruleNames('g1').length;
const options = (g: ReturnType<typeof policyGateway>) => ({ baseUrl: 'http://gw', fetchImpl: g.fetchImpl });

describe('open-models-only rule', () => {
  it('names the rules after the OneCLI agent and lists the open models as one string', () => {
    const rules = desiredOpenModelRules('g1', 'id-g1', ['b.example', 'a.example'], GLOBS);
    const [body, routes, query] = rules;
    expect(rules.map((r) => r.name)).toEqual(ruleNames('g1'));
    for (const rule of rules) {
      expect(rule.action).toBe('block');
      expect(rule.identities).toEqual([{ type: 'agent', id: 'id-g1' }]);
    }
    expect(body!.targets.map((t) => `${t.method} ${t.hostPattern}`)).toEqual([
      'POST a.example',
      'PUT a.example',
      'PATCH a.example',
      'POST b.example',
      'PUT b.example',
      'PATCH b.example',
    ]);
    expect(body!.conditions).toEqual([
      { target: 'body', key: 'model', operator: 'not_in', value: 'nvidia/zai-org/*,openai/nvidia/zai-org/*' },
    ]);
    // The routes rule has no condition: it refuses the URL-model routes outright, for every method.
    expect(routes!.conditions).toEqual([]);
    expect(new Set(routes!.targets.map((t) => t.pathPattern))).toEqual(new Set(['/model/*', '/llm/*']));
    expect(routes!.targets.every((t) => t.method === undefined)).toBe(true);
    // The query rule refuses a model named in the URL that is not open, on every route and method.
    expect(query!.targets).toEqual([
      { kind: 'network', hostPattern: 'a.example' },
      { kind: 'network', hostPattern: 'b.example' },
    ]);
    expect(query!.conditions).toEqual([
      { target: 'query', key: 'model', operator: 'not_in', value: 'nvidia/zai-org/*,openai/nvidia/zai-org/*' },
    ]);
  });

  it('refuses every method and path on the closed-vendor hosts, whatever the inference hosts are', () => {
    for (const hosts of [['inference-api.nvidia.com'], ['a.example', 'b.example']]) {
      const closedHosts = desiredOpenModelRules('g1', 'id-g1', hosts, GLOBS)[3]!;
      expect(closedHosts.name).toBe(`${openModelRuleName('g1')} closed hosts`);
      expect(closedHosts).toMatchObject({ action: 'block', identities: [{ type: 'agent', id: 'id-g1' }] });
      // No method, no path and no condition: the rule holds for any request to these hosts.
      expect(closedHosts.targets).toEqual(CLOSED_VENDOR_HOSTS.map((hostPattern) => ({ kind: 'network', hostPattern })));
      expect(closedHosts.conditions).toEqual([]);
    }
  });

  it('names each vendor domain bare and with `*.`, because the gateway `*.` does not meet the bare domain', () => {
    for (const domain of ['anthropic.com', 'claude.ai', 'claude.com', 'openai.com', 'chatgpt.com']) {
      expect(CLOSED_VENDOR_HOSTS).toContain(domain);
      expect(CLOSED_VENDOR_HOSTS).toContain(`*.${domain}`);
    }
    // The API hosts are also named exactly, the one form every gateway version matches.
    expect(CLOSED_VENDOR_HOSTS).toContain('api.anthropic.com');
    expect(CLOSED_VENDOR_HOSTS).toContain('api.openai.com');
    expect(new Set(CLOSED_VENDOR_HOSTS).size).toBe(CLOSED_VENDOR_HOSTS.length);
  });

  it('adds the closed-hosts rule to an install that has the three older rules, ahead of other rules', async () => {
    const g = policyGateway();
    g.seed({ name: 'allow-inference', action: 'allow' });
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    // An install from before the closed-hosts rule: the other three rules lead, the allow rule follows.
    const closedHosts = `${openModelRuleName('g1')} closed hosts`;
    for (const rules of [g.draft(), g.published()])
      rules.splice(
        rules.findIndex((r) => r.name === closedHosts),
        1,
      );
    g.writes.length = 0;
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    // The new rule lands after the allow rule, so it is moved up before the publish.
    expect(g.writes).toEqual(['POST /v1/policy/rules', 'PUT /v1/policy/rules/order', 'POST /v1/policy/publish']);
    expect(g.published().map((r) => r.name)).toEqual([...ruleNames('g1'), 'allow-inference']);
  });

  it('installs the rule for the agent and publishes it', async () => {
    const g = policyGateway();
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.published().map((r) => r.name)).toEqual(ruleNames('g1'));
    expect(g.published()[0]).toMatchObject({ action: 'block', enabled: true });
    expect(g.writes).toEqual([...ruleNames('g1').map(() => 'POST /v1/policy/rules'), 'POST /v1/policy/publish']);
  });

  it('changes nothing when the published rule is already right', async () => {
    const g = policyGateway();
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    g.writes.length = 0;
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('unchanged');
    expect(g.writes).toEqual([]);
  });

  it('repairs a rule someone edited and publishes the repair', async () => {
    const g = policyGateway();
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    g.draft()[0]!.enabled = false;
    g.draft()[0]!.conditions = [{ target: 'body', key: 'model', operator: 'not_in', value: '*' }];
    g.writes.length = 0;
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.writes).toEqual(['PATCH /v1/policy/rules/r1', 'POST /v1/policy/publish']);
    expect(g.published()[0]).toMatchObject({ enabled: true });
    expect((g.published()[0]!.conditions as Array<{ value: string }>)[0]!.value).toBe(GLOBS.join(','));
  });

  it('publishes again when the draft is right but the live rule is missing', async () => {
    const g = policyGateway();
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    g.dropPublished();
    g.writes.length = 0;
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.writes).toEqual(['POST /v1/policy/publish']);
    expect(g.published()).toHaveLength(RULE_COUNT);
  });

  it('puts the rule before an allow rule for the same host, because the first match wins', async () => {
    const g = policyGateway();
    g.seed({ name: 'allow-inference', action: 'allow' });
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    expect(g.published().map((r) => r.name)).toEqual([...ruleNames('g1'), 'allow-inference']);
    // A later change that puts another rule first is put right at the next check.
    const moveLast = (rules: Rule[]) => {
      rules.push(rules.shift()!);
      rules.forEach((r, i) => (r.priority = i + 1));
    };
    moveLast(g.draft());
    moveLast(g.published());
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.published().map((r) => r.name)[RULE_COUNT]).toBe('allow-inference');
    expect(
      g
        .published()
        .slice(0, RULE_COUNT)
        .map((r) => r.name)
        .sort(),
    ).toEqual(ruleNames('g1').sort());
  });

  it('keeps one rule per agent, and the rules of several agents do not move each other', async () => {
    const g = policyGateway({ agents: ['g1', 'g2'] });
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    await ensureOpenModelRule('g2', HOSTS, GLOBS, options(g));
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('unchanged');
    expect(g.published().map((r) => r.name)).toEqual([...ruleNames('g1'), ...ruleNames('g2')]);
  });

  it('deletes the rules a deleted agent left, because a rule without identities holds for every agent', async () => {
    const g = policyGateway();
    for (const name of ruleNames('gone')) g.seed({ name, action: 'block', identities: [] });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.published().map((r) => r.name)).toEqual(ruleNames('g1'));
    expect(g.writes.filter((w) => w.startsWith('DELETE '))).toHaveLength(RULE_COUNT);
  });

  it('publishes again when a left-over rule is live but no longer in the draft', async () => {
    const g = policyGateway();
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    g.seed({ name: openModelRuleName('gone'), action: 'block', identities: [] });
    await g.fetchImpl('http://gw/v1/policy/publish', { method: 'POST' });
    const left = g.draft().find((r) => r.name === openModelRuleName('gone'))!;
    await g.fetchImpl(`http://gw/v1/policy/rules/${left.id}`, { method: 'DELETE' });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('installed');
    expect(g.published().map((r) => r.name)).toEqual(ruleNames('g1'));
  });

  it('keeps a rule whose agent exists or that still names an identity', async () => {
    const g = policyGateway({ agents: ['g1', 'g2'] });
    g.seed({ name: openModelRuleName('g2'), action: 'block', identities: [] });
    g.seed({ name: openModelRuleName('elsewhere'), action: 'block', identities: [{ type: 'agent', id: 'id-x' }] });
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    expect(g.published().map((r) => r.name)).toEqual(
      expect.arrayContaining([openModelRuleName('g2'), openModelRuleName('elsewhere')]),
    );
    expect(g.writes.filter((w) => w.startsWith('DELETE '))).toEqual([]);
  });

  it('does not count an allow rule as ours because of its name', async () => {
    const g = policyGateway();
    g.seed({ name: `${openModelRuleName('g1')} (copy)`, action: 'allow' });
    await ensureOpenModelRule('g1', HOSTS, GLOBS, options(g));
    expect(g.published()[RULE_COUNT]).toMatchObject({ action: 'allow' });
    expect(
      g
        .published()
        .slice(0, RULE_COUNT)
        .map((r) => r.action),
    ).toEqual(ruleNames('g1').map(() => 'block'));
  });

  it('fails when the live rules do not match after the publish', async () => {
    const g = policyGateway({ publishIsIgnored: true });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).rejects.toThrow(
      /do not match.*after the publish/,
    );
  });

  it('reports a gateway without the policy API instead of failing', async () => {
    const g = policyGateway({ noPolicyApi: true });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).resolves.toBe('unsupported');
  });

  it('fails when the gateway refuses the rule, and says it may be too old', async () => {
    const g = policyGateway({ refuseBodyConditions: true });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).rejects.toThrow(/422.*older than onecli-cost v5/);
  });

  it('fails when the gateway has no query target, which needs onecli-cost v5', async () => {
    const g = policyGateway({ refuseQueryTarget: true });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).rejects.toThrow(/422.*older than onecli-cost v5/);
    expect(g.writes).not.toContain('POST /v1/policy/publish');
  });

  it('fails for an agent the gateway does not know', async () => {
    const g = policyGateway({ agents: [] });
    await expect(ensureOpenModelRule('g1', HOSTS, GLOBS, options(g))).rejects.toThrow(/OneCLI agent g1 not found/);
  });

  it('refuses to write a rule that names no host or no model', async () => {
    const g = policyGateway();
    await expect(ensureOpenModelRule('g1', [], GLOBS, options(g))).rejects.toThrow(/no inference host/);
    await expect(ensureOpenModelRule('g1', HOSTS, [], options(g))).rejects.toThrow(/no open-weights model/);
    expect(g.writes).toEqual([]);
  });
});

describe('inferenceHostsOf', () => {
  it('lists the host of each model base URL once', () => {
    expect(
      inferenceHostsOf({
        ANTHROPIC_BASE_URL: 'https://inference-api.nvidia.com',
        OPENCODE_BASE_URL: 'https://inference-api.nvidia.com/v1',
        CODEX_BASE_URL: 'https://other.example/v1',
      }),
    ).toEqual(['inference-api.nvidia.com', 'other.example']);
  });

  it('skips a URL that is unset, empty or not a URL', () => {
    expect(inferenceHostsOf({ ANTHROPIC_BASE_URL: '', OPENCODE_BASE_URL: 'not a url' })).toEqual([]);
  });
});
