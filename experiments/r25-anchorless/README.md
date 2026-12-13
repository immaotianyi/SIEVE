# R25 — anchor-less fallback claim on a third fresh set

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Hypothesis

R24's single failure came from a page-level registry with no section anchor: the chain picked up the heading `Contact Information` and rejected correct evidence. The proposed fix was a **fallback identity source** — use the page `<title>` when the registry has no anchor — with everything else unchanged.

**Pre-declared before the run:** both rules require a unique value, the requested name column present in the table header, and ≥75% of identity tokens supported by the query. They differ only in where identity comes from:

| Rule | Identity source |
|---|---|
| `no_fallback` | section heading only (R23/R24 behaviour) |
| `fallback` | section heading if anchored, page `<title>` if page-level |

## Fresh set

Five registries never used in R18/R22/R23/R24: **Power State Sets** (the only page-level one), Address Family Numbers, TLS Alerts, RADIUS Attribute Types, BOOTP Vendor Extensions and DHCP Options. 15 value tasks, paraphrased requests with freshly generated model vocabulary.

## Results

| Rule | accepted | correct | false accepts | abstained | false abstentions | pass |
|---|---|---|---|---|---|---|
| no_fallback | 3 | 3 | **0** | 12 | 3 | 0.20 |
| fallback | 6 | 6 | **0** | 9 | **0** | 0.40 |

**The hypothesis is confirmed on its own terms:** the fallback doubles acceptance by recovering all three page-level tasks (coverage 1.00, judge PASS) and removes every false abstention, without admitting a single false accept.

## What the fresh set exposed instead

Routing collapsed on this set: **top-1 accuracy 0.4 (6/15)**. R24 sat at 1.00 because its registries were in the same list the R21 vocabulary had been developed against. Three distinct failure shapes:

| Case | What happened |
|---|---|
| `Address Family Numbers` | Routed to `multicast-addresses#multicast-addresses-13`. The wrong section **still contained matching values**, so extraction succeeded and produced plausible names. Only the identity claim (coverage 0.40) stopped it — this is the nearest thing to a false accept observed so far. |
| `TLS Alerts` | Routed to `perc#perc-dtls-tunnel-message-types`; no matching value, abstained. |
| `RADIUS Attribute Types` | Routed to `radius-types#radius-types-27` — **same page, adjacent section**. Coverage 0.75 passed, extraction failed, abstained. The anchor slugs `radius-types-2` and `radius-types-27` are nearly identical once tokenised, so the router cannot tell sibling sections apart. |

## Conclusions

1. **Fallback claim validated.** Page-level registries are no longer a structural blind spot.
2. **Routing does not generalise yet.** 1.00 on the vocabulary's home registries, 0.40 on fresh ones — the model vocabulary was registry-specific, not general.
3. **Anchor-slug tokens are a routing hazard.** Sibling anchors differing only by a numeric suffix must be discriminated by section heading, not by URL token.

## Limits

- 15 tasks, five registries, one page-level case; same author; τ not tuned.
- The judge shares the parser family with the chain.
- No promotion: Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `tasks.json` | 15 fresh tasks with raw official rows, name columns, anchors and identity text |
| `requests.json` / `expansions.json` | paraphrased requests and separately generated model vocabulary |
| `results.json` | per-task route, identity coverage, claims, judge, retry counts |
| `build_tasks.py`, `run.py` | task construction, chain with both rules, disk cache, bounded retries |
