# R23 — the full chain under paraphrase, with a claim ledger

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## What is different from R22

R22 ran the chain on requests that name their registry. R23 withholds the name: the request is the frozen R21 paraphrase, and the only vocabulary available is what the model produced earlier (no new model calls, no re-tuning).

A claim ledger now sits between extraction and acceptance. Evidence is emitted only if:

- the routed section heading's vocabulary is fully supported by the query terms (`heading_supported_by_query`),
- the value appears exactly once in the selected table (`value_unique`),
- the page digest is recorded (`source_pinned`).

Otherwise the arm must `HOLD_UNKNOWN`. The judge compares against R18's independently verified names.

## Results (20 value tasks, 5 registries, paraphrased requests)

| Metric | Value |
|---|---|
| Route top-1 correct | 16/20 = 0.80 |
| Evidence emitted | 12 |
| Evidence accepted by independent judge | **12/12 = 1.00** |
| **False accepts** | **0** |
| Abstentions | 8 (40%) |
| End-to-end pass rate (5 registries × 4 values) | 12/20 = 0.60 |

## Anatomy of the 8 abstentions

| Cause | Count | What happened |
|---|---|---|
| Route miss, caught by the value check | 4 | The `DNS OpCodes` paraphrase ("operation codes carried in DNS message headers") was routed to **RDMAP Message Operation Code** — a lexical trap. The section contained no matching value, so the chain abstained instead of inventing evidence. |
| Over-strict heading claim | 4 | `Extended DNS Error Codes` was located **correctly** and the value was right (`judge = PASS`), but the heading check required the token `code`, which the query vocabulary never contains. The chain abstained on correct evidence. |

So the ledger buys zero false accepts at the price of 40% abstention — and **half of that price is the gate being too strict, not the data being bad**.

## What this establishes

- The chain holds its safety property under paraphrase: when routing goes wrong, the value check stops it; nothing false was emitted.
- The remaining gap is a **calibration** problem, not a capability problem: the heading rule is a 0/1 support test, and 4 of 8 abstentions are false negatives.

## What it does not establish

- Small sample: 5 registries, 20 rows, one paraphrase set authored earlier.
- The gate threshold was not tuned; relaxing it on this same set would be post-hoc and is deliberately not done here.
- No promotion: Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `results.json` | per-task routing, claims, evidence, judge detail, stage counts, limits |
| `run.py` | paraphrase chain, claim ledger, acceptance gate, independent judge |

## Next

Pre-declare a graded support rule (e.g. ≥75% heading-token coverage with a unique value) and test it on **fresh** registries, not this set. If it removes the four false abstentions without admitting a false accept, the chain is ready to be wrapped in an evidence record per claim — the first artifact that could plausibly count toward M2.
