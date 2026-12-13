# R28 — a model as the independent verifier

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## Why

R27 closed the mechanical gap: a second *code* implementation agreed 25/25. But both implementations share one author, one cache and one reading of the page. The strongest independence available locally is a **different reader**: a model that sees the table text but never the expected name, the chain's answer, or the verdict.

## Design

- 25 accepted records from the R27 v2 manifest, split into three packets (9/8/8).
- Each item gives the verifier: registry name, requested value, name column, and the pipe-separated rows of every table in the section (first row is the header).
- **Withheld:** the expected name, the chain's found name, the verdict, and any hash.
- Instruction: read the value's row, return the name in the given column; return `AMBIGUOUS:` if several rows disagree, `NOT_FOUND` if no row maps it.
- Three independent model sessions (`deepseek-flash`), no shared context, no tool access to the pages themselves.

## Result

| Check | n | agree | rate |
|---|---|---|---|
| Model verifier vs chain record | **25** | **25** | **1.000** |

Zero `AMBIGUOUS`, zero `NOT_FOUND`, zero disagreements. Every name was re-derived independently from the table text alone.

## What this adds to the M2 question

The evidence record now has three independent re-derivations on the same 25 accepted records:

| Layer | Method | Agreement |
|---|---|---|
| Primary judge | chain's own parser | 25/25 (by construction) |
| Second implementation | different code, same author | 25/25 (R27) |
| Different reader | model, answer withheld | **25/25** (R28) |

That is about as far as local independence can go. It does **not** make the record externally accepted: all three readers share the same cached bytes, the same task set and the same author's framing of what counts as a name column.

## M2 readiness — final local assessment

**Mechanically sufficient, formally blocked.**

Sufficient: pinned source with SHA-256, exact row, a claim ledger whose entries can be false, explicit `DISPUTED`/`REJECTED` outcomes with reasons, and three re-derivations that agree.

Blocked, and not by anything this machine can fix:

1. **External independence.** Three local readers are not an external adjudicator. M3/M2 acceptance requires a party that did not build the chain.
2. **Scope declaration.** The 25 facts are IANA registry rows; writing them as M2 evidence widens the claim unless a scope statement is signed off.
3. **Semantic layer.** The record proves a table lookup, not that the user's question meant that lookup; licence/security/integration conclusions are plausibly N/A here but must be stated explicitly, not assumed.
4. **Human authorization.** M5 remains `NOT_GIVEN` and cannot be synthesised.

## Files

| File | Contents |
|---|---|
| `packet.json`, `packet-part{1,2,3}.json` | answer-withheld verification packets |
| `verdicts-part{1,2,3}.json` | raw model output, unedited |
| `comparison.json` | per-record agreement, 25/25 |
| `compare.py` | merge and compare |
