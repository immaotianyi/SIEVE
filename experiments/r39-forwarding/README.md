# R39 • Recovering static evidence from continued and forwarded signatures

[Diagnosis](diagnostic.json) · [Contract](contract.json) · [Declared predictions](predictions.json) · [Fresh observations](observed.json) · [Scores](scores.json) · [Additional baseline headroom](headroom.json)

The previous parser converted a backslash followed by a newline into an invalid backslash followed by spaces. A second gap was a wrapper that forwarded the caller's keyword to a constructor. The experimental reader preserves signature newlines and recognizes a restricted straight-line shape with one local constructor. It does not follow arbitrary calls or infer unconditional support from a catch-all parameter. The candidate is opt-in research code. No default policy changed.

| Cohort | Original | Diagnostic | Wrong definite answers | Remaining unknown |
|---|---:|---:|---:|---|
| R38 regression, answers previously known | 5/8 | 7/8 | 0 | K8 |
| Additional calls, predictions sealed before observation | 2/6 | 5/6 | 0 | N2 |

K5 and K7 were recovered without losing any previously correct answer. On the additional calls the new rules resolved N1, N3, N4. N4 rejects an argument already supplied by the wrapper. The concrete default decoder rejected `sort_keys` for both K8 and N2. Its dynamically selected class remains outside the static rule. The runtime result is recorded separately from the unknown static prediction. Future work should test explicit caller-supplied factories and non-default dispatch under a new contract.

Eight negative-control groups passed. All six control calls succeeded and the six keyword invocations gave definite answers. The new `difflib` pair was correct in both versions. All observed improvements were in previously inspected modules. There is no evidence here of a gain on a previously unseen module. Inputs are shared, results are correlated and the tasks are author-selected. Neither group supports a full-version promotion. The preflight allows at most 4/6 strict wins on the additional baseline and requires 5. The original sealed R38 record is unchanged.

## Reproduction boundaries

The contract was frozen in `4d36d6d0b6d954852c9cc5afb8c19d452974f90e`, code in `12ecf5d20aa71180c01bbed39d422241cf023616`, and predictions in `6715f31871e2803c79f3bf50a10ce8989d1d96c5`. The public seal matched the local digest before observation. Cost was 15/16 logical units including one new manual request, four local manual reuses, five local source reads, control suite, sealing, isolated observation, scoring and preflight. The Linux Exchange recorded the incomplete coverage. No hosted models, package installs or third-party runtime downloads. Caching below the connector and total human or monetary cost remain unknown.

For a fresh reproduction use the code commit in a disposable checkout on the same Linux CPython 3.12.16 build. Run `python3 -B -m unittest -v test_forwarding` from this directory. Prepare the R38 manual input directory as described in [R38](../r38-runtime-reference/README.md), add the exact [difflib.rst](https://github.com/python/cpython/blob/0fb18b02c8ad56299d6a2910be0bab8ad601ef24/Doc/library/difflib.rst) and the new manual receipt under `difflib`. Run `python3 -B run.py seal INPUT_DIR`. Preserve the new prediction SHA-256 before `python3 -B run.py observe SHA256`, then `python3 -B run.py score SHA256`. These outputs are exclusive creates. The published test set is now development material.
