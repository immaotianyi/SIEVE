# R42 • Transfer to four additional standard-library modules

**The transfer criterion failed.** Across eight new calls, the original and diagnostic methods each got four right and abstained on four. Neither gave a wrong definite answer. Two new correct predictions came from the same module. Both previously correct answers on another module were lost. The diagnostic stays opt-in.

[Contract](contract.json) · [Predictions](predictions.json) · [Calls](observed.json) · [Baseline](baseline.json) · [Preflight](headroom.json) · [Scores](scores.json) · [Decision and costs](decision.json)

| Paired calls | R38 correct | R39 correct | What changed |
|---|---:|---:|---|
| T1–T2 · pprint.pformat | 0/2 | 2/2 | The new manual reader recovered a continued declaration on lines 115–116. |
| T3–T4 · plistlib.dumps | 2/2 | 2/2 | Both routes agreed throughout. |
| T5–T6 · calendar.month | 0/2 | 0/2 | Both source checks abstained. The runtime rejection for T6 named TextCalendar.formatmonth. |
| T7–T8 · heapq.merge | 2/2 | 0/2 | The manual still gave definite answers. The stricter source check no longer credited the definition at lines 316–394. |

There were two wins, two regressions and four ties. The field `changed_modules` counts modules with a newly correct answer. One qualified, two were required. The baseline leaves at most four wins against a six-win threshold. No increase in net coverage or support for a policy change.

## Interpretation

The manual fix appears useful beyond the original modules. A stricter binding check can discard relevant local definitions. The rows localize the loss to the source channel but do not identify which binding rule caused it. Blindly preferring the more permissive answer could accept a shadowed definition. Keep the original comparison intact. A subsequent investigation can isolate specific binding checks with controlled counterexamples.

## Reproduction

[Both rules were fixed](https://github.com/immaotianyi/SIEVE/commit/2e06766ec54032167bafaa15d13666c6f28e4872). Eight synthetic guards passed. The [prediction commit](https://github.com/immaotianyi/SIEVE/commit/58efeff39d7116d8d530eab25061262c2eca745a) was fetched back and its SHA-256 checked before any reference calls. On Linux CPython 3.12.16 all clean controls succeeded. The keyword variations gave four YES and four NO outcomes. Both the control and probe fully consumed each iterator. Measurements cover call completion only. The task author selected the modules and pairs, and the local source and runtime share an implementation. Cache effects and total monetary cost are unknown.

For a read-only score check, run from this directory with Python 3.

```sh
python3 -B -m unittest test_transfer
python3 -I -S -B transfer.py verify c1bb57a371b2b0a1996d3dc350ecd4e2492e777bf2da1beb8498292f4cbb3bc2
```

To repeat acquisition use a disposable checkout at the recorder commit and the same Linux interpreter. Supply four pinned manual files and a receipts.json mapping from each module to its manual receipt as recorded in predictions.json. Use the R38 [input convention](../r38-runtime-reference/README.md). Run `python3 -I -S -B transfer.py seal INPUT_DIR`, publish the new seal and verify it before the `observe SHA256` and `baseline SHA256` stages. Run the repository preflight on baseline.json and save its output to headroom.json. Exit 2 indicates a blocked comparison. Use `report SHA256` only for this predeclared diagnostic. All produced records are exclusive creates. These probes are now disclosed regression material.
