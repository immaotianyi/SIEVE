# SIEVE

**Self-Improving Evidence-based Vetting Engine**

*Select. Verify. Evolve.*

SIEVE is an evidence-driven selection engine for AI-assisted research and technical decisions. It is designed to evaluate not only external candidates, but also the actions, evidence and selection methods used to choose them.

> **筛选、求证、进化。** 不仅筛选答案，还筛选产生答案的方法。

## Why SIEVE?

Popularity is a useful starting point, not proof of quality. A GitHub star cannot establish that a feature works, that a dependency is safe, or that a system is better suited to a particular task. SIEVE separates discovery priority, evidence quality and adoption decisions.

- **External selection (L0):** discover and compare technologies, models, papers, products and other candidates against explicit requirements.
- **Internal selection (L1):** audit search actions, claims, tool use, evidence gaps, costs and stopping decisions.
- **Meta-selection (L2):** evaluate changes to the selection method itself, reject regressions and internalize validated improvements.

The design centers on **Inflection**: observe a discrepancy, identify a testable cause, compare corrective candidates, validate the improvement and encode the accepted change in rules, code, tests or governed knowledge. The process must terminate under a frozen goal and finite budget. Self-improvement is an architectural objective, not a claim of demonstrated autonomous learning.

## Current method — whole-version Snowball

Every round evolves the **complete incumbent**, not separate modules in sequence. The incumbent seeks external mechanisms, papers, evidence and counterexamples, constructs a complete challenger, and compares both against the same frozen external evaluation. Keep the incumbent on insufficient wins, critical regressions or missing evidence. A rejected challenger contributes verified failures rather than an automatic upgrade. Channel credit and even methodological assumptions are Inflection inputs.

See [SNOWBALL.md](SNOWBALL.md) and [R01](experiments/snowball-r01/README.md). R01 executed two bounded synthetic comparisons (36/60 wins, retain; 58/60, simulation eligibility only), plus 20 boundary tests. Actual champion 0.3.1-preprod remains unchanged; real preproduction is not demonstrated.

## Project status

| Item | Verified baseline / boundary |
|---|---|
| Product | SIEVE |
| Technical framework | DESF (Dichen Evidence Selection Framework) |
| Implementation | 0.3.1-preprod |
| Frozen policy | 0.3.0-preprod |
| Current readiness | `HUMAN_REVIEW_PREPROD` — offline review and validation-plan drafting only |
| Recorded local tests | 28/28 passed |
| Frozen author-defined contract cases | 20/20; legacy behavior proxy 8/20; zero contract-case regressions |
| Real-repository pilot | 17 candidates, 5 capability categories |
| Evidence ledger | 68 required cells: 8 scoped E2 observations verified, 60 unknown |
| Upstream execution | 0; all candidate adoption blocked |
| Iteration bounds | 2 recorded iterations; at most 1 meta-update |
| Human approval | NOT_GIVEN |

These are the recorded results of the [original implementation baseline](https://github.com/immaotianyi/Cheap-ai-is-everything-free-is-better./commit/9b032128a6a610d53c6a76e7f84ddba8a7055da7). They do not establish superiority on independently labelled real-world tasks, complete internet coverage, authenticated approval or production readiness.

**The user's preproduction target remains the development goal:** sufficient, complete, substantive evidence to begin human-supervised generation or operation within an explicitly agreed scope. The existing offline dossier is a narrower milestone; do not mistake its readiness label for completion of that wider goal. See [ROADMAP.md](ROADMAP.md).

## How it works

```text
Frozen requirement and acceptance contract
  -> Multi-channel discovery and community signals
  -> Prioritization with uncertainty and reserved exploration
  -> Atomic evidence ledger, counter-evidence and unknowns
  -> Validation and risk / permission gates
  -> Human-review dossier or blocked result
             |
             v
      Inflection: discrepancy -> cause hypothesis
             -> compare improvements -> evaluate
             -> retain or internalize -> bounded stop
```

This diagram describes the intended selection protocol. The current Python package implements deterministic offline prioritization, claim accounting, budget replay, bounded audit, contract-case evaluation, local integrity checks and draft-only receipts. Live discovery adapters, trained active learning, generalized automatic claim extraction, independent upstream execution, authenticated approval and autonomous adoption are **not implemented or verified**.

Star, forks and subscribers are initial signals. They never enter the final adoption decision as proof. Missing evidence remains UNKNOWN. Source-level evidence is distinct from executed tests and paired domain validation. License, security, integration and authorization are non-compensable gates.

## Quick start

Python 3.10+; standard library only. No API key or external package is required for the existing offline path. From a checked-out copy of this repository:

```sh
cd desf-preprod
python -B -m desf verify --run results/run1
python -B -m unittest discover -s tests -v
python -B -m desf run --out results/operator-replay-001
python -B -m desf verify --run results/operator-replay-001
```

Use a new or empty output directory. Preserve run1 as historical evidence. The verified offline path does not install or execute upstream projects. A real human can separately authorize preparation of a validation-plan draft using the receipt procedure in the [implementation README](desf-preprod/README.md); that receipt does not authenticate identity or authorize execution.

## Repository guide

| Start here | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Mandatory working conventions for incoming development agents |
| [Handoff](desf-preprod/handoff.md) | High-fidelity project context, user goals, decisions, source evidence, failure history and next steps |
| [Snowball Protocol](SNOWBALL.md) | Complete-version competition and channel credit |
| [R01 experiment](experiments/snowball-r01/README.md) | Reproducible synthetic replay, not a release |
| [Roadmap](ROADMAP.md) | Whole-version capability coverage and acceptance gate |
| [Frozen contract](desf-preprod/contract.json) | Exact current scope, limits and acceptance checks |
| [Core implementation](desf-preprod/desf/core.py) / [CLI](desf-preprod/desf/__main__.py) | Executable offline selection and review |
| [Tests](desf-preprod/tests/test_core.py) / [Frozen cases](desf-preprod/fixtures/frozen_cases.json) | Existing regression evidence |
| [Original evidence](desf-preprod/evidence/) | Acquisition record and pinned, scoped source observations |
| [Human review packet](desf-preprod/results/run1/review_packet.md) | Candidate decisions and handoff |
| [Readiness](desf-preprod/results/run1/readiness.json) / [Audit](desf-preprod/results/run1/audit.json) | Recorded checks, Inflections, budget violation and stopping reasons |
| [Manifest](desf-preprod/results/run1/manifest.json) | Integrity of the original run inputs and outputs |

The `desf-preprod/` path and Python module `desf` are deliberately preserved to maintain compatibility with the frozen evidence. **SIEVE is the project name; DESF is the technical framework.** The original handoff predates the branch split and retains a historical relative link to PPT Infra; use the branch link below for the current location.

## Branches

- `main`: SIEVE development, evidence and project documentation.
- [`presentation-infra`](https://github.com/immaotianyi/Cheap-ai-is-everything-free-is-better./tree/presentation-infra): independently preserved Dichen Presentation Infra 3.0, its original README, source backup and recovery workflow.
- [PPT Infra recovery release](https://github.com/immaotianyi/Cheap-ai-is-everything-free-is-better./releases/tag/infra-v3.0.0-recovery): historical recovery assets, preserved unchanged.

The migration preserves the original commit history and the exact PPT Infra tree. Existing releases are repository-wide; no PPT release is a SIEVE release. Do not mix either project's acceptance criteria.

## 中文说明

SIEVE 是一套面向技术研究与工程选型的自进化证据筛选引擎。它把筛选对象从外部项目扩展到内部判断、研究行动以及筛选机制自身，通过 Inflection 将实际差异转化为经过验证的改进。

项目坚持：Star 决定优先研究谁，证据决定相信什么，实验决定采用什么。保留未知、失败与反证，不用宣传、阅读源码或自我评价冒充真实运行结果。以固定目标、独立验证、有限预算为停止依据，不无限递归。

当前版本是可供人工审阅的离线候选版本，不是通用生产系统。接下来以 [路线图](ROADMAP.md) 为基线逐步补齐真实检索、实质性证据、独立评测与人工介入闭环。所有升级均应记录可复现的证据，并遵循不退化及明确授权的门禁。

Do not commit credentials, private customer materials, confidential inputs, or unlicensed third-party assets. No new software license is asserted by this documentation; verify rights before copying or redistributing upstream implementations.


## Evaluation development status
See [lightweight evaluation protocol](EVALUATION.md) and [latest evaluation checkpoint](evaluation/CHECKPOINT.md). The first optional metric family completed three bounded evidence attempts and was retired as a universal full-candidate audit/scoring requirement; mandatory provenance remains. The real-task diagnostic does not promote a complete SIEVE version.


## Native replay and real-task pilot
See [Snowball R02 checkpoint](experiments/R02-CHECKPOINT.md). Historical native DESF/R01 replay now independently ran on GitHub Actions. Real package-identity pilot exposed missing search metadata; a native-core bounded correction improved 2/8 to 7/8 task passes, but 5/8 strict wins (62.5%) and one UNKNOWN did not pass the frozen gate. Champion unchanged; full preproduction not demonstrated.


## Latest Snowball checkpoint: R03–R04
See [R03/R04 recorded outcomes](experiments/R03-R04-CHECKPOINT.md) and [absolute preproduction proof state](PREPRODUCTION.md). R03 BM25: 1/8 strict wins; R04 actual-agent review: 4/8 strict wins, 2 losses. Both rejected. Original Champion retained, human approval NOT_GIVEN and absolute preproduction NOT_DEMONSTRATED.

## User goal clarification: M1–M4 together
The user clarified that the current target is **all of M1, M2, M3 and M4 VERIFIED**, not a narrow M4 transport repair. See [GOAL-M1-M4-001](experiments/goal-m1-m4-001.json). Require substantive evidence on the same accepted complete version; no combining isolated pilot scores to declare these axes verified. R07 is scoped provenance/identity evidence only. Original Champion, promotion gates, M0 regression and separate M5/absolute preproduction status remain unchanged.

## R17–R28: retrieval and evidence binding (local experiments)

These rounds stopped adding features and instead measured what the earlier rounds had assumed. None of them promoted a Champion, activated a default, executed upstream code or changed a capability axis; M1–M4 remain PARTIAL and M5 `NOT_GIVEN`.

**What was measured.** On the official IANA registry index (2,857 links) a deterministic lexical router finds the correct registry 20/20 when the request reuses its title and **5/20 when paraphrased**. Model-produced vocabulary raises that to 14/20, and a pre-retrieval subset gate keeps verbatim accuracy while doing so (34/40 overall). The binding constraint on "general research" was vocabulary, not verification — which is why earlier rounds quietly substituted curated catalogs for it.

**What was built.** A chain from question to bound evidence: route, isolate the registry section by `<div>` depth, select the table with cross-table uniqueness, extract the row, and emit a record carrying the page SHA-256, anchor, row and a falsifiable claim ledger, with `DISPUTED`/`REJECTED` outcomes and reasons. On the 25 accepted records, three readers agree 25/25: the chain's parser, a second implementation, and a model shown the table but not the answer.

| Start here | Purpose |
|---|---|
| [R18](experiments/r18-equalcap/README.md) | Evidence-binding granularity: URL-level identity admits half of the same-page cross-registry faults |
| [R19](experiments/r19-retrieval/README.md) · [R20](experiments/r20-retrieval-bridge/README.md) · [R21](experiments/r21-model-retrieval/README.md) | Discovery under paraphrase: lexical 5/20, stemming 7/20, model vocabulary 14/20, gated 34/40 overall |
| [R22](experiments/r22-endtoend/README.md) · [R23](experiments/r23-paraphrase-chain/README.md) | End-to-end chain and the claim ledger under paraphrase |
| [R24](experiments/r24-graded-gate/README.md) · [R25](experiments/r25-anchorless/README.md) · [R25b](experiments/r25b-heading-router/results.json) | Fresh holdouts: graded gate did not help, page-level fallback did, routing needed title-coverage ranking |
| [R26](experiments/r26-evidence-records/README.md) · [R27](experiments/r27-record-contract/README.md) · [R28](experiments/r28-model-verifier/README.md) | Evidence records, the independent check that broke them (22/28), the v2 contract (25/25), and the model verifier |

**Remaining blocker is external.** An independent party must accept the scope and re-derive a sample from the raw pages, and a human must sign M5. No local experiment can close it.

## Live handoff
[handoff.md](handoff.md) is the current resumable entry point. It must stay synchronized with material checkpoints.
