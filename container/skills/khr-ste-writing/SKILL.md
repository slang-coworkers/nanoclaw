---
name: khr-ste-writing
license: Apache-2.0
description: 'Writing rules for the khr text that people read: the job report prose (summary, assumptions, per-repository summaries, blocked reason), commit messages, Draft MR titles and descriptions, and chat replies. A working subset of ASD-STE100 (Simplified Technical English) for Vulkan and Khronos spec and tooling work. Load it before you write report.json. finish_job.py refuses report prose with findings, and the publisher refuses a note with findings.'
provides: []
---

# Simplified Technical English for khr

Adapted from the `slang-ste-writing` skill of `shader-slang/slang-skills` (Apache-2.0). The checker, `scripts/ste_check.py`, is vendored verbatim; see its header.

Text that other people read is written for the reader. The rules below are the part of ASD-STE100 that fits spec and tooling work:

- short sentences;
- one topic per paragraph;
- the same word for the same thing;
- active voice for instructions;
- a short list of words we do not use.

Identifiers, code spans and spec terms in backticks are exempt from every rule.

Load this skill before you write `report.json`, a commit message or a chat reply. On a draft, run the checker (see Checker). The finish step runs the same checker on the report and refuses it on any finding.

## Where the rules are enforced

| Step | What it checks | On a finding |
| --- | --- | --- |
| `finish_job.py` | `summary`, each `assumptions` item, each `repositories[].summary`, `blockedReason` | refuses the finish and names the field, line, rule and fix |
| `finish_job.py` | the rendered `reply.md` and `note.md` | refuses the finish before it writes `result/` |
| `publish.py` (verify) | the package's `note.md` and the Draft MR title | refuses the package before any GitLab call |

A refused finish writes nothing. Rewrite each named field in `report.json` and run the finish again. Do not shorten text to empty fields, and do not move prose into `tests[].details` to avoid the check.

## Limits

| Unit | Limit |
| --- | --- |
| Instruction (imperative) sentence | 20 words |
| Descriptive sentence | 25 words |
| Paragraph | 6 sentences, one topic |
| Noun cluster (nouns in a row) | 3 words; split longer ones with "of" or a verb |
| Instructions in one sentence | 1, unless the actions are simultaneous |

Words inside backticks, URLs, numbers and identifiers do not count.

The checker counts words per line. Write one sentence on one line. Do not wrap a sentence across lines.

## Verb forms

Approved: the command form (`Run the CTS case.`), simple present, past and future, the infinitive, and the past participle as an adjective (`the generated header`).

Not approved: the `-ing` form outside a technical name, and the perfect tenses (`has regenerated`). An instruction is never passive: `the headers must be regenerated` becomes `regenerate the headers`. Descriptive text may use the passive when the actor does not matter.

## Style

- Keep the articles: `the`, `a`, `this`. Do not write telegram style.
- Use the same word for the same thing every time. Do not vary for elegance. A VUID stays a VUID, and a valid-usage statement stays a valid-usage statement.
- Put the instruction first and the condition second: `Run the VVL unit tests before you commit.`
- Use a vertical list when a sentence would carry more than two items.
- One idea per sentence; an example before its explanation; no preview of what the text is about to say.
- State the risk, then the consequence, when you warn: `Do not edit vulkan_core.h. The generator overwrites it.`

## Spec terms and identifiers

Put every identifier in backticks. That includes API names, structures, enums, extension names, VUIDs, file paths, commands, test names and CTS case names. For example, write `VK_EXT_example`, `VkPhysicalDeviceFeatures2`, `VUID-vkCmdDraw-None-02859` and `dEQP-VK.api.info.*`.

Put a capitalized spec term of more than three words in backticks. Do the same when an article comes before it at the start of a sentence. The checker sees `The Vulkan Memory Model Chapter` as a noun cluster of five words. In backticks, `Vulkan Memory Model` does not count.

## Words we do not use

| Instead of | Write |
| --- | --- |
| utilize, leverage | use |
| commence, initiate | start |
| ensure | make sure |
| prior to | before |
| subsequent to | after |
| in order to | to |
| approximately | about |
| facilitate | help |
| terminate | stop, end |
| it is worth noting, please note, note that | (delete; say the thing) |
| in this section we will | (delete) |
| robust, comprehensive, seamless, powerful, elegant | (delete; give the fact the adjective stood for) |
| it is imperative that, it is important to | (delete; write the instruction) |

A word in this table is exempt only inside backticks, for example the identifier `vkEnsureFoo`.

The checker matches the words, not their sense. It refuses `the note that asked for this` just as it refuses `note that` at the start of a warning. Write `the note which asked for this` or `the comment that asked for this`.

## Examples

Report summary.

Not STE:

> This MR leverages the existing generator in order to ensure that the new VUIDs are comprehensive and robust, and it has also updated the CTS.

STE:

> Add two valid-usage statements for `VkExampleInfoEXT::flags`. The generator assigns the new VUIDs. The CTS change is in a separate job.

Assumption.

Not STE:

> It is important to note that the extension number was assumed to be reserved prior to this change.

STE:

> The extension number is reserved in `xml/vk.xml`.

Blocked reason.

Not STE:

> The validation layers could not be built because the pinned SPIRV-Tools revision that is required by the build is not available in the offline dependency cache.

STE:

> The VVL build stopped. The pinned `SPIRV-Tools` revision is not in the offline cache.

## What we relax (the 20%)

ASD-STE100 allows about 900 general words plus a company dictionary. We do not enforce the dictionary. Any word that a Vulkan or Khronos engineer knows is approved, for example "VUID", "extension", "feature bit", "validation layer", "CTS" and "SPIR-V".

Descriptive text may use the passive. Words inside code spans, links and identifiers do not count. The checker enforces only the limits, the noun clusters and the word table above. It does not check verb forms.

These rules apply to the text that people read:

- the reply summary (`summary`);
- the assumptions (`assumptions`);
- the per-repository summaries (`repositories[].summary`);
- the blocked reason (`blockedReason`);
- commit messages;
- Draft MR titles and descriptions;
- any chat reply.

The finish step derives the Draft MR title from the first line of `summary`, and the MR description and the job note from the report. So the checks on the report cover them. The finish step does not check commit messages. Write them to these rules too.

These rules do not apply to text inside the repositories. Spec text, valid-usage statements, code comments and generated files follow each repository's own style guide, for example `style/writing.adoc` in Vulkan-Docs (see `/khr-spec-authoring`). They also do not apply to `tests[].details` and the check evidence, which hold tool output.

## Checker

```
python3 /app/skills/khr-ste-writing/scripts/ste_check.py draft.md --no-glossary
cat draft.md | python3 /app/skills/khr-ste-writing/scripts/ste_check.py --stdin --no-glossary
python3 /app/skills/khr-ste-writing/scripts/ste_check.py draft.md --no-glossary --enforce
```

`--enforce` exits 1 on findings. Each finding names the line, the rule and the fix. The checker skips Markdown headings, code blocks, tables, quotes, HTML lines and link targets. The khr install has no glossary, so `--no-glossary` keeps the result equal to the finish step.

To check one report field, write it to a file and run the checker on that file. The finish step checks each field as its own text, so line 1 is the first line of the field.
