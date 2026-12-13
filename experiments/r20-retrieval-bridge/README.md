# R20 — does vocabulary bridging rescue open discovery?

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Question

R19 showed that a lexical router finds the right IANA registry 20/20 times when the request reuses the registry's name, but only 5/20 when the request is paraphrased. R20 asks whether cheap, index-derived vocabulary bridging closes that gap — on the **same 40 frozen requests**, with the **same exact-anchor definition of a hit**.

## Methods

| Method | What it adds | Deployable |
|---|---|---|
| `M0_baseline` | link-text tokens, no stemming (reproduces R19) | yes |
| `M1_stem` | light suffix folding (plural, -ies, -es, -ing, -ed) | yes |
| `M2_cooccur` | M1 + expansion from a co-occurrence table built inside the index (tokens sharing a registry title) | yes |
| `M3_ngram` | character 4-gram TF-IDF cosine over link text + anchor slug | yes |
| `M4_oracle` | expansion with the target registry's own tokens — **upper bound only, reads the answer** | no |

## Results (n = 20 per cell)

| Method | verbatim hit@1 | paraphrase hit@1 (95% CI) | paraphrase hit@5 |
|---|---|---|---|
| M0 baseline | **20/20 = 1.00** | **5/20 = 0.25** [0.11, 0.47] | 7/20 |
| M1 stem | 19/20 = 0.95 | **7/20 = 0.35** [0.18, 0.57] | 8/20 |
| M2 cooccur | 17/20 = 0.85 | 7/20 = 0.35 [0.18, 0.57] | 8/20 |
| M3 ngram | 16/20 = 0.80 | 3/20 = 0.15 [0.05, 0.36] | 6/20 |
| M4 oracle (upper bound) | 19/20 | **15/20 = 0.75** [0.53, 0.89] | 19/20 |

## What the numbers say

1. **Stemming is the only bridging that helps, and it helps a little.** It fixes exactly two paraphrases (`syslog Message Facilities`, `syslog Message Severities`) and breaks one verbatim request. Two flips out of twenty is not a detectable improvement at this n (paired sign test p ≈ 0.5); it is a direction, not a result.
2. **Index-derived co-occurrence adds nothing on top of stemming** and costs 2–3 verbatim hits: the index's own vocabulary is too small to encode synonymy.
3. **Character n-grams are worse on both levels.** Morphological fuzziness is not the problem.
4. **The ceiling is lexical knowledge, not the ranking function.** Give the router the target's own vocabulary (`M4`) and paraphrase hit@1 jumps from 0.25 to 0.75 with hit@5 at 0.95. The ranking machinery was never the bottleneck; the missing piece is knowing that "reason phrases" belongs to "HTTP Status Codes" and "facility numbers" to "syslog Message Facilities".

## Conclusion

No deployable word-level bridge closes the R19 gap. Closing it requires an external synonym/alias source or a model in the retrieval loop. That is now a measured requirement rather than an assumption — and it is the component that R12–R16 silently replaced with curated catalogs.

## Limits

- 20 paraphrase requests, authored by the same agent that wrote the routers; difficulty may be mis-estimated in either direction.
- One channel, one index snapshot (`index_sha256` in `results.json`), one language.
- `hit@k` measures registry location only — no value extraction, no claim binding, no cost model.
- M4 reads the target name and is not a method; it exists to bound what vocabulary knowledge could buy.
- No promotion: Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN, absolute NOT_DEMONSTRATED.

## Files

| File | Contents |
|---|---|
| `tasks.json` | 40 frozen requests derived from R19, with target anchors (hash in `results.json`) |
| `results.json` | per-request hits for all five methods, summaries, CIs, limits |
| `run.py` | index fetch, routers, evaluation |
