# Model policy for each group

Each coworker uses up to four models. You can set each one for one group, and you can limit a group to open-weights models.

| Role | What it does | Install setting it falls back to |
|---|---|---|
| `main` | The agent itself (the doer) | `ANTHROPIC_MODEL`, `CODEX_MODEL`, `OPENCODE_MODEL` or `PI_MODEL` |
| `small` | Titles, subagents and light work | `ANTHROPIC_DEFAULT_HAIKU_MODEL` or `OPENCODE_SMALL_MODEL` |
| `router` | The intent router, once for each user message | `INTENT_ROUTER_OPENAI_MODEL` (default `openai/openai/gpt-6-luna`) |
| `critic` | The codex reviewer that `/codex-critique` and the critique gate call | `CODEX_MODEL` |

A Claude group uses one setting for its small model and its router.

An OpenCode group whose `main` model is `nvidia/zai-org/glm-5.3` or `nvidia/moonshotai/kimi-k3.1-pro` gets `nvidia/moonshotai/kimi-k3` as its fallback (`OPENCODE_FALLBACK_MODEL`). When the main model still returns a retryable error (a 429 at capacity, a 529 overload) after OpenCode's own retries, the turn moves to the fallback at once; the next turn starts on the main model again. OpenCode has no fallback setting of its own, so the runner makes the move.

## The install default

A group that names no provider and no weights of its own runs on the install default. By default it is OpenCode with open-weights models.

| `.env` setting | Effect |
|---|---|
| (none) | OpenCode, `weights=open` |
| `NANOCLAW_DEFAULT_WEIGHTS=any` | Claude, no open-weights rule |
| `NANOCLAW_DEFAULT_WEIGHTS=open` | OpenCode, `weights=open` |
| `DEFAULT_AGENT_PROVIDER=<provider>` | That provider. With `claude` and no `NANOCLAW_DEFAULT_WEIGHTS`, the weights are `any`, because Claude runs Claude models only |

`ncl groups config update --weights ""` sets a group back to the default weights; `--weights any` keeps a group off the open-weights rule whatever the default is. A group created on Claude (`--agent-provider claude`, a subagent of a Claude group) records `weights=any` when it is created.

The host logs the default and the groups that follow it at each start. It does not start when `NANOCLAW_DEFAULT_WEIGHTS` holds another value than `any` or `open`, and it logs an error when the default breaks the policy (for example `DEFAULT_AGENT_PROVIDER=claude` with `NANOCLAW_DEFAULT_WEIGHTS=open`).

Groups that existed before the open default keep what they ran on: the upgrade (migration 952) writes `provider=claude` into each group that named no provider, and `weights=any` into each group with no weights.

## Commands

```bash
# See the model of each role, and whether each one is open-weights
ncl groups config get --id <group-id>

# Set one role for one group ("" clears it back to the install setting)
ncl groups config update --id <group-id> --critic-model nvidia/moonshotai/kimi-k3

# Use open-weights models only
ncl groups update --id <group-id> --agent-provider opencode
ncl groups config update --id <group-id> --weights open
ncl groups restart --id <group-id>
```

`--weights open` gives each unset role an open default:

| Role | Default | Install setting that replaces it |
|---|---|---|
| `main` | `nvidia/zai-org/glm-5.3` | `NANOCLAW_OPEN_MODEL` |
| `small` | `nvidia/zai-org/glm-5.3-flash` | `NANOCLAW_OPEN_SMALL_MODEL` |
| `router` | `nvidia/zai-org/glm-5.3-flash` | `NANOCLAW_OPEN_ROUTER_MODEL` |
| `critic` | `nvidia/moonshotai/kimi-k3` | `NANOCLAW_OPEN_CRITIC_MODEL` |

## Rules

- A model is open-weights when its id starts with an open family prefix, for example `nvidia/zai-org/`. Set `NANOCLAW_OPEN_WEIGHTS_PREFIXES` (comma-separated) to change the list. A model that matches no prefix counts as closed.
- A group with `--weights open` must resolve each role to an open-weights model. The command refuses a closed model, and the host does not start such a group. The error names each closed role.
- A Claude group cannot use `--weights open`, because its SDK and its router call Claude models. Switch it to OpenCode first. For the same reason, `ncl groups update --agent-provider claude` is refused for a group under `weights=open`; set `--weights any` first.
- OpenCode needs its provider prefix on model ids (`openai/nvidia/moonshotai/kimi-k3`). The policy adds the prefix to a bare id.
- The host passes the install's Claude settings from `.env` to every container. In a `--weights open` group, the policy replaces each Claude Code model setting with an open model, so a `claude` CLI that a skill starts there asks for an open model: `ANTHROPIC_MODEL`, `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL` and `CLAUDE_CODE_SUBAGENT_MODEL` get the `main` model, and `ANTHROPIC_DEFAULT_HAIKU_MODEL`, `ANTHROPIC_SMALL_FAST_MODEL` and `ANTHROPIC_FALLBACK_MODEL` get the `small` model (ids without OpenCode's prefix). `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` stops Claude Code's telemetry, error reports and update checks. Other groups keep the install's settings.
- Changes take effect at the next container start (`ncl groups restart`).

## Moving every coworker to open weights

`scripts/open-weights-plan.ts` prints the plan that moves every group of one install to open-weights models. It reads; it changes nothing. Run it from the install's root, so it reads that install's `.env` and database:

```bash
pnpm exec tsx scripts/open-weights-plan.ts
```

For each group the plan:

- switches a Claude group to OpenCode, which runs open models and Claude models through the gateway. Codex, OpenCode and Pi groups keep their provider;
- sets `--weights open`;
- clears a role whose own model is closed, so the open default applies;
- keeps a role that already runs an open model. `--weights open` alone would replace a model that comes from the install setting (for example Kimi through `CODEX_MODEL`) with the open default, so the plan sets the role to its current model;
- names an active session that pins another provider as a blocker. The pin outranks the group, so that session would not start after the move;
- rebuilds the image of a group that pins one this install derived for it (`<image base>:<group id>`, built when the group installed packages). That image can predate the new provider's runtime: an image built before OpenCode has no `opencode` binary, and the container fails at start with `Executable not found in $PATH: "opencode"`. The restart of such a group carries `--rebuild`. A pin on any other image blocks a provider change, because nothing here builds it.

It prints the `ncl` commands for each group, ending with `ncl groups restart`.
