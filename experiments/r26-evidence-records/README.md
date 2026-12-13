# R26 — evidence manifest, and the independent check that broke it

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## What was built

A per-claim evidence record for every task in the two fresh paraphrase sets (R24: 13, R25: 15 — 28 records), using the corrected router (R25b) and the R25 fallback identity rule. Each record carries:

- the request and the routed source (page URL + anchor),
- the identity text and its source (section heading or page title) with token coverage,
- a claim ledger: `value_unique`, `name_column_present`, `identity_supported`, `source_pinned`,
- the evidence itself: page SHA-256, anchor, parsed row, value, name,
- the verdict and, for rejections, the exact reason,
- the judge's independent re-derivation.

## Headline result (chain self-report)

| Set | n | accepted | correct | false accepts | judge PASS |
|---|---|---|---|---|---|
| R24 | 13 | 13 | 13 | 0 | 13 |
| R25 | 15 | 15 | 15 | 0 | 15 |
| total | **28** | **28** | **28** | **0** | **28** |

Two defects were fixed during consolidation, both real: the router now ranks by title coverage (R25b: R25 routing 6/15 → 15/15, R24 unchanged 13/13), and value-first column detection tolerates range rows such as `1-9`, which had made an otherwise correct 51-row TLS Alerts table look non-numeric.

## Then the independent check disagreed on 6 of 28

`verify_independent.py` re-derives every accepted record with a **regex `tr`/`td` scanner** — a second implementation that shares no parsing helpers with the chain.

**Agreement: 22/28.** The six disagreements are all the same class: *ambiguous across tables*.

| Registry | Records | Cause |
|---|---|---|
| Power State Sets | 3 | The page holds **two same-schema `Value/Name` tables** (IEEE1621: `0=off, 1=sleep, 2=on`; ACPI: `0=Reserved, 1=Reserved, 2=ON`). The chain picked one silently; the task set itself never disambiguated a table. |
| BOOTP Vendor Extensions and DHCP Options | 3 | The section slice leaks **neighbouring registries' tables** into the section; the regex verifier finds the same value in several tables. |

The first is a genuine defect in the task set and in the claims: `value_unique` is only checked *inside the chosen table*, never *across the section*. The second is a defect in section slicing: `id=…><h2` boundary detection is not reliable on pages whose sub-registries are laid out differently.

## What this means for M2

**The manifest is not yet an M2 artifact.** It reports 28/28; an independent implementation confirms 22. The gap is not in the values but in the *selection* steps the claims do not cover. To become M2-grade, the record needs at least:

1. a claim that the table choice is unique — same value, same schema, no competing table in the section;
2. a claim that the section boundary is verified (the identity text belongs to the routed registry), not inferred from a regex;
3. a second-implementation verifier run as part of the record, with its verdict stored alongside the judge's.

## What it does establish

- The chain can produce a complete, reviewable, hash-bound record for 28 paraphrased tasks across ten registries, with zero false accepts under its own parser.
- Independent re-derivation is cheap and immediately finds defects that the primary judge cannot see — the single most useful methodological result of this session.

## Limits

- Same author, same cache, one table shape; the second verifier is not an external authority.
- Power State Sets ambiguity is a task-construction error that should mark those three records as `DISPUTED`, not accepted; they are preserved here unchanged so the record shows the disagreement.
- No promotion: Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `manifest.json` | 28 records with claims, evidence, verdicts, judge results, limits |
| `independent-rederivation.json` | per-record agreement, 6 disputes with reasons |
| `run.py`, `verify_independent.py` | chain consolidation and the second implementation |
