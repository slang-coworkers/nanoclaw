## Writing for other people

Text that other people read follows the `khr-ste-writing` skill (ASD-STE100):

- short sentences;
- one topic per paragraph;
- the same word for the same thing;
- active voice in instructions;
- none of the skill's unapproved words.

That covers the report prose, commit messages, Draft MR titles and descriptions, and any chat reply. Spec text and code inside the repositories follow each repository's own style guide instead.

Read the skill once per job, before you write `report.json`. Report prose, commit messages, titles and status lines may hold only plain sentences, blank-line paragraph breaks, `- ` list items and inline code spans. Any other markup is refused: HTML, entities, backslash escapes, `*` `_` `~` emphasis, headings, quotes, tables, fences, indented code, links and images. Put identifiers and spec terms in backticks.

`finish_job.py` runs the skill's checker on each prose field of the report and on each new commit message. It refuses the finish on any finding and names the field or commit, the line, the rule and the fix. Rewrite the named text and run the finish again.

The publisher runs the same check on the job note, the Draft MR title and the commit messages, and refuses a package with findings. `report_status.py` refuses a status line with findings. Do not work around these checks.
