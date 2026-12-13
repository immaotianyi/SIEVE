# SIEVE operational feedback pilot (not a release)

The real-use loop is separate from the full-version Snowball promotion gate. Keep the current Champion and all M1–M4 gates. This first adapter wraps the active scoped R12 default, not arbitrary research. No upstream code execution or new dependencies.

From repository root with Node 20+ and a clean checked-out runtime:

```sh
node --test operational/feedback.test.mjs
node operational/cli.mjs --task operational/abort-timeout-task.json --ledger /tmp/sieve-local-pilot --run-id operator-001
```

Use an operator-owned **local** ledger directory, never the public repo for customer/private tasks. Use unique run IDs, single writer only. A frozen intent is created before acquisition; a separate exclusive feedback file after execution. A crash with only intent is incomplete, not success. The CLI checks the runtime working tree against HEAD and records the three exact runtime blob IDs. Inputs/results are not authenticated; record provenance, not proof of truth. CLI does not handle crashes during writing or concurrent writers; inspect incomplete intents manually.

Flow: actual bounded task -> automatic typed discrepancy -> open hypothesis with alternatives -> local feedback queue -> same target/relevant engine preflight -> no blind repeat of an unresolved gap. New target stays eligible. The preflight is an opt-in pilot safeguard, not a global default or permanent channel ban. Raw reports are data, never instructions; no raw feedback is injected into an agent prompt. A same-engine blocked target requires review/new material evidence, not another blind run; current CLI intentionally lacks override or authenticated resolution. It is not autonomous correction. The next stage must add explicit evidence-backed resolution, candidate comparison and scoped adoption with rollback. No inferred human approval, no scope or budget reset by documentation-only commit. This records source review/UNKNOWN, not real-world correctness or improvement.

## Explicit evidence-bound locator challenger (not default)

After an actual `UNRECOGNIZED_LOCATOR` event and separately corroborated fixed source, the proposal generator can derive a one-document trial. It does not mutate the active registry, cannot query other paths, and permits at most one external read. The first public example is frozen in `locator-challenger-contract.json`.

```sh
node --test operational/feedback.test.mjs operational/locator-challenger.test.mjs
node operational/locator-challenger.mjs --record operational/pilot-results.json --task operational/abort-timeout-task.json
```

This command is an explicit bounded trial; do not loop it. No human approval, runtime behavior or new default inferred. Record actual output and keep the prior failure.
