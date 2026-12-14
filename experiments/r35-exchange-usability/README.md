# R35 — Agent Exchange usability and stability (local candidate)

**Status: LOCAL ONLY · NOT PUSHED · NOT INDEPENDENTLY ACCEPTED · NO PROMOTION**

Contract (frozen before edits): [`contract.json`](contract.json) · Results: [`results.json`](results.json) · Baseline: `eb0b44c` · Local branch: `r35-exchange-usability`

## Why

After the R34/public-onboarding stage the external Agent Exchange was correct but rough to use. The baseline probe (`sieve_opt/baseline/friction-probe.txt`, outside the checkout) found:

- manual head handoff on every step and a long shell dry run;
- all "invalid task/result/claim" errors were generic, not naming the field/claim/index;
- `help`/`--help` exited 1;
- after a simulated dead `.lock`, `status` only said `locked=true` and `start` said `ledger busy or interrupted; no acquisition` — no read-only diagnosis or guidance.

## What changed

| File | Change |
|---|---|
| `agent/exchange.mjs` | Detailed validator errors (field path, claim id, index, bound). New read-only `doctor(path)` and lock reader. No validation acceptance/limit/schema/authority change. |
| `agent/cli.mjs` | `help` / `--help` / `-h` JSON usage; `doctor LEDGER`; error message cap raised from 300 to 2000 chars; usage line updated. |
| `agent/session.mjs` | Optional convenience helper: `init|start|finish|abort|status|doctor|help` around the same validators; keeps the expected head in `SESSION_DIR/session.json`; HOLD does not change it. |
| `agent/smoke.mjs` | One-command zero-external-call temp-ledger smoke. |
| `agent/exchange-ux.test.mjs`, `agent/session.test.mjs` | 6 + 4 new local controls. `agent/exchange.test.mjs` stays byte-identical (7 old controls). |
| `agent/protocol.json` | Adds `help`, `doctor` commands and a `convenience` pointer; schema and limits unchanged. |
| `agent/README.md`, `docs/agent-integration.zh-CN.md` | Fast path, smoke/help/doctor/session docs, failure-message table (EN + zh-CN). |
| `README.md`, `llms.txt` | Short references to smoke/help/doctor. |
| `.github/workflows/sieve-agent-exchange.yml` | Adds a step running smoke + the two new test files (not executed in this local candidate). |

## Checks run locally (self-report only)

- `agent/exchange.test.mjs` 7/7; `agent/exchange-ux.test.mjs` 6/6; `agent/session.test.mjs` 4/4 → **17/17**.
- `node agent/smoke.mjs` → `SIEVE-AGENT-EXCHANGE-SMOKE_OK`.
- DESF `verify` → verified true (historical scope unchanged); 28/28 unit tests; synthetic archive SHA unchanged.
- Operational suite on this macOS host: 63/65 on both the candidate and an untouched `eb0b44c` worktree — same two pre-existing local failures, not a regression (details in results.json).
- No CI run for this candidate; all provenance is local and unpushed.

## Not claimed

No independent acceptance, no research capability claim, no Champion/gate/M1–M5 change. `doctor` never deletes a lock or journal entry; no auto-unlock. The session helper is convenience only and imposes the same expected-head checks.