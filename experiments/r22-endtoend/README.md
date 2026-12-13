# R22 — end-to-end: question → located registry → bound value

**Status:** executed 2026-12-13, local only. Not pushed, nothing promoted.

## What was built

A full chain from a question to a hash-bound evidence record:

1. **Route** — score the official IANA index (2,857 links) with the R21 router and take the top anchor.
2. **Locate** — fetch the page, cut the registry *section* at that anchor (up to the next registry heading), parse every table in it.
3. **Extract** — find the row whose numeric column equals the requested value; take the first alphabetic cell as the name.
4. **Bind** — emit `{page_url, anchor, page_sha256, table_sha256, row, value, name}`.
5. **Judge** — independently re-fetch the page, re-derive the value, and verify both the page hash and the value.

Two implementation details mattered and are worth keeping: the first table after an anchor is a *registration-procedures* summary, not the registry (taking it produced 16 `ROW_MISS`); the correct behaviour is to scan the whole section and take the table that actually contains the value.

## Results (20 value tasks, 5 registries)

| Metric | Value |
|---|---|
| Routing accuracy (top-1 anchor correct) | **20/20 = 1.00** |
| End-to-end bound evidence accepted by the judge | **20/20 = 1.00** |
| Failure stages | none (`BOUND` 20) |

Example evidence record:

```json
{"page_url": "https://www.iana.org/assignments/dns-parameters",
 "anchor": "dns-parameters-4",
 "page_sha256": "00acb117…",
 "table_sha256": "38f69632…",
 "row": ["UID", "101", "", "IANA-Reserved", "", ""],
 "value": 101, "name": "UID"}
```

## What this establishes

The mechanical half of the pipeline works: given a registry name, the system can navigate the official index, isolate the right registry section, pick the right table, extract the right row, and emit evidence that an independent re-fetch reproduces byte-for-byte. That is the "claim → pinned source → verified value" link that M2 requires, in executable form.

## What it does not establish

- **No discovery.** The requests name their registry; R21 covers routing under paraphrase (0.70 hit@1 with the gate), and the two have not yet been run as one chain on paraphrased requests.
- **Narrow shape coverage.** Five registries, 20 rows, HTML `Value/Name` tables; CSV-only or nested tables are untested.
- **Shared parser family.** The judge re-derives with the same table logic, so a systematic parser error could survive both sides.
- **No promotion.** Binding a value is a working chain, not evidence of research quality or selection superiority. Champion DESF 0.3.1-preprod, M1–M4 PARTIAL, M5 NOT_GIVEN.

## Files

| File | Contents |
|---|---|
| `results.json` | per-task routing, evidence records, judge detail, stage counts, limits |
| `run.py` | index routing, section cutting, table selection, extraction, independent judge |

## Next

Run the chain on the 20 **paraphrased** requests (R21 vocabulary, no registry name) to measure end-to-end under real paraphrase, then attach a claim ledger with required claims and counterevidence — the point where the chain becomes an M2 artifact rather than a parser demo.
