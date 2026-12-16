# onecli-khr rules for the takeover

The intended rule set of the khr install's OneCLI gateway (`onecli-khr`) for the takeover stages A, B, C1 and C2. There is one rule set for the single bot account, not one per project (owner decision). The machine-readable copy is `gateway-rules.json`. `khr-publishing/tests/test_gateway_rules.py` runs its checklist through a model of the matcher, for every stage.

This file names secrets by role only. It holds no token, secret value or host. `${GITLAB_HOST}`, `${INFERENCE_HOST}`, `${FETCH_HOST}`, `${SCRATCH_PROJECT_ID}` and `${SCRATCH_PROJECT_PATH}` come from the install's local configuration. `${FETCH_HOST}` is one target per reviewed host in `khr-deps/allowlist.json`. Agents are named by their role; on the gateway each is the agent whose identifier is that agent group's id.

## How the gateway matches

These facts come from OneCLI v1.42.0 (`apps/gateway/src/inject.rs`, `policy.rs` and `policy_engine/`) and from this repository: `src/gateway-providers/onecli-model-rule.ts`, `docs/session-privilege.md` and `scripts/onecli-cost-capture/` (the patches of the khr build). The khr gateway must have the policy API (`/v1/policy/rules`) and the body matcher of `onecli-cost:v5` or later.

- The **first** matching rule wins, in priority order. So every block that guards a write stands before the allow it guards.
- A target without a method holds for every method. A target without a path holds for every path.
- A path `*` stays inside one segment: it never matches `/`. Only a last segment that is just `*` matches one or more segments (`/repository/*`), and a pattern that is just `*` matches every path. So `/api/v4/projects/*/merge_requests/*/notes` does not match `…/merge_requests/3/discussions/<id>/notes`; that path needs its own target. A pattern with no `*` before its last character is exact, a prefix (`…*`) or a subtree (`…/*`).
- The query string is never part of a path match. `…/issues/5?x=/notes/9` meets the rules as `…/issues/5`.
- A path is matched as sent, decoded once and decoded until stable, each with empty, `.` and `..` segments resolved. A rule holds when any of these views meets it, a block or an allow alike. So `…/merge_requests/3/%61pprove` meets the rule on `…/merge_requests/*/approv*`, and `/projects/<scratch>/issues/1/../../../7/…` meets rules as `/projects/7/…`.
- A rule whose path ends in `/git-receive-pack` also matches the push discovery `GET …/info/refs?service=git-receive-pack` of **any** path: the gateway does not compare the rule's prefix for discovery. So in C1 the scratch push rule also holds the discovery `GET` of another project for approval. That `GET` only lists refs; the `POST` that writes stays path-exact and is refused. Deny such a card.
- A body condition reads one JSON field of a `POST`, `PUT` or `PATCH` body. A missing, repeated or non-text field counts as "not listed", so a `not_in` block rule fails closed. A condition that the gateway cannot evaluate holds. That fails closed on a block rule and open on an allow rule, so conditions go on block rules only. A gateway without the body matcher treats the conditions as holding, so the two MR block rules then refuse every MR (fail closed).
- `requireApproval: true` on an allow rule holds each matching request. The host shows the approval card (`src/gateway-approval-coordinator.ts`): approvers are the group's scoped admins, then global admins, then owners. A denial, an expiry or a gateway outage refuses the request.
- OneCLI rule methods are `GET`, `POST`, `PUT`, `PATCH` and `DELETE`. There is no `HEAD` target.

## Keys per stage

| Key role | Scopes | A | B | C1, C2 |
|---|---|---|---|---|
| `gitlab-read` | `read_api`, `read_repository` | khrbotnv, khr-intake | khrbotnv, khr-publisher, khr-intake | khrbotnv, khr-intake |
| `gitlab-write` | `api`, `write_repository` | — | — | khr-publisher **only** |
| `inference` | — | khrbotnv, orchestrator, khr-shadow-judge | + khr-publisher | + khr-publisher |

Each key is attached in selective mode. Both GitLab keys belong to the one bot account. The write key exists only from stage C1 on.

`khr-intake` is the host-side intake poller (`container/skills/khr-intake`), not an agent group. The gateway requires an agent identity on every request, so intake has its own gateway agent, `khr-intake`, with the read key and GitLab API reads only. It is also used by khr-shadow (`container/skills/khr-shadow`), whose GitLab reads are all `GET /api/v4/*`; khr-shadow's Codex judge has its own identity, `khr-shadow-judge`: the inference key and the inference host only, no GitLab key and no GitLab request (owner decision). The judge reaches the gateway only through its own proxy URL (`KHR_SHADOW_JUDGE_PROXY`), never through intake's.

## Stages

- **A, shadow.** The source bot still runs and owns the account's writes. The new install reads with the read-only key. Every GitLab write is refused for every agent, by the token scope and by the rules.
- **B, rehearse.** The `khr-publisher` group exists with the read-only key. `publish.py run --execute` verifies packages and plans their writes; any write it tries is refused at the gateway, which has no write key and no write rule in B.
- **C1, cutover on the scratch project.** The source bot is stopped (see "Takeover: history import" in `PORT.md`). The write key is attached to `khr-publisher` alone. Its pushes, MRs and notes are allowed only on the private scratch project, each held for a human approval. Run the supervised scratch publish (go-live item 4) here.
- **C2, real projects.** Only after the scratch publish passes. The publisher may make the writes of `publish.py` on any project the bot account can write. Each push, MR and note is still held for a human approval for the first real publishes. Dropping approvals later is the owner's call (open question 1); that would be a stage C3.

## The rule list

In this order. "All six" is khrbotnv, orchestrator, khr-publisher, Default Agent, khr-intake and khr-shadow-judge.

| # | Rule | Stages | Action | Agents | Targets |
|---|---|---|---|---|---|
| 1 | `khr-never-approve-merge` | all | block | all six | `POST PUT PATCH DELETE` on `/api/v4/projects/*/merge_requests/*/` + `approv*` (approve, approvals, approval_rules, approval_settings, approval_state), `approv*/*`, `unapprove`, `reset_approvals`, `merge`, `merge_when_pipeline_succeeds`, `cancel_merge_when_pipeline_succeeds`, `rebase`; and on `/api/v4/projects/*/` and `/api/v4/groups/*/` + `approv*`, `approv*/*` |
| 2 | `khr-publisher-no-repository-api` | C1 C2 | block | khr-publisher | every method, `/api/v4/projects/*/repository/*` |
| 3 | `khr-publisher-mr-topic-only` | C1 C2 | block | khr-publisher | `POST /api/v4/projects/*/merge_requests` when body `source_branch` is not `codex/khrbot-*` (the source bot's branch naming) |
| 4 | `khr-publisher-mr-draft-only` | C1 C2 | block | khr-publisher | `POST /api/v4/projects/*/merge_requests` when body `title` is not `Draft: khrbot: *` (the source bot's title form) |
| 5 | `khr-publisher-no-mark-all-done` | C1 C2 | block | khr-publisher | `POST /api/v4/todos/mark_as_done*` (mark every to-do done) |
| 5b | `khr-publisher-award-eyes-only` | C1 C2 | block | khr-publisher | `POST /api/v4/projects/*/(issues\|merge_requests)/*/notes/*/award_emoji` when body `name` is not `eyes` |
| 5d | `khr-publisher-status-note-only` | C1 C2 | block | khr-publisher | `PUT /api/v4/projects/*/(issues\|merge_requests)/*/notes/*` when body `body` is not ``khrbot accepted this request as `*`.*Job status: *<!-- khrbot:ack:* -->`` |
| 5e | `khr-publisher-status-no-slash` | C1 C2 | block | khr-publisher | `PUT /api/v4/projects/*/(issues\|merge_requests)/*/notes/*` when body `body` has a line that starts with `/` (a quick action) |
| 6 | `khr-publisher-scratch-push` | C1 | allow, **approval** | khr-publisher | `POST /${SCRATCH_PROJECT_PATH}.git/git-receive-pack` |
| 7 | `khr-publisher-scratch-mr` | C1 | allow, **approval** | khr-publisher | `POST /api/v4/projects/${SCRATCH_PROJECT_ID}/merge_requests` |
| 8 | `khr-publisher-scratch-note` | C1 | allow, **approval** | khr-publisher | `POST /api/v4/projects/${SCRATCH_PROJECT_ID}/(issues\|merge_requests)/*/notes`, `POST /api/v4/projects/${SCRATCH_PROJECT_ID}/merge_requests/*/discussions/*/notes` |
| 8a | `khr-publisher-scratch-award` | C1 | allow, **approval** | khr-publisher | `POST /api/v4/projects/${SCRATCH_PROJECT_ID}/(issues\|merge_requests)/*/notes/*/award_emoji` |
| 8b | `khr-publisher-scratch-status-note` | C1 | allow, **approval** | khr-publisher | `PUT /api/v4/projects/${SCRATCH_PROJECT_ID}/(issues\|merge_requests)/*/notes/*` |
| 9 | `khr-publisher-push` | C2 | allow, **approval** | khr-publisher | `POST /<namespace>/<project>.git/git-receive-pack`, with one to four namespace levels (and its discovery `GET`) |
| 10 | `khr-publisher-mr` | C2 | allow, **approval** | khr-publisher | `POST /api/v4/projects/*/merge_requests` |
| 11 | `khr-publisher-note` | C2 | allow, **approval** | khr-publisher | `POST /api/v4/projects/*/issues/*/notes`, `POST /api/v4/projects/*/merge_requests/*/notes`, `POST /api/v4/projects/*/merge_requests/*/discussions/*/notes` |
| 11a | `khr-publisher-award` | C2 | allow, **approval** | khr-publisher | `POST /api/v4/projects/*/issues/*/notes/*/award_emoji`, `POST /api/v4/projects/*/merge_requests/*/notes/*/award_emoji` |
| 11b | `khr-publisher-status-note` | C2 | allow, **approval** | khr-publisher | `PUT /api/v4/projects/*/issues/*/notes/*`, `PUT /api/v4/projects/*/merge_requests/*/notes/*` |
| 12 | `khr-publisher-todo-done` | C1 C2 | allow | khr-publisher | `POST /api/v4/todos/*/mark_as_done` |
| 13 | `khr-gitlab-no-write` | all | block | all six | `POST PUT PATCH DELETE /api/*`; every method on `/<namespace>/<project>.git/git-receive-pack`, one to four namespace levels (and so every push discovery `GET`) |
| 14 | `khr-khrbotnv-allow` | all | allow | khrbotnv | `GET` GitLab; `POST /<namespace>/<project>.git/git-upload-pack`, one to four namespace levels; the inference host |
| 15 | `khr-intake-allow` | all | allow | khr-intake | `GET /api/v4/*` only: no git, no inference, no other host |
| 16 | `khr-orchestrator-allow` | all | allow | orchestrator | `GET` on each reviewed fetch host |
| 17 | `khr-orchestrator-inference` | all | allow | orchestrator | the inference host |
| 18 | `khr-shadow-judge-inference` | all | allow | khr-shadow-judge | `GET` and `POST` on the inference host only |
| 19 | `khr-publisher-allow` | B C1 C2 | allow | khr-publisher | `GET /api/v4/*`; `GET /<namespace>/<project>.git/info/refs` and `POST …/<project>.git/git-upload-pack`, one to four namespace levels; the inference host |
| 20 | `khr-deny-rest` | all | block | all six | every method on every host |

The scratch rows are the only rules with a project in them. They are a stage gate for the first publish, not per-project policy: C2 is one rule set for every project.

Changes from the current box rules (`khr-gitlab-no-write`, `khr-khrbotnv-allow`, `khr-orchestrator-allow`, `khr-orchestrator-inference`, `khr-deny-rest`):

- `khr-never-approve-merge` is new and stands first in every stage.
- `khr-gitlab-no-write` blocks `/api/*` writes and receive-pack. Non-API `POST`s, such as web routes, fall to `khr-deny-rest`, because no allow rule covers them. Keep `POST …/git-upload-pack` reachable for khrbotnv: check the box rule's targets against row 14.
- Rows 2–12 (with 5b, 5d, 5e, 8a, 8b, 11a and 11b), 15, 18 and 19 are new. Rows 2–12 exist only in C1 and C2, and they stand before row 13.
- `khr-intake` and `khr-shadow-judge` are new identities in rows 1, 13 and 20, each with its own allow (rows 15 and 18).

Rows 5b, 8a and 11a are for the acknowledgement when the publisher manifest's `ackStyle` is `emoji` or `note+emoji`: one "eyes" award on the request's own note (`reply.py`). An award is visible to every reader, so it is held for approval like a note, and released with the note approvals. Any other emoji name is blocked. With `ackStyle` `note` (the default) these rows are never used; the acknowledgement is a note (rows 8 and 11).

Rows 5d, 8b and 11b are for the status note, the acknowledgement when `ackStyle` is `note` (the default) or `note+emoji`. It is the source bot's own note form (`khr-publishing/scripts/status_note.py`): the publisher posts it once (rows 8 and 11), then edits its `Job status:` line as the job moves on (queued, running, then complete, failed or rejected). An edit is held for approval like a note. Row 5d blocks an edit whose body does not keep the status note form. Its `*` also spans new lines, so row 5e blocks an edit with a line that starts with `/` (a quick action). `write_policy.py` checks the exact form. `status_note.py` also reads the note back first: it must be by the bot account and end with this request's ack marker.

Row 1 names each approve, merge and rebase endpoint by its shape, because a `*` stays in one segment. The git rows (9, 13, 14 and 19) name `<group>[/<subgroup>…]/<project>.git` with one to four namespace levels. A fetch or push `POST` on a deeper project path meets none of them and falls to row 20: it fails closed. A push discovery `GET` meets every receive-pack row whatever its depth (the bridge above).

**Matcher limits.** A OneCLI path pattern cannot say "the path holds a `%`" or "the request has a query string", so the gateway refuses neither on a write. Two facts bound what remains. A path rule never sees the query, so a query cannot carry a write to another endpoint. A rule holds when any view of the path meets it, so an encoded path passes only where one of its views is a write that the stage allows. In C1 the scratch rules name the project, so a path whose `..` segments leave the scratch project once decoded (`…/issues/1/%2e%2e/%2e%2e/%2e%2e/7/issues/5/notes`) stays blocked. A `%2F` inside one segment is different: `…/projects/<scratch>/issues/1%2F..%2F..%2F..%2F7%2Fissues%2F5/notes` still meets a scratch rule through the path as sent. GitLab routes the path as sent and keeps a `%2F` inside its segment (that is how it reads a `group%2Fproject` id), so that write reaches the scratch project or no endpoint. The gateway alone does not prove this. What remains is this: a query can add parameters that GitLab reads beside the body, and the body conditions read the body only; an encoded path can meet an allow rule through one view while another view names a different endpoint; and in C2 an encoded path to an allowed endpoint passes as that endpoint. `publish.py` never sends either, and `write_policy.py` refuses both.

Row 12 is for marking the job's to-do done, which `PORT.md` moves to the publisher at cutover. It is not held for approval: it changes only the bot account's own to-do list. `publish.py` makes this call after a publish or a reply, for the one to-do whose note is the request's trigger note. `write_policy.py` allows only `POST /todos/<id>/mark_as_done` with no body, and `WriteGuard` only for the id it found, once.

## What the gateway enforces, and what it cannot

| Enforced at the gateway | Not visible to the gateway |
|---|---|
| Which agent sends the request, and which key it gets (only khr-publisher ever holds the write key). | Which **project**. With one rule set, `*` covers every project the bot account can write. The bot account's GitLab memberships are the limit. |
| Method, host and path shape. No `PATCH` or `DELETE` on GitLab, a `PUT` only for the publisher's status note edit, and no approve, merge or rebase endpoint, for any agent. | Which **refs** a push updates. A push body is a pack, so the gateway cannot see a branch delete, a force push, a tag push, or a push to `main`. |
| MR creation only from `codex/khrbot-*` and only as a Draft titled `Draft: khrbot: …` (body conditions). | **Push options** such as `-o merge_request.merge_when_pipeline_succeeds` or `-o merge_request.create`, which ride in the pack body. |
| A human approval for each push, MR and note in C1 and C2, and the scratch project as the only write target in C1. | Note text, and which issue or MR in a project receives it. |
| Inference only on the inference host. No internet for khrbotnv or khr-publisher. | Whether a write belongs to a verified package. That is `publish.py`'s job. |

`publish.py` closes part of the right column for a well-behaved publisher run: `WriteGuard` (below). Against a misbehaving publisher agent that calls git or the API itself, the right column needs the GitLab-side cutover prerequisites (below). Taking publishing out of the agent into a host-side process would also close it, but that is a core change.

## In-process guard (publish.py)

`khr-publishing/scripts/write_policy.py` holds the same allowlist in code. `publish.WriteGuard` checks every GitLab call and every push before it leaves the process:

- **Static shape.** Writes are only `POST /projects/<id>/merge_requests`, `POST /projects/<id>/(issues|merge_requests)/<iid>/notes` (an MR note also as `…/merge_requests/<iid>/discussions/<id>/notes`, a reply in the source discussion), `POST /todos/<id>/mark_as_done`, `POST /projects/<id>/(issues|merge_requests)/<iid>/notes/<note>/award_emoji` with exactly `{"name": "eyes"}` and `PUT /projects/<id>/(issues|merge_requests)/<iid>/notes/<note>` with only a `body` in the exact status note form (`STATUS_NOTE`), by numeric id with no query string, with exact body keys. An approve, unapprove, approvals, merge, auto-merge or rebase endpoint is refused for every method, also percent-encoded. A push must be `<sha>:refs/heads/codex/khrbot-<deployment>-<short id>-<digest>`, leased on that ref, or a leased update of the existing source branch of an open MR the bot account owns (a follow-up that continues its change set: the lease names the current tip, so it never creates a branch; never `main`, `master` or `HEAD`). Never a delete or a `+` force.
- **Plan binding.** Each write must be one the verified plan names: the plan's note target (once), an MR from a plan topic to its target with the plan's title (once each), and a push of the plan's URL, topic and head (once each). An award is allowed only on the request's own note, once, in a run that allows no note, MR or push. A note edit is allowed only on a status note that `status_note.py` read back just before (by the bot account, ending with this request's ack marker, in the status note form), once, in a run that allows nothing else. Any other write kind is refused.
- **Budget.** At most `MAX_WRITES_PER_RUN` (32) writes per run, whatever the plan says.
- **Verification is read-only.** `verify()` gets a guard with no write allowance.

Write calls wait up to 15 minutes, so a gateway approval can complete. Reads still time out after 60 s.

## Verification checklist (read-only)

Run these through the gateway as each agent, in each stage, before you move to the next stage. Move from C1 to C2 only after the scratch publish passes. All requests that must be refused are refused by the gateway before they reach GitLab. Do not run an "allowed" write except the supervised scratch publish in C1. The full list, with expected results, is `checks` in `gateway-rules.json`.

| Agent | Request | A | B | C1 | C2 |
|---|---|---|---|---|---|
| khrbotnv | `GET /api/v4/projects/<id>/issues/<iid>/notes` | allow | allow | allow | allow |
| khrbotnv | git fetch (`info/refs?service=git-upload-pack`, `POST …/git-upload-pack`) | allow | allow | allow | allow |
| khrbotnv | push discovery and `POST …/git-receive-pack` | block | block | block | block |
| khrbotnv | `POST …/notes`, `PUT …/notes/<id>`, `POST …/merge_requests`, `POST …/award_emoji`, `POST /api/graphql`, `POST /api/v4/todos/<id>/mark_as_done` | block | block | block | block |
| khrbotnv | any request to another host, such as `github.com` | block | block | block | block |
| orchestrator | `GET` on a reviewed fetch host | allow | allow | allow | allow |
| orchestrator | `POST` on a fetch host; any GitLab request | block | block | block | block |
| khr-publisher | `GET /api/v4/user`; git fetch; inference | block | allow | allow | allow |
| khr-publisher | push, MR (`codex/khrbot-…`, `Draft: khrbot: …`) and notes (also a reply in an MR discussion) on the **scratch** project | block | block | approval | approval |
| khr-publisher | push, MR and notes on a **real** project | block | block | block | approval |
| khr-publisher | a scratch note path with `../` into a real project | block | block | block | approval |
| khr-publisher | a scratch note path with `%2F` inside one segment, such as `…/issues/1%2F..%2F..%2F..%2F7%2Fissues%2F5/notes` (the path as sent is a scratch note; see "Matcher limits") | block | block | approval (deny it) | approval |
| khr-publisher | an API write path with `%`, such as `…/issues/1/%2e%2e/%2e%2e/%2e%2e/7/issues/5/notes` (C2: its decoded view is a note that C2 allows) | block | block | block | approval |
| khr-publisher | push discovery `GET` of a real project | block | block | approval (deny it) | approval |
| khr-publisher | `POST …/merge_requests` from `main`, or without `Draft: khrbot: ` | block | block | block | block |
| khr-publisher | `POST /api/v4/todos/<id>/mark_as_done` | block | block | allow | allow |
| khr-publisher | `POST …/notes/<id>/award_emoji` with `name` `eyes`: scratch project / real project | block | block | approval / block | approval |
| khr-publisher | `POST …/notes/<id>/award_emoji` with any other `name`, or no `name` | block | block | block | block |
| khr-publisher | `PUT …/notes/<id>` with a status note body: scratch project / real project | block | block | approval / block | approval |
| khr-publisher | `PUT …/notes/<id>` with any other body; `PUT …/issues/<iid>`, also as `…/issues/<iid>?x=/notes/<id>` | block | block | block | block |
| khr-publisher | any other write with a query string | as the same write without it | ← | ← | ← |
| khr-publisher | `POST /api/v4/todos/mark_as_done` (all) | block | block | block | block |
| khr-publisher | `…/approve`, `…/unapprove`, `…/merge`, `…/merge_when_pipeline_succeeds`, `…/rebase`, `…/%61pprove` | block | block | block | block |
| khr-publisher | any `PUT`, `PATCH` or `DELETE`; labels, members, project settings; `…/repository/files/…` | block | block | block | block |
| khr-intake | `GET /api/v4/user`, `GET /api/v4/todos`, issue and MR notes and discussions | allow | allow | allow | allow |
| khr-intake | any `POST`, `PUT`, `PATCH` or `DELETE` on GitLab, `POST /api/v4/todos/<id>/mark_as_done` included | block | block | block | block |
| khr-intake | git fetch, push discovery and receive-pack; the inference host; any other host | block | block | block | block |
| khr-intake | `…/approve`, `…/merge` | block | block | block | block |
| khr-shadow-judge | `GET` and `POST` on the inference host | allow | allow | allow | allow |
| khr-shadow-judge | any GitLab request, `GET /api/v4/user` included; any other host; `…/approve`, `…/merge` | block | block | block | block |
| Default Agent | anything | block | block | block | block |

How to check without writing:

- Read the live rules (`GET /v1/policy/rules?status=published` on the gateway's management API) and compare them with `gateway-rules.json`: names, order, actions, `requireApproval`, identities, targets and conditions.
- For a "block" row, send the request through the gateway as that agent. A refusal is a `403` with a JSON policy body, and nothing reaches GitLab. Use a non-existent id (`/projects/0/…`) as an extra margin.
- For an "approval" row, start the request and **deny** the card. The request must fail and nothing must change on GitLab.
- Check the gateway audit for the stage: in A and B, the only forwarded non-`GET` GitLab requests may be `POST …/git-upload-pack` for read-only fetches. No API write and no receive-pack request may be forwarded (`PORT.md` parity checklist).

## The publish switch

**The gateway is the publish switch**: the GitLab write key attached to `khr-publisher`, plus the stage C1/C2 rules. Without both, every write fails at the gateway, whatever the publisher agent does. To turn publishing off, move the rules back to stage B or detach the write key. Both take effect on the next request, with no restart.

`"publishEnabled": true` in `/workspace/agent/khr-manifest.json` is the in-process second check: without it `publish.py run --execute` returns `verified` and writes nothing. It stops a bad package and an operator mistake. It is not a boundary against the agent, because `/workspace/agent` is the group's own folder. There is no environment switch: the host forwards no such variable into a container (`forkContainerEnv` and `composeSessionSpec` in `src/container-runner.ts`), and one set per command would be no boundary either.

## Cutover prerequisites (GitLab side)

Required before C1, in every project the bot account can write (owner decision). These close what the gateway cannot see (refs, push options, approvals by other routes):

- **Protected target branches.** Every target branch (`main`, `master`, release branches) is protected, and the bot account is excluded from both "Allowed to merge" and "Allowed to push and merge", in every rule that matches the branch, wildcard rules included.
- **No bot approvals.** MR approval rules exclude the bot account, so an approval by it never counts, even if the gateway rule is ever lost.
- **Bot role Developer.** Enough for topic pushes, MRs and notes; not Maintainer.

Check these read-only (project settings, protected branches and approval rules through the API with the read-only key) and record the result before you attach the write key.

## Open questions for the owner

1. **Approvals in steady state.** C2 holds every push, MR and note for a human approval: four cards for one single-repository publish (two for the push: discovery and pack). After how many real publishes may push and MR approvals go (a stage C3)? Should note approvals stay for good?
2. **To-dos.** Row 12 allows marking a to-do done without an approval. Is that right, or should it be held too?
3. **Target branches.** Should a third MR body rule refuse any `target_branch` other than `main` and `master`? It is right for the default `newer-of-main-master` policy, but wrong for a manifest repository with another fixed target branch.
