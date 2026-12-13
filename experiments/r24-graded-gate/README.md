# R24 — graded heading-support gate on a fresh holdout

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Hypothesis under test

R23 lost 4 of 20 tasks to *false abstention*: the 0/1 heading-support test rejected correct evidence because one heading token (`code` in `Extended DNS Error Codes`) never appeared in the query vocabulary. The proposed fix was a graded rule.

**Pre-declared before the run:** strict = every heading token supported (R23 rule); graded = at least 75% of heading tokens supported. Both additionally require a unique value. Threshold `τ = 0.75` fixed in code before any result was seen.

## Holdout

Five IANA registries **not used in R18, R22 or R23**: syslog Message Severities, syslog Message Facilities, Character Sets, TLS ExtensionType Values, and the Service Name and Transport Protocol Port Number Registry. 13 value tasks. Requests are the frozen R21 paraphrases (registry name withheld) with the frozen R21 model vocabulary; nothing was re-tuned.

## Results

| Rule | accepted | correct accepts | false accepts | abstained | false abstentions | pass rate |
|---|---|---|---|---|---|---|
| strict (100%) | 12 | 12 | **0** | 1 | 1 | 0.923 |
| graded (≥75%) | 12 | 12 | **0** | 1 | 1 | 0.923 |

Routing accuracy: 13/13. The two rules are **identical on this holdout**.

## What actually happened

- The graded rule changed nothing, because the single abstention sits at support **0.00**, not in the 0.75–1.00 band.
- That abstention is a **structural defect, not a threshold defect**: the Service Name/Port registry is a page-level registry with no section anchor, so the heading the chain picked up was `Contact Information`. The value (`46 → mpm-snd`) was extracted correctly; the heading claim rejected it anyway.
- Transport mattered: the first attempt produced 5 fetch failures out of 13 (`SSL: UNEXPECTED_EOF`, `IncompleteRead(0 bytes)`, `Connection refused`). A bounded retry (2 retries, backoff) recovered every one. Any round that treats a provider error as a task outcome will misreport this class as capability failure.

## Conclusion

**The R23 "gate too strict" hypothesis is not confirmed on fresh data.** The residual false abstention is better explained by "anchor-less registries have no section heading", which suggests the fix is a fallback claim (page title, or a column-schema claim) rather than a lower threshold. That fix should be declared and tested on yet another fresh set, not tuned here.

## Limits

- 13 tasks, five registries, one table shape; fresh relative to earlier rounds but authored by the same agent.
- The 75% threshold is a single pre-declared value; no sweep was performed, deliberately.
- The name column is stated in the task; the chain still locates the section, table and row.
- No promotion: gate calibration is not research quality. Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `tasks.json` | 13 fresh tasks with the official row, chosen name column and page anchor retained for review |
| `results.json` | per-task route, support, uniqueness, acceptance under both rules, judge, retry counts |
| `build_tasks.py` | task construction from the official pages |
| `run.py` | chain, both gates, bounded retries, independent judge |
