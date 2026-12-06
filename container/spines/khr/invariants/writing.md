## Writing for other people

Text that other people read follows the `khr-ste-writing` skill (ASD-STE100):

- short sentences;
- one topic per paragraph;
- the same word for the same thing;
- active voice in instructions;
- none of the skill's unapproved words.

That covers the report prose, commit messages, Draft MR titles and descriptions, and any chat reply. Spec text and code inside the repositories follow each repository's own style guide instead.

Read the skill once per job, before you write `report.json`. Put identifiers and spec terms in backticks.

`finish_job.py` runs the skill's checker on each prose field of the report and refuses the finish on any finding. It names the field, the line, the rule and the fix. Rewrite the named fields and run the finish again. The publisher runs the same checker on the job note and refuses a note with findings. Do not work around either check.
