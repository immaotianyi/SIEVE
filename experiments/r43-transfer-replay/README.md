# R43 • Verifying a negative transfer result offline

[Native test results](results.json) · [GitHub Actions](https://github.com/immaotianyi/SIEVE/actions/runs/49429047858)

Run `./sieve --verify-evidence` from the checkout with Python 3. Exit code 0 means the archived records agree. The recorded result **transfer_passed = false** is required for this archive. A changed verdict fails the check.

| Group | Calls | Baseline correct | Diagnostic correct | Diagnostic unknown |
|---|---:|---:|---:|---|
| R38 regression | 8 | 5 | 7 | K8 |
| R39 additional | 6 | 2 | 5 | N2 |
| R42 module transfer | 8 | 4 | 4 | T5, T6, T7, T8 |

The verifier checks the [original 28 digests](../r40-replay/manifest.json) and [nine further digests](manifest.json) separately. The original [replay boundaries](../r40-replay/README.md) remain. For R42 the verifier binds manual receipts to modules and the pinned documentation revision, checks the runner and prediction hashes, reconstructs the grades, groups recovered and lost answers, and checks the threshold and decision. Two gains in pprint count as one improved module. Both heapq regressions must be reported.

This is a reproducibility check of local records. It does not download source bytes, import the experimental classifiers, call the studied APIs, repeat Linux measurements on a Mac, or provide a signature from an independent evaluator. R42 stores error messages, so the exception class remains an assertion of the frozen recorder. Treat the repository revision as the trust anchor.

Run `python3 -B evaluation/test_verify_runtime.py` for mutation tests and see the [full experiment](../r42-module-transfer/README.md) for details.
