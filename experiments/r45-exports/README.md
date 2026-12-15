# R45 • Checking wildcard exports before trusting a declaration

A wildcard import can shadow a local definition. R39 abstained for every affected function. R45 first keeps the unmodified R39 answer. For unresolved direct functions only, a separate isolated interpreter reads names exported by the relevant installed standard-library dependency. An actual collision, unknown package, unsupported binding or probe failure preserves the abstention. This opt-in diagnostic imports only the four dependencies hard-coded in the helper. It never imports a module supplied by a document.

The [disclosed R42 cases](../r42-module-transfer/README.md) changed from **4/8 to 6/8 correct**, with no wrong definite answers or lost passes. The local _heapq extension exposed five public names. None was merge. That allowed T7 and T8 to agree with the manual again. T5 and T6 remained unknown. The real _bisect collision in the tests still abstained. This regression does not change the failed R42 result.

[Contract](contract.json) · [Results](results.json) · [Nine controls](test_exports.py) · [Hosted jobs](https://github.com/immaotianyi/SIEVE/actions/runs/49440057464)

- R45 code `b03a04aec8a0bd8c02a3bc3dd5812b40feb9080b`. Ubuntu 178/178, macOS 177/177 including the real collision test. The original R42 data were rescored only on Linux CPython 3.12.16.
- Eight logical units out of twelve included one control batch, an archive check, four source reads, one export probe (20,414 µs) and scoring. The probe adds cost. No benefit outside the frozen cases has been established.
- Trust is limited to the installed standard library in the observed build. This does not detect arbitrary namespace mutation or changes between processes. No new policy, runtime authorization or independent acceptance.

From the root, run `python3 -I -S -B experiments/r45-exports/replay.py` on the matching interpreter. The elapsed time is expected to vary. For portable controls run `python3 -B -m unittest discover -s experiments/r45-exports`.
