---
name: khr-ops
license: MIT
description: 'Runs the khr host tools in one container, khr-ops, whose only way out is the khr gateway: a stdlib supervisor keeps khr-intake polling and runs the khr-supervise report (with the khr-shadow comparison in shadow mode) every hour. Two modes: shadow (stage A and B) and production (after cutover: production intake and a health report, never khr-shadow). It starts nothing unless every proxy points at the khr gateway, on an internal network. A host launcher builds the one docker run from a mode 0600 ops config: the agent image, one internal network, read-only root, no capabilities, and only the mounts the configs name. An operator component on the install host, never run by an agent.'
provides: []
---

# khr-ops

**This is a host-side operator component.** No coworker type lists it, and no agent runs it.

khr-intake, khr-shadow and the khr-supervise report used to run as host processes, which could reach any network the host can. khr-ops runs them in one container, attached only to an internal docker network (no route out) that the khr gateway is on, so the gateway is their only way out. Nothing in it writes to GitLab: intake and khr-shadow read with `GET` only, through their gateway identities.

| File | Role |
|---|---|
| `scripts/khr_ops.py` | Host launcher. Reads the ops config and the configs it names, checks every path, and runs (or prints) the `docker run` |
| `scripts/supervisor.py` | The container's main process: the intake loop and the periodic report, each with its own environment |
| `scripts/opsconfig.py` | The ops config, shared by both |
| `codex-requirements.toml` | An empty codex managed layer, mounted over the image's for the khr-shadow judge (shadow mode) |

## What runs

One long-running container. Inside it, under `--init`, the supervisor runs:

- **intake**: `khr-intake poll` with the active mode's intake config, for as long as the container lives. After an exit it is started again: after 10 s, doubling to 10 min; after a refusal (exit 2: config, state or staging anchor) after 10 min. The poll interval is intake's own `intervalSeconds`: **60 in stage A** (owner decision), 15 for production.
- **report**: every `reportEverySeconds` (3600; the first one `reportFirstDelaySeconds`, 300, after the start), `khr-supervise/scripts/nightly.py` with the active mode's report config. In shadow mode that run also runs `khr-shadow run` and, when the report config sets `shadowJudge`, the Codex judge as a codex subprocess in the same container. A run that is still going after `reportTimeoutSeconds` (default the period, at most 3000) is killed with its process group. A new run never starts while one is going.

The two are independent. A report run that fails, hangs or cannot start never stops, restarts or delays intake, and the other way round.

After each report run the supervisor kills whatever the run left behind: everything in the container except itself and intake. The judge runs codex in a session of its own, so a kill of the report's process group alone would miss it.

The supervisor writes `<opsDir>/run/status.json` (mode 0600) every 30 s: the intake child's state (`running`, `restarting`, `refused`, `stopped`), its restarts in the last 24 hours and the last report run. The report reads it as its service section (`serviceStatusFile`).

## Before anything starts

khr-ops starts nothing (no intake, no khr-shadow, no judge) unless every GitLab read and the judge go through the khr gateway. Before any loop, the supervisor checks the environment each child would get:

- intake's `HTTPS_PROXY` (from `KHR_INTAKE_PROXY`), and in shadow mode khr-shadow's, points exactly at `gateway.host:gateway.port`;
- in shadow mode, when the judge runs (`shadowJudge` in the report config and `judge.enabled` in khr-shadow's), `KHR_SHADOW_JUDGE_PROXY` points there too;
- no `NO_PROXY` sends the GitLab host around the proxy;
- `SSL_CERT_FILE`, the gateway CA (`caFile`), is a non-empty file;
- no config of the mode sets `directGitLab` (tests only);
- in shadow mode, khr-shadow's `judge.configOverrides` sets only model settings (`model`, `model_reasoning_effort`, `model_reasoning_summary`, `model_verbosity`) and the endpoint (`openai_base_url`), even with the judge off: anything else could give the judge a tool (see "Not covered").

If a check fails it logs `preflight-refused` with the reasons (never a proxy URL) and exits **3**. The unit does not restart on 3 (`RestartPreventExitStatus=3`): fix the env file or the config, then start it again. The launcher runs the same checks on the host before `docker run` (`check` shows the reasons). It also checks the network: it must be **internal**, and `gateway.host` must be the gateway container's name, one of its aliases or its address on it. So even a child that ignored its proxy could not reach GitLab. These refusals exit 3 too. A docker query that fails (the daemon or the gateway container not up yet) exits 2, and the unit retries.

khr-intake's `poll` and khr-shadow's `collect` and `run` have the same guard of their own, for runs by hand ("The gateway guard" in khr-intake's SKILL.md).

## Modes

| Mode | Runs | Never runs |
|---|---|---|
| `shadow` (stage A and B) | the shadow intake (its config and state), the hourly report with the khr-shadow comparison | anything of production |
| `production` (from CUTOVER.md C9) | the production intake (its own fresh state), the hourly health report | the shadow intake and khr-shadow |

The ops config names both modes' configs; `mode` picks one. Each mode mounts only its own state: the launcher refuses to start when a mount of the active mode is, contains or is inside an intake state, khr-shadow state or report directory of the other mode. So production mode cannot touch the shadow state, which stays as it is for a rollback, and shadow mode cannot touch production's. A production block that names a khr-shadow config, or a production report config that names one, is refused. Production mode needs the shadow block, so that check always runs.

**The switch is one config change and a restart** (CUTOVER.md C4 and C9): set `"mode": "production"`, then `systemctl --user restart khr-ops` when production intake may start. Rollback: set `"mode": "shadow"` and restart.

## Config

The ops config: JSON, outside the checkout, mode 0600. Unknown keys are refused. All values are examples.

```json
{
  "mode": "shadow",
  "image": "nanoclaw-agent-v2-<slug>:latest",
  "network": "<an internal docker network the khr gateway is on>",
  "gateway": {"container": "<khr gateway container>", "host": "<its name or alias on that network>", "port": 10255},
  "checkout": "/home/op/khr-install",
  "envFile": "/home/op/.config/khr-ops/ops.env",
  "caFile": "/home/op/khr-install/data/<gateway CA>.pem",
  "opsDir": "/home/op/.local/state/khr-ops",
  "shadow": {
    "intakeConfig": "/home/op/.config/khr-intake/config.json",
    "shadowConfig": "/home/op/.config/khr-shadow/config.json",
    "reportConfig": "/home/op/.config/khr-supervise/report.json"
  },
  "production": {
    "intakeConfig": "/home/op/.config/khr-intake/production.json",
    "reportConfig": "/home/op/.config/khr-supervise/production.json"
  },
  "envPassthrough": ["OPENAI_API_KEY"]
}
```

| Key | Meaning |
|---|---|
| `mode` | `shadow` or `production` |
| `name` | the container name, default `khr-ops`. A second instance (for example the stage B rehearsal intake) needs its own name, ops config and `opsDir` |
| `image` | the install's agent image (it has `python3`, `git` and the pinned `@openai/codex`). Never pulled (`--pull never`) |
| `network` | the one docker network: **internal** (`docker network inspect <network> --format '{{.Internal}}'` prints `true`), with the khr gateway attached. Not `host` or `none`. See "The network" |
| `gateway` | where the khr gateway's proxy is on that network: `container` (the gateway container), `host` (its container name, an alias or its IP there) and `port` (its proxy port **inside** the container, 10255 for OneCLI). Every proxy URL in the env file must point exactly at `host:port` |
| `checkout` | the install checkout. The skill scripts are mounted from it, read only |
| `envFile` | the proxy URLs, see "The env file" |
| `caFile` | the khr gateway's CA, mounted read only; `SSL_CERT_FILE` for intake and khr-shadow, also `CODEX_CA_CERTIFICATE` for the judge |
| `opsDir` | khr-ops' own directory: `run/` (the status file), `groups/` (the group anchor) and `docker/` (the launcher's private docker client config) |
| `shadow`, `production` | each mode's configs: `intakeConfig` and `reportConfig`, plus `shadowConfig` in shadow mode only |
| `reportEverySeconds`, `reportFirstDelaySeconds`, `reportTimeoutSeconds` | the report period (3600, at least 600), the delay of the first run (300) and the run time limit (the period, at most 3000) |
| `envPassthrough` | names in the env file passed to the shadow report run, for the judge (for example a placeholder `OPENAI_API_KEY`; the gateway injects the real key). Never a proxy, `PATH`-like, `LD_`, `PYTHON`, `GIT_`, `NODE_`, `DOCKER_` or `KHR_` name |
| `memory`, `pidsLimit`, `tmpSize` | `--memory` (and `--memory-swap`) `2g`, `--pids-limit` 256, the `/tmp` tmpfs `256m` |

The configs it names (intake, khr-shadow, report) are the same files as on the host. Every path is mounted at the same path inside the container, so they need no change and the host unit can still use them for a rollback. Their paths must be absolute, never `~` (inside the container `~` is the container's `HOME`). The report config of each mode must name that mode's intake (and shadow) config, `installRoot` equal to `checkout`, intake's `jobsDir`, and `serviceStatusFile` equal to `<opsDir>/run/status.json`; it cannot use `gatewayAuditCommand` (there is no gateway log inside khr-ops). khr-shadow's `judge.codex` must be a bare name (`codex`, the image's); `judge.container` is not used here.

A config file is a file mount: after you edit one, restart khr-ops.

### The env file

Mode 0600, owned by you, `KEY=value` lines. It is the container's `--env-file`, so no value is on the command line, in `ps` or in the launcher's output. Only these names are accepted; any other (also `HTTPS_PROXY` itself) is refused, by line number, never with its value:

| Name | Value | Who gets it |
|---|---|---|
| `KHR_INTAKE_PROXY` | the `khr-intake` gateway identity's proxy URL, **in-network form** | intake (as its only `HTTPS_PROXY`), and khr-shadow's GitLab reads in shadow mode |
| `KHR_SHADOW_JUDGE_PROXY` | the `khr-shadow-judge` identity's proxy URL, in-network form | the shadow report run, for the judge only (khr-shadow maps it to the judge's `HTTPS_PROXY`). Production ignores it |
| names in `envPassthrough` | for example `OPENAI_API_KEY=placeholder` | the shadow report run |

The supervisor builds each child's environment from these, never from the container's own environment. A proxy variable that docker put into the container (for example from `proxies` in the client's `~/.docker/config.json`) reaches no child. The launcher also runs the docker CLI with a private `DOCKER_CONFIG` holding only your `currentContext` (and a link to your `contexts`), so `proxies` and registry credentials never apply.

### Two contexts, two ports

A proxy URL is only right for the place it is used from. The identity part of the URL is the same in both; the address and port differ.

- **Inside khr-ops** (this env file): the gateway's **in-network** address and its **container** proxy port, exactly `gateway.host:gateway.port` from the ops config. `127.0.0.1` inside khr-ops is khr-ops itself.
- **On the host** (the host intake unit, kept for rollback): `127.0.0.1:<host port>`, the port the gateway publishes on the host. Never the container port on the host: another OneCLI gateway on the same host can own it (see khr-intake's SKILL.md).

Find them:

```bash
docker inspect <khr gateway container> --format '{{json .NetworkSettings.Networks}}'
# the network name (the "network" key), and the container's IPAddress and Aliases
docker port <khr gateway container>
# "<proxy port>/tcp -> 127.0.0.1:<host port>": the left side is the container port
```

### The network

The network must be **internal**: a normal bridge (docker's default `bridge` included) routes out, so a child that ignored its proxy would reach GitLab directly. The launcher refuses any other.

- If the khr install runs with egress lockdown (`NANOCLAW_EGRESS_LOCKDOWN=true`), its egress network (`NANOCLAW_EGRESS_NETWORK`, default `nanoclaw-egress`) is internal, with the gateway attached as `host.docker.internal`, and the host keeps it attached. Use it: `gateway.host` is `host.docker.internal`.
- Otherwise create one and attach the khr gateway:

  ```bash
  docker network create --internal khr-ops-egress
  docker network connect --alias khr-gateway khr-ops-egress <khr gateway container>
  ```

  `gateway.host` is then `khr-gateway`. A connection made by hand is lost when the gateway container is re-created; khr-ops then refuses to start (`check` says why) until you connect it again.

Never use a network that another install's gateway is on (on a host with production, its gateway has its own): the launcher checks that `gateway.host` names the khr gateway, not that no other gateway is there.

## The container

`python3 -I scripts/khr_ops.py --config <ops.json> check` prints the exact `docker run` argv. It is built from the configs:

```
docker run --rm --name khr-ops --label io.nanoclaw.khr-ops=khr-ops --init --pull never
  --user <uid>:<gid> --read-only
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777
  --network <network> --cap-drop ALL --security-opt no-new-privileges
  --pids-limit 256 --memory 2g --memory-swap 2g
  --env-file <envFile> -e HOME=/tmp/home -e TMPDIR=/tmp -e LANG=C.UTF-8
  --mount type=bind,source=<p>,target=<p>[,readonly] ...
  --workdir /tmp --entrypoint /usr/bin/python3
  <image> -I <checkout>/container/skills/khr-ops/scripts/supervisor.py --config <ops.json> run
```

The mounts, and nothing else (no docker socket, no home directory, no checkout root):

| Mount | Access | Why |
|---|---|---|
| `container/skills/khr-intake`, `khr-supervise`, `khr-ops`, and `khr-shadow` in shadow mode | read only | the scripts |
| the ops config and the mode's intake, report (and khr-shadow) configs | read only | |
| intake's `stateDir` | read-write | intake state |
| khr-shadow's `stateDir` and `reportDir` (shadow mode) | read-write | its state, git scratch space, its report |
| the report config's `reportDir` | read-write | the private report |
| `<opsDir>/run` | read-write | the status file |
| the gateway CA | read only | TLS to the gateway (inside `data/` it is covered by that mount) |
| the install's `data/` | read only | the CLI socket (`cliSocket`) and intake's confirmation reads (`v2.db`, which is in WAL mode, and the session `inbound.db` files). The directory, not single files: the host recreates the socket and the WAL files, and a file mount would keep the old ones |
| the group folders the configs name: the writer group (`groupDir`, with `jobs/` and the repository cache), khr-publisher (`replyGroupDir`), the orchestrator (`publishDir`) | read-write | staging, the reply queue, the published report |
| `<opsDir>/groups` at `<checkout>/groups` | read only | the anchor of those group folders, see below |
| `codex-requirements.toml` at `/etc/codex/requirements.toml` (shadow mode) | read only | see "The judge" |

**Group folders.** An agent can write inside its own group folder, and a bind mount follows symlinks in its source. So khr-ops never mounts a path *inside* a group folder (such as `jobs/` or `khr-cache/`): an agent could have replaced it with a symlink to anywhere on the host. It mounts whole group folders, whose parent `groups/` no agent can change. Inside the container their parent is `<opsDir>/groups`, an empty directory the launcher keeps with one empty mount point per folder, so intake's staging anchor check (parent and folder owned by the host user) holds and no other group is visible. Intake, khr-shadow and the report still open everything inside with `O_NOFOLLOW`, as on the host.

Every mount source is checked before the start: it exists, has no symlink in its path, has the right type, and is owned by you when it is writable. A writable path inside a read-only mount, a path inside the checkout other than a group folder or `data/`, a system path (`/proc`, `/sys`, `/dev`, `/run`, `/etc`, `/boot`), `/` and your home directory are refused. So is a mount that overlaps `opsDir`.

## The judge inside khr-ops

khr-shadow's judge runs in **binary mode** (`judge.codex: "codex"`): the codex in the agent image, as a subprocess of the shadow report run. shadow.py never starts docker. Facts for this setup:

- The image pins `@openai/codex` 0.169.0 (`container/cli-tools.json`). The judge's capability gate (`features list` and `debug prompt-input` with the judge's flags) was checked with 0.169.0: it passes, with only `ALLOWED_ON` features on and no tool offered. The gate runs again before each run's first judgment, so a different build or a later bump is refused if it adds a feature or a tool, and the pairs stay `undecided`.
- The image has a codex managed layer, `/etc/codex/requirements.toml`, with the agent dashboard's hooks. `--ignore-user-config` does not skip it. khr-ops mounts the empty `codex-requirements.toml` over it, read only, so the judge runs with no managed layer, as the gate was checked.
- `CODEX_HOME` is a new empty directory on the `/tmp` tmpfs for each report run, deleted afterwards. `TMPDIR` (`/tmp`) is writable; the judge's own work directories are made there and deleted.
- `SSL_CERT_FILE` and `CODEX_CA_CERTIFICATE` are the gateway CA.
- With no credentials in `CODEX_HOME`, codex needs an API key variable to send requests: put a placeholder in the env file (`OPENAI_API_KEY=placeholder`), list it in the ops `envPassthrough` and in khr-shadow's `judge.envPassthrough`. The gateway injects the real key on the inference host.
- The judge's proxy is `KHR_SHADOW_JUDGE_PROXY`, in-network form, as today a variable of its own. The intake proxy never reaches codex.

## Operator setup

1. **Configs.** Pick or create the internal network ("The network"). Write the ops config and the env file (both mode 0600, outside the checkout). Point the report config at `serviceStatusFile` `<opsDir>/run/status.json`, and set intake's `intervalSeconds` to 60 for stage A.
2. **Check.** `python3 -I <checkout>/container/skills/khr-ops/scripts/khr_ops.py --config <ops.json> check`. Read the argv: one `--network`, only the mounts above.
3. **Unit** (`~/.config/systemd/user/khr-ops.service`):

   ```ini
   [Unit]
   Description=khr ops: intake and the hourly khr report, in a container (read only to GitLab)
   After=docker.service network-online.target nanoclaw-v2-<slug>.service

   [Service]
   Type=simple
   ExecStart=/usr/bin/python3 -I %h/khr-install/container/skills/khr-ops/scripts/khr_ops.py --config %h/.config/khr-ops/ops.json run
   ExecStopPost=/usr/bin/python3 -I %h/khr-install/container/skills/khr-ops/scripts/khr_ops.py --config %h/.config/khr-ops/ops.json cleanup
   Restart=on-failure
   RestartSec=60
   TimeoutStopSec=60
   # 3: the preflight refused (wrong proxy, CA or network). Fix it first.
   RestartPreventExitStatus=3
   UMask=0077
   NoNewPrivileges=yes

   [Install]
   WantedBy=default.target
   ```

   `run` removes a leftover container of the same name that carries the khr-ops label, then execs `docker run` in the foreground: `systemctl stop` reaches the supervisor through docker, which stops both children. `cleanup` removes the container if the CLI was killed before it.
4. **Move intake from the host unit** (same state directory, so `activationAfter` and every request's state carry over):

   ```bash
   # Only if the old host report timer is installed (khr-supervise's earlier setup):
   systemctl --user disable --now khr-supervise.timer
   systemctl --user stop khr-supervise.service
   # The host intake unit: khr-intake-shadow on the stage A box
   # (khr-intake's example unit is khr-intake; use the name you installed).
   systemctl --user disable --now khr-intake-shadow
   python3 -I <checkout>/container/skills/khr-intake/scripts/intake.py --config <intake.json> status
   systemctl --user daemon-reload
   systemctl --user enable --now khr-ops
   journalctl --user -u khr-ops -f                        # "intake-started", then intake's own log
   python3 -I <checkout>/container/skills/khr-ops/scripts/khr_ops.py --config <ops.json> status
   python3 -I <checkout>/container/skills/khr-intake/scripts/intake.py --config <intake.json> status
   ```

   `status` reads only the state, so it runs on the host as before. Verify: `activationAfter` and the counts are unchanged; a new poll per project within a few minutes, with no error; after `reportFirstDelaySeconds`, a new `latest.json` in the report directory and its copy in the orchestrator's folder. Intake's lock (`<stateDir>/intake.lock`) is shared across the host and the container, so a host `poll` cannot run next to it.

   **Rollback:** `systemctl --user disable --now khr-ops`, then `systemctl --user enable --now khr-intake-shadow` (the host intake unit you disabled). The state and configs are the same files; the host unit's env file keeps the host-port proxy URL. The old report timer stays off: the report needs khr-ops' status file.
5. **Nightly message:** the orchestrator's scheduled task, see khr-supervise's SKILL.md.

Other intake commands: `import-handled` and `dismiss` need no network and run on the host, as before (the lock keeps them from running next to a poll). A command that reads GitLab runs in a one-off container with the same mounts and network: `khr_ops.py --config <ops.json> intake -- poll --dry-run`.

## Not covered

- **The host's `ncl` socket is reachable.** The read-only `data/` mount (intake needs `cli.sock` and the confirmation reads there) also holds `data/ncl.sock`, the host's `ncl` socket. The host runs every command on it as the operator (`caller` host, full rights); its only guard is mode 0600 and the owner uid, and khr-ops runs as that uid. A read-only bind does not block `connect()` on a Unix socket, and masking it with an overmount is not reliable: the host recreates the socket when it restarts. Moving the sockets out of `data/` is a core change, out of scope here. So any process in khr-ops could run operator `ncl` commands.

  Accepted for now because of what runs there. Intake, khr-shadow and the report are our own deterministic code, which ran on the host as the same user before. The judge is the one model-driven process, and it has no tools: shell, every feature but the `ALLOWED_ON` protocol flags, MCP and web search are off, and khr-shadow's capability gate refuses a batch if codex would offer any tool. **That gate is the barrier.** A judge config that could enable a tool must be refused: the preflight allows only model settings in `judge.configOverrides`, and `judge.codex` must be the image's codex. Do not relax either, or add a tool-using process to khr-ops, before the sockets move.
- One container: the report run has the same mounts as intake, also `data/` with both sockets. It does not use them.
- No gateway audit inside khr-ops: N7 and the production health report's audit line are `unknown`; the operator reads the gateway audit.
- A config edit needs a restart (file mounts).
- The docker CLI is root-equivalent; the operator account already has it. khr-ops itself gets no docker socket.
- The network check proves that the network is internal and that `gateway.host` is the khr gateway on it, not that no other container is on it.

## Tests

```bash
python3 -m unittest discover -s container/skills/khr-ops/tests -t container/skills/khr-ops/tests
```

The launcher tests check the exact argv for both modes (the mounts, one network, no proxy on the command line, no shadow state in production), every refusal, the preflight on the env file and the network check (against a fake docker). The supervisor tests run the loop with fake processes and a fake clock: production never schedules khr-shadow, a failing, hanging or crashing report never touches intake, a report's leftovers are killed but never intake, the child environments come from allowlists, the status file holds no secret, and a refused preflight (no or wrong proxy, missing or empty CA, `directGitLab`) starts nothing and exits 3. No docker, no network.
