# R21 — model-in-the-loop query expansion

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Question

R20 established that no cheap lexical bridge closes the R19 vocabulary gap: stemming moved paraphrase hit@1 from 0.25 to 0.35, and an oracle that hands over the registry's own vocabulary reached 0.75. R21 replaces the oracle with a **model**, on the same 40 frozen requests, with the same router, index and hit definition.

Only one thing changes: the query terms. The model sees request text only — no targets, no URLs, no registry names.

## Method

- Expander: `deepseek-flash`, 4–8 lowercase registry-title terms per request, written to `expansions.json` (hash recorded).
- Router: unchanged IDF-weighted binary token overlap over the IANA index link texts; hit = exact anchor URL.
- Weighting pre-declared: expansion terms at 1.0 (primary) and 0.8 (sensitivity).

## Results (n = 20 per cell)

| Method | verbatim hit@1 | paraphrase hit@1 (95% CI) | paraphrase hit@5 | overall /40 |
|---|---|---|---|---|
| M0 baseline | **20/20 = 1.00** | 5/20 = 0.25 [0.11, 0.47] | 7/20 | 25 |
| M1 stem | **20/20 = 1.00** | 7/20 = 0.35 [0.18, 0.57] | 8/20 | 27 |
| M2 model (w=1.0) | 16/20 = 0.80 | **14/20 = 0.70** [0.48, 0.86] | **19/20** | **30** |
| M2 model (w=0.8) | 16/20 = 0.80 | 14/20 = 0.70 [0.48, 0.86] | 16/20 | 30 |
| M4 gated (subset test) | **20/20 = 1.00** | **14/20 = 0.70** [0.48, 0.86] | 19/20 | **34** |
| M3 oracle (upper bound) | 20/20 = 1.00 | 16/20 = 0.80 [0.58, 0.92] | 20/20 | 36 |

Paired against stemming, on paraphrase: **8 fixed, 1 broken, net +7**.

## Reading

1. **The model closes most of the gap.** Paraphrase hit@1 goes 0.35 → 0.70 against an oracle ceiling of 0.80, and hit@5 reaches 19/20. Roughly 75% of the gap that word-level tricks could not touch is recovered by vocabulary alone.
2. **It is not free: expansion costs verbatim accuracy.** Exact-name requests fall from 20/20 to 16/20, because added terms pull sibling registries up. Net over all 40 requests is +3 (27 → 30), not +14.
3. **The expansion penalty is a routing problem, and a trivial router fixes it.** A pre-retrieval subset test — "do all content tokens of the request already appear together in some registry title?" — decides whether to expand. It fires on all 20 verbatim requests and on none of the paraphrases, giving **verbatim 20/20 and paraphrase 14/20: 34/40 overall**, against the oracle ceiling of 36/40 and the stemmed baseline of 27/40. No extra model call, no tuning, no verbatim loss.
4. **No prompt sensitivity was explored.** One model, one prompt, one weight pair.

## What this changes for the project

This is the first measured improvement in this session that is not a feature delta: the comparison arm has the same transport, the same router and the same budget; only the query terms differ, and the model never saw the answers. It supplies the component that R12–R16 replaced with curated catalogs.

It still does not touch M3: locating the right registry is not an independently accepted task outcome, and no promotion follows. Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `requests.json` | 40 request texts, targets withheld (hash in results) |
| `expansions.json` | model output verbatim (model id + hash in results) |
| `results.json` | per-request hits for all methods, summaries, CIs, paired flips, limits |
| `run.py` | index fetch, routers, evaluation |

## Next

1. Add a pre-retrieval gate that predicts "the request already names its target" and skips expansion; measure on this same frozen set.
2. If that holds, move from *locating* a registry to *extracting and binding* a value — the step R18 and R19 both stopped short of.
