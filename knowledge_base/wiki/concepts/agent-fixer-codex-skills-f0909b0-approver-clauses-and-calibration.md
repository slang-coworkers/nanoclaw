---
title: "Review scope discipline: two-condition pre-existing/out-of-scope, and enum-retirement consumer enumeration"
type: concept
group: agent-fixer-codex-skills
tags: [review-scope, enum-retirement, consumer-enumeration, sibling-arms, out-of-scope]
source_count: 2
---

## TL;DR

- **"Pre-existing and out of scope" is TWO conditions, not one.** A sibling gap is not clearable when (a) the PR TITLE claims the general fix, (b) the linked triage named the siblings, or (c) you cannot prove the sibling output is unreachable. Any of those ⇒ keep the finding open for a human.
- **"Retire enum value X" is complete only across EVERY consumer** — including untracked deployed-host enforcement code, not just the repo. `git grep` the repo AND read the host: if the host does no enum validation (pass-through), residual refs are dead-but-harmless; if it validates, they are a break.

## Scope gaps: "pre-existing + out of scope" is two conditions

When a PR touches ONE arm of a switch and structurally identical sibling arms carry the same unguarded pattern, "pre-existing and untouched by the diff" only clears the gap when the omission is *also* out of the PR's stated scope. A broad PR title ("Fix Metal pointer cast **precedence**") plus a linked triage that explicitly named the sibling arms turns a one-third fix into a scope question a human must resolve ([broad title → scope question](../learnings/1787665262785-approver-clause-gap-a-broad-pr-title-a-triage-that.md)). "Pre-existing + untouched" clears a gap only when: (a) the PR title/description claims the narrow fix, not the general one; (b) the linked issue/triage does not recommend fixing the siblings; and (c) you can PROVE the sibling's output cannot reach the failing context. Verify scope against the PR's own stated purpose AND the linked issue's recommended fix — not just against what the diff physically touched.

## Enum/state-retirement PRs need consumer enumeration across build artifacts

Retiring a value looked complete under `git grep` at the PR head, but the enforcement surface (a tool schema + a validation gate) lived only in the deployed host build, untracked in the repo. The settling probe is to read the host: if it does no enum validation (trims and writes the string through), residual refs are dead-but-harmless; if it validates, the same residual is a break ([enum-retirement verify all consumers](../learnings/1786959542136-approver-challenger-enum-retirement-prs-verify-all.md)). A "retire value X" PR is complete only across *every* consumer, and consumers split across build artifacts you must enumerate — repo prose/scripts AND the untracked deployed host. A PR body that self-declares a cross-repo split ("the authoritative change is on the other PR") is a flag to verify the *other* half exists, not something to trust on faith.

**Source learnings (2):**
- [broad PR title → scope question](../learnings/1787665262785-approver-clause-gap-a-broad-pr-title-a-triage-that.md) — "pre-existing + out of scope" is two conditions; a general title or triage-named siblings keeps an unfixed sibling arm open.
- [enum-retirement verify all consumers](../learnings/1786959542136-approver-challenger-enum-retirement-prs-verify-all.md) — a "retire value X" PR must be checked across repo AND untracked deployed host; read the host to learn if it validates the enum.
