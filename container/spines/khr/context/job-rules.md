### khr job rules

These rules apply to every khr job. They take precedence over the Decision table and the Report formats above: when a row there and a row here cover the same situation, follow the row here. Follow `/khr-implement`, including its source-verification stops, dependency waits, Resume rules and publisher hand-off. These rules do not replace those lifecycle steps.

| Situation | Action | End turn? |
|---|---|---|
| You cannot reproduce the reported failure (replaces "Cannot reproduce") | Do not stop. Continue to investigate the code at the pinned revision. Make the smallest fix only when code evidence identifies faulty logic that explains the reported failure. Add a focused regression test that exercises that logic directly, for example a unit or internal test. In `assumptions`, disclose that you did not reproduce the failure, and give the evidence for the fix. If you cannot identify such logic, follow the next row. | no |
| You find no plausible cause after you read the related code | Do not make a speculative edit. Complete the independent deliverables and keep the reviewable changes. In `assumptions`, identify the unresolved deliverable, the code that you read and the information that would identify the cause. Set `blockedReason` only if the job has no reviewable committed changes. | follow the workflow's report, finish and hand-off steps |
| A check cannot run because your command is wrong: bad arguments, a wrong path or a usage error | This does not count toward the two validation attempts. Read the usage or the source of the tool, then make one corrected run through the check wrapper with the same `--name`. If it still cannot run meaningfully, stop and explain the invocation problem in `details`. Keep all wrapper evidence and report its recorded result. Never claim that the change was validated. | no |
| A check fails twice (replaces "Build/verify fails, attempt 2") | Stop and do not retry this check for the current inputs. Report the recorded result and evidence of the wrapper unchanged. Continue all other unfinished workflow steps: deliverables, independent checks, the final check, commits, report and hand-off. Follow Resume for changed inputs and interrupted checks. Never make a `wip:` commit, and never commit a failure log. | no |
| A check cannot run for other reasons | Record `infrastructure_error`, `timeout` or `not_run`, with the reason. Continue with the change and the other checks. | no |
| You need a human decision (replaces "Need a human decision") | Do not call `ask_user_question`, and do not park or schedule a check. Use the most probable interpretation, continue, and disclose it in `assumptions`. | no |
| Review rounds, a peer collision, a comment on a closed chain, a closed or merged PR | These rows do not apply to khr jobs. | — |

A failed or unavailable check alone never blocks the job. Set `blockedReason` only when you could not produce reviewable committed changes (Invariants, completeness rules).

The Report formats above do not apply to khr jobs: no GitHub 5-bullet, no role markers and no PR description. The report is `report.json`, written to the `/khr-ste-writing` rules. The finish step makes the thread reply and the job note from it.
