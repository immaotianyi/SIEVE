# R18 — evidence-binding granularity under controlled faults

**Status:** executed 2026-12-13, local only. Not pushed, not promoted, no axis changed.

## Why this experiment exists

R13–R17 all compared "our version" against "a version that lacks our feature". Every win was therefore a feature delta: it showed a correction works, never that the *choice* is better. R18 removes that confound on the axis where the method makes a real claim — **how tightly a claim is bound to a specific source**.

Transport, parsing, redirects, candidate pool, budget and judge are identical across arms. The only variable is the granularity at which a candidate table's identity is checked before its value is used as evidence:

| Gate | Accepts a candidate table when |
|---|---|
| `no_gate` | it maps the requested value (first match wins) |
| `url_gate` | it maps the value **and** the URL matches the requested source |
| `heading_gate` | it maps the value **and** the table's registry heading matches the requested registry |

## Task construction (20 tasks, controlled faults)

Three official sources are parsed: IANA DNS parameters (6 registries), IANA HTTP status codes, IANA protocol numbers CSV. Every task asks for the name registered for a value and ships **two candidate tables**:

- **10 × A_cross_page** — the decoy is a registry on a *different* official page that shares the value (e.g. protocol 6 = TCP vs RR type 6 = SOA).
- **10 × B_sibling_table** — the decoy is a *sibling registry on the same page* (e.g. CLASS 1 = IN vs RR type 1 = A).

Faults are seeded, not natural: EVALUATION.md treats controlled faults as a narrow diagnostic only. The requested registry is named in every task, so discovery is removed and only verification is measured.

## Results

`decoy_first` — the plausible-but-wrong table is offered first:

| Gate | correct | false accept | FA rate (95% CI) | coverage |
|---|---|---|---|---|
| no_gate | 0/20 | **20** | **1.00** [0.84, 1.00] | 0.00 |
| url_gate | 10/20 | **10** | **0.50** [0.30, 0.70] | 0.50 |
| heading_gate | 20/20 | **0** | **0.00** [0.00, 0.16] | 1.00 |

`url_gate` catches **all 10 cross-page faults** and **none of the 10 same-page faults**. Source identity at URL granularity is blind to sibling registries that live on the same official page — the same class of failure as R16 E03, where a language-region table was accepted as an IP protocol registry.

`correct_first` — the right table is offered first: every gate returns 20/20. The gate protects against ordering, not against poor selection.

`decoy_only` — the right table is unavailable: `no_gate` false-accepts 20/20, `url_gate` 10/20, `heading_gate` abstains 20/20. The strict gate converts false acceptance into abstention, which is the safe direction, at the cost of coverage when the correct source cannot be found.

Cost: `no_gate` examines 1.0 candidates per task, `url_gate` 1.5, `heading_gate` 2.0.

## What this establishes / does not

- **Establishes:** for cross-registry evidence, binding at document granularity is insufficient; table/registry granularity is the minimum that rejects same-page sibling confusions. This is a concrete M2 design requirement, not a superiority claim.
- **Does not establish:** that the strict gate improves real research outcomes. The faults are seeded, the registry is named, the candidate pool is guaranteed to contain the correct table in two of three orders, and no real discovery is involved.
- **Does not promote anything.** Champion, M1–M4 and M5 are unchanged.

## Files

| File | Contents |
|---|---|
| `tasks.json` | 20 frozen tasks, source pages, parsed table inventory (hash recorded in results) |
| `results.json` | per-row traces, summaries, CIs, provenance, limits |
| `run.py` | driver (three gates × three orders) |

## Next

The coverage cost only appears when the correct source is absent (`decoy_only`). A real-task version would need open discovery of the correct table, which is exactly where the previous rounds collapsed. That is the next thing worth building, not another gate variant.
