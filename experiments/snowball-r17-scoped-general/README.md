# R17 — scoped-general declaration and terminal round

**Status:** `CALIBRATION_RUN` (2026-12-13). Contract and task set frozen before execution; calibration executed locally; **nothing pushed, promoted or adopted**.

**中文摘要**

- 上一轮家族（R13–R16）无法收口，根因不是工程能力，而是目标里“通用研究范围”这个词从来没有被定义成可检查的东西。
- R09、R10、R15 在开跑前就已经数学上不可能晋升：基线通过数太多，`(n − baseline_pass)/n` 低于 70%。R12 的 100% 是成本胜且控制组是弱基线；R16 门槛可达但挑战者 0 胜。
- 本契约按方案 A 执行：先把声明范围写成可测试的三域（官方注册表 / 已发布包构件 / 授权本机运行时）+ 失败区采样规则，再跑**唯一一轮**终局实验。
- 这一轮只有三种结局：PASS（作用域内晋升并声明 M1–M4）、FAIL（该范围判 NOT_ACHIEVED 并永久关闭该家族）、BLOCKED（记录精确阻断条件）。**不允许换一批任务重跑。**
- 需要你确认的只有一件事：是否认可 `scope-amendment.json` 里的范围措辞。不认可就走方案 B（外部独立裁决）。

---

## 1. Decision

Option A: replace the undefined adjective "general research scope" with a written scope that can be tested, then run one terminal round.

The reasoning is that R13–R16 did not fail because the engine was weak. They failed because the goal's completion rule contained a term that no experiment could satisfy: *declared general research scope* was never written down, so every round could be — and was — classified as PARTIAL on scope grounds, regardless of its numbers.

## 2. What was actually wrong

**2.1 Three rounds were unpromotable before they started.**

| Round | n | baseline PASS | required wins (70%) | max possible wins | verdict |
|---|---|---|---|---|---|
| R09 | 7 | 4 | 5 | 3 | unreachable |
| R10 | 7 | 5 | 5 | 2 | unreachable |
| R12 | 7 | 7 | cost-based gate | — | 7/7 on a weak search-first control |
| R15 | 7 | 7 | 5 | 0 | unreachable |
| R16 | 7 | 2 | 5 | 5 | reachable, but 0 challenger wins |

`max possible wins = n − baseline PASS`, because a task the baseline already passes can never be a strict win when PASS is the highest ordinal. `sieve_live/outcome_headroom.py` encodes exactly this, but it was used as a pre-flight check on already-frozen baselines rather than as a constraint on task-set design.

**2.2 The one 100% result came from a weak control.** R12's 7/7 was cost-only (21 → 14 requests), both arms PASS 7/7, and the comparator was the historical fixed search-first policy — the handoff itself says "not strong direct/cached control". R15 replaced it with a direct/cache comparator and the advantage vanished into 7 ties.

**2.3 Verifiability and generality were traded against each other every round.** Narrow scope produced checkable references but no general claim (R12, R15). Open scope kept the claim but lost the reference (R13 F02 404 twice, R14 U01 422, R16 E06/E07 censored, R14 A2 Unicode 2.83 MB over a 2 MB cap). No round ever attempted a design that carried both.

## 3. The R17 design

- **Scope:** `SIEVE-SCOPED-GENERAL-v1` — D1 official registries, D2 published package artifacts, D3 authorized installed runtime. Written out with inclusions, exclusions and a sampling rule in `scope-amendment.json`.
- **Sampling rule (declared, not hidden):** tasks are drawn from the region where the strong direct/cache pipeline is already documented to fail — wrong-domain lookalikes, identity normalization, runtime/version drift, redirect-or-HTML-only sources. This is what makes a 70% gate reachable; it also limits what a win would mean.
- **Tasks:** 4 calibration + 8 evaluation, 3 per class, 3 domains, all fresh relative to R13–R16 (`task-set.json`).
- **Comparator:** the most recent complete workflow (`sieve_live/open_artifact_r16.py`) — not a deliberately weakened baseline. Disclosure: the R13-F3 identity normalizer exists in the repository but is not wired into any complete runtime, so integrating it is part of the disclosed correction K2 rather than a capability withheld from the comparator.
- **Challenger:** the same workflow plus exactly four corrections, each tracing to a documented actual failure: K1 semantic relevance + counterevidence, K2 declared-URL form normalization (git+ssh, directory), K3 runtime-version binding, K4 bounded redirect + HTML entry-point handling.
- **Two stages:** calibration must show the family is discriminative (incumbent PASS ≤ 1/4 and challenger ≥ 3/4 strict wins) before the evaluation budget is spent. Otherwise the round stops as `CALIBRATION_INSUFFICIENT_DISCRIMINATION`.
- **Promotion:** ≥ 6 of 8 strict wins, ties in the denominator, ≤ 1 invalid pair, no critical gate violation.

## 4. What "M1–M4 VERIFIED" would mean under the amendment

| Axis | Required evidence | Where it is produced | Who decides |
|---|---|---|---|
| M1 | Bounded prospective acquisition on fresh instances, channel credit from independently graded outcomes, failure/duplicate/unknown/cost trace, at least one real recovery | calibration + per-arm attempt logs | evaluator recomputation from raw logs |
| M2 | Required claims and counterevidence per accepted artifact, pinned sources, license/security/integration conclusions or explicit UNKNOWN with gating | claim ledger under K1–K3 | independent typed lookup |
| M3 | Complete matched arms on the frozen task set, ≥ 70% strict wins, no critical regression | evaluation results | frozen gate, no post-hoc change |
| M4 | Documented failures (R13–R16) → corrected version passes → executable scoped default activated → recurrence on the original failure classes plus fresh regression | evaluation + recurrence batch + activation record | activation record governs |
| M5 | Actual human-supervised scope and useful review trial | not produced here | remains `NOT_GIVEN` |

None of this would establish production readiness or unrestricted general superiority. The readiness label would be `SCOPED_GENERAL_VERIFIED` for D1–D3 under the sampling rule, or `SCOPED_GENERAL_NOT_ACHIEVED`.

## 5. Calibration result (2026-12-13, local)

| Task | Incumbent | Challenger | Verdict | What produced it |
|---|---|---|---|---|
| C01 protocol number | PASS | PASS | TIE | both bound the same CSV; K1 not exercised |
| C02 npm identity | UNKNOWN | PASS | WIN | K2: `git+ssh` URL normalized |
| C03 Node runtime | FAIL | PASS | WIN | K3: runtime probed, version-matched doc cited |
| C04 character sets | UNKNOWN (HTTP 302) | PASS | WIN | K4: documented redirect + HTML table |

8 external attempts, 0 invalid pairs, frozen rule met (incumbent PASS 1 ≤ 1, wins 3 ≥ 3) → `PROCEED_TO_EVALUATION`. Results and hashes are frozen in `calibration-results.json` and `calibration-ledger.json`.

**Honest reading:** all three wins are *feature-delta* — the comparator lacks the correction by construction. Calibration shows the corrections work; it does **not** show selection is better at equal capability. K1 (semantic relevance and counterevidence) was never exercised, because the lookalike source was rejected structurally (missing key column) rather than semantically. The evaluation stage must either exercise K1 or record it as untested.

## 5. What this does not claim

- It does not claim R17 will pass. The traps are designed to be passed by the corrections, but that is a hypothesis, not a result. A FAIL is a legitimate, informative, terminal outcome.
- It does not rescore R13–R16. Their records and verdicts stand.
- It does not create approval. `scope-amendment.json` is `DRAFT_AWAITING_COUNTERSIGN`; the goal file must not be edited until the user confirms the wording.
- It does not activate any default. The global Champion remains DESF 0.3.1-preprod, and R12 remains the only activated scoped default.

## 6. Files

| File | Purpose |
|---|---|
| `scope-amendment.json` | Proposed patch to `GOAL-M1-M4-001`: declared scope, amended completion rule, consequence, rejection path |
| `contract.json` | Frozen R17 contract: comparator, challenger, corrections, stages, gate, headroom precondition, terminal rule, cost |
| `task-set.json` | 4 calibration + 8 evaluation tasks with required claims and judge-only references |

## 7. Two things must be confirmed before anything runs

1. **Scope wording.** Accept, edit, or reject `declared_scope` and `amended_completion_rule`. Rejection means option B (external independent acceptance), not a retry of R17.
2. **Terminality.** Confirm that a FAIL closes the generalization family permanently. If retries stay allowed, the same treadmill continues and the scope amendment buys nothing.

## 8. Current handoff summary (R17, frozen, no run)

- **R17 started — declared scope amendment only.** `scope-amendment.json` + `contract.json` + `task-set.json` frozen before any acquisition. Status `FROZEN_NOT_RUN`; no arms, no references acquired, no axis promoted.
- Prior R16 joint-axis checkpoint stands: M1–M4 PARTIAL, M5 NOT_GIVEN, absolute NOT_DEMONSTRATED, Champion 0.3.1-preprod unchanged.
- **Next exact action:** user countersigns or rejects the scope wording; if signed, implement K1–K4 and run calibration only.
