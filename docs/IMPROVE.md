# Improve the harness

Run this at Deploy, after the fixes of the last review and before the merge. If another review comes later, run it again, starting from what happened since the last time.

1. Look at what went wrong on this change: the review's findings, what the person corrected and what the checks caught, in every step of the plan and not only the last. The commits show only what was fixed: read also the reports of every review and the person's messages, in the session logs if there are any, with those of the subagents. Leave out the findings that turned out to be wrong, but tell the person why they were. List the findings that nobody has fixed, and tell the person.
2. Check that the corrections of earlier rounds worked. If a mistake came back, find out why: whoever wrote the code may not have read the rule, it may only be in docs/REVIEW.md, which acts too late, or its words may leave the case out. Move it or make it more precise instead of adding another.
3. For a mistake that has happened twice, add the correction to AGENTS.md or docs/REVIEW.md, or suggest a change to docs/STANDARDS.md for the person to make. If a tool can catch it, add it to the checks instead. Group the mistakes by cause, as two findings that look different can be the same one. Mention those that happened once, without a rule. Then check all the code of the change against each rule added or changed, not only the lines being fixed, and list what breaks it with the open findings.
4. Remove anything out of date.
5. Improve this file, so that the next round makes a better change. Keep this as the last step.
