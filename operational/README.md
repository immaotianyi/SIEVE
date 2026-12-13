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

## Opt-in cross-task locator experience (not an active learned policy)

The first actual recovery yields a version-bound *acquisition hint*, not an answer or default. `transfer.mjs` validates both immutable historical artifact blobs, permits one new single-symbol task in the exact same document/revision, rehashes actual fetched bytes, requires an exact declaration heading and feeds a new observation back into a separate local ledger. It rejects unrelated paths, original symbol and different runtime. One external read, no fallback search. A failed trial remains UNKNOWN; use a new task only with actual need. The opt-in path does not modify or replace the default, and is disabled by not invoking it. A local incomplete intent blocks further runs pending review. Single-writer local pilot only; do not store private logs in public repository.

```sh
node --test operational/feedback.test.mjs operational/locator-challenger.test.mjs operational/transfer.test.mjs
node operational/transfer.mjs --task operational/transfer-task.json --ledger /tmp/sieve-transfer-local --run-id operator-transfer-001
```

The frozen public CI trial permits one native read on its first run attempt; do not rerun the live case after a failure or change the contract to reset budget. No full-version or runtime behavior verdict. Future operational acceptance/resolution and rollback of any admitted policy require a separate implementation and independent evidence.

Transfer result accounting: `preflight.external_calls_allowed` is the external cap (1 for eligible, 0 for blocked), while `raw.limit` is the inherited logical attempt cap. A separate `budget` records actual external calls and denied attempts. The earlier native trial showing 3 in its preflight is archived unchanged. Offline post-success preflight is advisory, not a reason to repeat a completed task.
