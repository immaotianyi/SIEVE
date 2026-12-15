# R38 • Keyword compatibility on one installed runtime

**Reference feasibility passed. Complete coverage failed.** All 8 control and keyword pairs had a definite observed outcome. Five predictions agreed. Three were unknown. No wrong definite predictions were observed. This is a test of whether a specific call completes. It says nothing about its semantic correctness.

[Contract](contract.json) · [Sealed predictions](predictions.json) · [Observed calls](observed.json) · [Scores](scores.json) · [Headroom](headroom.json) · [Decision](decision.json)

| ID | Input capability | Manual | Local source | Sealed | Observed | Score |
|---|---|---|---|---|---|---|
| K1 | base64.b64decode / validate | YES | YES | YES | YES | PASS |
| K2 | base64.urlsafe_b64decode / validate | NO | NO | NO | NO | PASS |
| K3 | statistics.quantiles / method | YES | YES | YES | YES | PASS |
| K4 | statistics.median / method | NO | NO | NO | NO | PASS |
| K5 | textwrap.shorten / placeholder | UNKNOWN | UNKNOWN | UNKNOWN | YES | UNKNOWN |
| K6 | textwrap.indent / predicate | YES | YES | YES | YES | PASS |
| K7 | json.dumps / sort_keys | UNKNOWN | YES | UNKNOWN | YES | UNKNOWN |
| K8 | json.loads / sort_keys | UNKNOWN | UNKNOWN | UNKNOWN | NO | UNKNOWN |

A catch-all parameter can forward valid options or propagate an error from another constructor. K5 and K8 go in opposite directions. Treating forwarding as universal support would have introduced an incorrect positive. K7 needs separate investigation of the directive and its linkage. Future work should preserve the three counterexamples and use new inputs for any generalization claim.

## Evidence and cost

The [exact manual revision](https://github.com/python/cpython/tree/0fb18b02c8ad56299d6a2910be0bab8ad601ef24/Doc/library) was resolved via tag and annotated tag object. Four manual reads were requested independently of four static local reads. The two routes differ in release and representation. They share CPython provenance. A third, isolated process performed the executable checks only after the public prediction digest was reread. The grade function and task set were authored here. Runtime behavior is observable independently of predictions, but it is not external semantic acceptance.

The Linux session ran `./sieve start experiments/r38-runtime-reference/exchange-task.json` and finished with all four requirements represented. Its private ledger stays outside Git. The 15 logical operations count two tag reads, one control suite, four manual reads, four local source reads, one seal, one isolated runtime batch, one scoring batch and one headroom invocation. The runtime batch made 8 control and 8 keyword calls. Public repository maintenance and local packaging are outside the task action denominator. Request caching, transport retries below the connector, total tokens, money and human time are unknown.

## Reproduction

Use a clean disposable checkout with Linux CPython 3.12.16. Check the interpreter hash and source hashes before comparing across machines. No downloaded source needs to be executed.

1. From this directory run `python3 -B -m unittest -v test_reference`. These tests check protocol guards without executing the eight cases.
2. To reproduce acquisition, use a new checkout of `001bbd125b21e9c2a69227c20e67839ef6a28bd6`. Supply a private input directory containing the four exact RST files and `receipts.json`, a map keyed by module to its manual record from a fresh read (repo, path, commit, blob, bytes, elapsed_ms). Use `python3 -B run.py seal INPUT_DIR`. Compare rows and source identities. Timings affect the overall digest.
3. Preserve the new predictions before observing. Use the SHA-256 of the preserved predictions file for `python3 -B run.py observe SHA256` and `python3 -B run.py score SHA256`. The commands refuse existing output files. At the repository root run `python3 -B -m sieve_live.preflight experiments/r38-runtime-reference/outcomes.json`. Exit 2 is expected when no possible challenger can win 70% of the pairs.
4. Do not treat reproduction on these disclosed inputs as a fresh holdout.
