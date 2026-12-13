# R27 — evidence record v2: the independent check now passes

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## What R26b broke, and what changed

R26b's second implementation agreed on only 22 of 28 records. All six disputes were *table ambiguity*: the chain picked a table silently. Three changes follow, each traceable to that finding:

| Change | Why |
|---|---|
| **Section boundary by `<div>` depth** | Every IANA registry is its own `<div class=registry id=…>`; closing it by depth matching stops neighbouring registries from leaking into the section (the BOOTP/DHCP disputes). |
| **New claim `table_choice_unique`** | The requested value must map to exactly one name **across every candidate table in the section**, not just inside the chosen one. |
| **New verdict `DISPUTED`** | Records that fail the new claim are preserved with the competing names, instead of being accepted silently. |

## Result on the same 28 tasks

| Set | n | accepted | correct | disputed | rejected |
|---|---|---|---|---|---|
| R24 | 13 | 13 | 13 | 0 | 0 |
| R25 | 15 | 12 | 12 | **3** | 0 |
| total | 28 | **25** | **25** | **3** | 0 |

Routing 28/28. The three disputed records are exactly the Power State Sets tasks: that page carries two same-schema `Value/Name` tables (IEEE1621 `0=off,1=sleep,2=on`; ACPI `0=Reserved,1=Reserved,2=ON`), so no single name can be claimed without a table selector the task never provided.

## Second implementation: 25/25

`verify_r27.py` re-derives every accepted record by splitting the page on registry-div markers and scanning rows with regex — no shared helpers. **Agreement 25/25, zero disputes**, against 22/28 in R26.

The disputed three are not checked by the verifier by construction: they are already refused.

## M2 readiness — assessment

The record now carries what a claim-specific M2 artifact needs mechanically:

- an exact pinned source (page URL, anchor, SHA-256) and the exact row,
- a claim ledger whose every entry can be false and was checked,
- explicit refusal with a reason when the claims do not hold (`DISPUTED`, `REJECTED`),
- a second implementation that re-derives and, in R26, actually caught a defect.

**It is still not writable into M2**, for three reasons that are not mechanical:

1. **Independence is simulated, not real.** Both implementations share the author, the cache and the same reading of the page. A genuinely independent verifier is external.
2. **Scope is undeclared.** These are 28 facts from official IANA registry tables; writing them as M2 evidence would silently widen the claim.
3. **The claim is structural, not semantic.** The record proves "this page's table maps 451 to this phrase"; it does not prove what the requesting user meant by their question, nor any licence/security/integration conclusion (which for registry data is plausibly N/A but must be stated, not assumed).

## Next step that is still inside local reach

Use a model as the second verifier — a different agent reading the same cached fragments and judging each record without seeing the chain's answer. That is a materially stronger independence test than a second script, and it can be run here. Beyond that, the remaining gap is external acceptance, which needs a human.

## Limits

- Same tasks and author; 28 records; one table shape family.
- The second implementation is different code, not a different authority.
- No promotion: Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `manifest-v2.json` | 28 records with the extended claim ledger, `DISPUTED` verdicts and evidence |
| `independent-check.json` | second-implementation re-derivation, 25/25 agreement |
| `run.py`, `verify_r27.py` | chain and the independent checker |
