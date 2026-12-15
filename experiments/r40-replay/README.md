# Offline verification of R38 and R39

Run `./sieve --verify-evidence` from a checkout on macOS or Linux. It needs the Python 3 standard library only. It does not create a SIEVE session or contact external services. A successful check exits 0 and prints the counts and unresolved IDs. Missing records, unexpected bytes or inconsistent grades stop the check with a nonzero exit.

The [pinned manifest](manifest.json) covers the prior contracts, programs, input receipts, prediction and observation records, grades and decisions. The [separate verifier](../../evaluation/verify_runtime.py) does not import the original predictors or score functions. It checks the seals, task identities, control results, exception attribution, agreement across document and source, prior channel receipts, grade vectors, thresholds, unresolved rows and lack of promotion. The [negative controls](../../evaluation/test_verify_runtime.py) include in-memory edits after the digest check to exercise the logic separately.

The original recordings describe Linux CPython 3.12.16. Verifying them on macOS checks the records and arithmetic, not the runtime behavior of a Mac interpreter. R39 stored an error message without a separate exception-class field. The verifier can recheck the named keyword and message but cannot reconstruct the exception class independently. Neither verifier nor manifest authenticates the maintainer, unarchived file bytes, independence of labels, actual elapsed time, or general research quality.

For new experiments add a versioned record and verifier. Keep the original pinned files unchanged. The diagnostic extractor lives alongside existing code and does not change the runtime default.
