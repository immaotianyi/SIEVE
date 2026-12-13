# Operational infrastructure — guarded local pilot (not business-ready)

The supported operator command on current main is `operational/infra-cli.mjs`. The historical commands below are preserved for fixed-commit reproduction only; direct operational CLI paths are disabled on main. The original R12 standalone library/CLI remains its historical scoped baseline and is not covered by this journal. Do not use it to bypass the guarded pilot.

Use Node 20+ on a trusted local POSIX filesystem, from a clean repository root. Use a private ledger outside the repo. `init` creates a new directory only; it does not repair an existing one. Retain each returned head independently before any mutation; `verify` without a head reports a snapshot, not authenticity or rollback protection. Example (substitute returned head, never blindly retry):

```sh
node operational/infra-cli.mjs init /tmp/sieve-guarded-local
node operational/infra-cli.mjs verify /tmp/sieve-guarded-local
# Later, explicitly authorized scoped pilot only:
# node operational/infra-cli.mjs run /tmp/sieve-guarded-local EXPECTED_HEAD default TASK_JSON UNIQUE_RUN_ID
# node operational/infra-cli.mjs configure /tmp/sieve-guarded-local EXPECTED_HEAD TRANSFER_OPT_IN
# node operational/infra-cli.mjs configure /tmp/sieve-guarded-local EXPECTED_HEAD BASELINE_ONLY
```

Each event has an exclusive published filename, SHA-256 link and fsync; request reservation is persisted before dispatch. Actual transport results and feedback are bound to the run. Critical failure blocks all subsequent acquisitions in the ledger. A stale same-host dead writer can be quarantined via `quarantine LEDGER EXPECTED_HEAD` (no lock removal or resume; charged reservations retained). Incomplete temp files, malformed locks, permission problems, or unverifiable process identity require manual forensic review; never delete the lock and retry. This is local crash containment, not proven hardware/power-loss durability or distributed locking. Same-UID malicious writers can rewrite state; head pinning external to the ledger is required to detect full rollback. No authenticated experience approval or global adoption; enabling transfer only permits a version-bound acquisition hint. Rollback disables future transfer, not prior actions. Keep records private. Business selection remains blocked pending explicit readiness decision.

## Historical operational pilot documentation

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

Additional guard boundary: ordinary exceptions can leave an incomplete journal with no writer lock. Explicit expected-head quarantine can now seal that state under an exclusive lock; no resumption/refund. `uncertain_reservations` counts all reservations in the unfinished run, while `unresolved_dispatch_reservations` counts those missing a request-result event. Regular-file type is checked before opening, with nonblocking bounded reads and identity recheck. The CLI rejects a symlink ledger leaf. Test-only CLI preload is never used by normal commands. Business gate remains closed.

## V2 cumulative budget and local policy review

New guarded ledgers have an immutable aggregate request-reservation cap (default 128, choose 1..128 at init). A task only starts if remaining budget covers its complete per-task cap, even if it could use fewer calls. Failed and interrupted reservations are charged. V1 historical ledgers can be audited but not used for new runs or policy configuration. The cap applies to a single ledger, not all processes/accounts/direct library calls; never create another ledger to evade it. It is not a monetary spending authorization.

Optional reviewer key: supply a text file containing canonical base64 DER SPKI Ed25519 **public** key at init, e.g. `node operational/infra-cli.mjs init /tmp/sieve-guarded-local 16 reviewer-spki.txt`. Never provide a private key to the runtime. `policy-message LEDGER EXPECTED_HEAD TRANSFER_OPT_IN` emits the exact canonical UTF-8 signing payload and message. An external operator can sign those bytes with the matching private key; save JSON `{message,signature}` (signature = standard base64 Ed25519 bytes) and pass as last argument to `configure LEDGER EXPECTED_HEAD TRANSFER_OPT_IN signed.json`. Same procedure for `BASELINE_ONLY` and `TRANSFER_REVOKED`. Permanent revocation cannot be undone in that ledger, even by a new valid signature; reversible disable is separate. Signatures authorize local trial configuration only, never M5 or automatic policy promotion. Without a pinned key the ledger is explicitly `UNAUTHENTICATED_LOCAL_TRIAL`. Do not interpret ephemeral CI keys as actual user/reviewer authorization.

The OS fault controls use Linux `prlimit` to trigger actual EFBIG, not disk-full ENOSPC. Unexpected partial files are preserved for manual forensic review; never delete them to retry. Business gate stays closed.

## R13 open-package research adapter qualification (offline only)

`research-adapter.mjs` reuses the existing R13 v2 research workflow with GitHub/npm discovery shapes. It exposes an explicitly **fixture-only** library (`initResearch`, `runResearchFixture`, `auditResearch`, `quarantineResearch`), never a live network or production CLI. A separate genesis prevents accidental R12/fixture ledger mixing. All per-request fixture response bytes, SHA-256, Git blob, and immutable manifest digest are retained; audit replays actual R13 code against ordered receipts, comparing substantive reports (timing fields excluded). UNKNOWN and source-only lexical evidence remain non-adoptable. Critical integrity/URL violation halts ledger, repeated task+route blocked even with renamed ID; failures never earn quality credit. No automatic policy/admission. Limits 15 logical requests/task, conservative full-cap admission, per-ledger aggregate max 128, 16 KiB/fixture response. Missing fixture returns explicit UNKNOWN; no external fallback. Use the native test command in the contract/workflow for reproduction. Do not use synthetic receipts as real evidence. Business gate stays closed.

## Native network infrastructure qualification (not business access)

`research-transport.mjs` and the network genesis extend the same R13 receipt broker to actual 127.0.0.1 sockets and precisely two fixed public HTTPS connectivity probes. No arbitrary remote destination, redirect, credential, retry or public candidate follow-up. Network timeout includes connection and stream read; bounded response bytes, unsupported compression and rejected HTTP bodies fail closed. Transport failure stops subsequent dispatch; malformed successful bytes remain available for offline replay. A request reservation is charged before a client start; neither counts proof of remote receipt. Public probe is only the frozen OPS-INFRA-008 non-business fixture query through the first CI attempt; do not repeat or use as a general research command. Scope-specific ledgers cannot be interchanged. Public temporary ledger is not persistent across CI; exported result retains digest and small validated empty envelope, not unreviewed nonempty public content. All semantic/adoption gates remain UNKNOWN/BLOCKED, business gate CLOSED.

OPS-INFRA-008 initial public probe failed before acquisition on an existing temporary path. F1 creates a new child inside the private parent, retaining exclusive ledger initialization. `node operational/research-probe.mjs --init-only` exercises genesis without any network request. Public acquisitions remain restricted to the two unused original contract requests in first corrected CI attempt; no repeat.

## Private portable evidence and restrictive reviewed trial

`evidence-cli.mjs export LEDGER EXPECTED_HEAD PRIVATE_FILE` and `verify PRIVATE_FILE EXPECTED_SHA256 EXPECTED_HEAD` bind the complete canonical event chain, exact receipt bytes, Node version and actual runtime file hashes. Use a private directory outside the repo; retain head and digest independently. No overwrite, restore/resume, public/unclassified export or automatic upload. Only synthetic and controlled loopback scopes are qualified. `research-review.mjs` requires a pinned external Ed25519 public key; it derives only a restrictive exact-target/route hold from a replayed no-discovery GAP. Signed admission and permanent revoke bind review ledger/head/proposal; `runReviewedFixture` rechecks source evidence on use and blocks repeat before dispatch. It cannot authorize public network, positive lessons, semantic acceptance or promotion. Direct historical library functions are not a security boundary. No actual reviewer key/approval provided. The historical npm nonempty probe body is unavailable and must not be reconstructed. Business gate CLOSED.

## Counterevidence lifecycle (V2 development fixture entrypoint)

`runReviewedFixtureV2` distinguishes unchanged/missing search evidence from a changed exact search receipt: both hold without dispatch, changed input requires counterevidence review. `deriveCounterevidence` requires two replayed synthetic capsules (successful no-hit and distinct same target/route source-only result); no semantic acceptance. `counterevidenceMessage` and `configureCounterevidence` require a signed revocation bound to the evidence, exact fixture manifest and one fresh destination ledger/head/run. The V2 entrypoint rechecks both packages and the snapshot, consumes permit durably before the one fixture dispatch; failed/interrupted consumption is not resumable. Old entrypoint cannot use a counterevidence permit. This is explicitly a restrictive synthetic trial, not automatically admitted learning or live/business access. No real reviewer key configured; public probe family remains closed.
