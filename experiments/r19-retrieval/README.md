# R19 — retrieval yield over the real IANA registry index

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Question

R13–R16 could only work when the answer's locator was already known (a curated catalog, a pinned path, a given repository). That was never treated as a finding — it was treated as scope narrowing. R19 asks the question directly:

> Given a natural-language need, can a deterministic router find the right registry among the **2,857 links** of the official IANA index, without the name being handed to it?

No model, no embeddings, no query expansion, no network calls beyond the index itself.

## Setup

- Channel: `https://www.iana.org/assignments` (2,861 links, 2,857 unique, 643 unique paths).
- 20 target registries with exact anchor URLs, frozen before the run.
- 40 requests: 20 **verbatim** (the registry name appears in the request) and 20 **paraphrase** (the registry is described, not named).
- Two routers, same IDF-weighted token-overlap scoring:
  - `name_only` — scores the visible link text.
  - `fielded` — scores link text plus anchor slug and page path.
- Metrics: hit@1 / hit@3 / hit@5 against the exact anchor URL.

## Results

| Router | Level | hit@1 | hit@5 | hit@1 95% CI |
|---|---|---|---|---|
| name_only | verbatim | **20/20 (1.00)** | 20/20 | [0.84, 1.00] |
| name_only | paraphrase | **5/20 (0.25)** | 7/20 | [0.11, 0.47] |
| fielded | verbatim | 19/20 (0.95) | 20/20 | [0.76, 0.99] |
| fielded | paraphrase | **5/20 (0.25)** | 7/20 | [0.11, 0.47] |

Two details matter more than the headline:

1. **All five paraphrase hits are vocabulary accidents.** They are exactly the paraphrases that kept the distinctive words: "Extended DNS Error Codes", "TLS Cipher Suites", "syslog Version Values", "TLSA Certificate Usages", "BRSKI Well-Known URIs". Where the paraphrase actually paraphrased, the router returned neighbours: HTTP status codes → *Returned Message Element Reason*; DNS RCODEs → *Status Codes (DNS Update Mobility Option)*; Media Types → *Precondition Types Used with SIP*.
2. **Adding path/anchor tokens hurts.** `fielded` is slightly worse on verbatim (19/20 vs 20/20): path tokens such as `dns-parameters` add noise that pulls sibling registries up.

## What this establishes

- The IANA index is a genuine open-discovery channel with 2,857 entry points, and exact-name lookup on it is essentially solved (1.00 [0.84, 1.00]).
- **Vocabulary mismatch, not verification, is the binding constraint.** Top-1 falls from 100% to 25% the moment the request stops reusing the registry's own name; top-5 only reaches 35%.
- This is the missing explanation for R12–R16: whenever a round faced a request that did not name its source, the only way to proceed was to hand it a catalog or a locator. That is why every "general research" round collapsed into scope-narrowing.

## What this does not establish

- Only one channel, one router family, 20 targets; paraphrase authored by the same agent that wrote the routers, so the difficulty may be mis-estimated in either direction.
- hit@k measures registry *location* only — no value extraction, no claim binding, no cost beyond the index fetch.
- No promotion: locating a registry is not capability evidence. Champion, M1–M4 and M5 are unchanged.

## Next

The gap is a retrieval component that can bridge vocabulary: query expansion from the request's own terms, a synonym/alias table built from the index itself, or accepting a language model in the loop. That is the component every prior round silently assumed away. It should be built and measured on this same frozen task set before any further promotion work.
