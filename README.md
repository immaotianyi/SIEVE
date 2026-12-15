<p align="center">
  <img src="docs/assets/sieve-logo.svg" alt="SIEVE" width="120" height="120" />
</p>

<h1 align="center">SIEVE</h1>

<p align="center"><strong>Self-Improving Evidence-based Vetting Engine</strong></p>
<p align="center">Select. Verify. Evolve. · 筛选、求证、进化。</p>
<p align="center">
  <a href="docs/README.zh-CN.md">中文</a> ·
  <a href="agent/README.md">Agent quickstart</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="LICENSE">MIT License</a>
</p>

SIEVE is an experimental evidence-driven framework for AI-assisted research and technical decisions. It evaluates candidates, evidence, actions, and the methods used to select them.

> Popularity prioritizes discovery. Evidence determines what to believe. Independent experiments determine what to adopt.

[中文 Agent 接入](docs/agent-integration.zh-CN.md) · [Live handoff](handoff.md)

**Status: research prototype. Global Champion DESF 0.3.1-preprod; business gate CLOSED. No autonomous adoption or demonstrated general self-improvement.**

## Linux and macOS

From a checkout, run `./sieve --check` for an isolated smoke test and `./sieve` to start or resume your local session. Linux stores state at `$XDG_STATE_HOME/sieve/session` when the variable is absolute, otherwise at `~/.local/state/sieve/session`. Use `./sieve --help` for file and stdin commands. Linux and Mac sessions are separate.

Open **SIEVE.command** with Node.js 20+ for the Chinese terminal menu. Use `bash ./SIEVE.command --check` for a disposable smoke test. The default session stays outside the checkout. See [Linux and macOS quickstart](START-HERE.zh-CN.md) for setup, existing sessions and recovery limits.

After a task, `./sieve review` shows the private per-requirement counts and a [caller-side review checklist](agent/README.md#review-after-a-task). No task or evidence text is included in the projection. It stays separate from any public summary.

## Check the archived experiments

Run `./sieve --verify-evidence` with Python 3 for an offline consistency check of 37 pinned files and 22 recorded calls. See the [original reference trial](experiments/r38-runtime-reference/README.md), [forwarding diagnostic](experiments/r39-forwarding/README.md), [failed transfer](experiments/r42-module-transfer/README.md) and [verification scope](experiments/r43-transfer-replay/README.md). The three cohorts are reported separately. Transfer added two correct predictions in one module and lost two in another. The experimental extractor remains outside the active policy.

## What is SIEVE?

SIEVE treats AI-assisted research as an evidence-bound, finite decision process. It aims to select at three levels: external candidates (L0), internal research actions and evidence (L1), and the method itself (L2).

```mermaid
flowchart TD
    Q["Question + frozen requirements + budget"] --> L0["L0 · Discover and compare candidates"]
    L0 --> L1["L1 · Review evidence, counterevidence and actions"]
    L1 --> A["Reviewable conclusion or UNKNOWN"]
    A --> L2["L2 · Detect discrepancy and propose change"]
    L2 --> T{"Independent whole-version comparison"}
    T -->|Fails / unknown| R["Retain Champion; preserve failed evidence"]
    T -->|Passes + authorization| P["Internalize scoped change"]
    R --> N["Next bounded task"]
    P --> N
```

The loop is an architectural objective, not evidence that every stage is fully automated. Inflection turns a discrepancy into a falsifiable hypothesis; Snowball tests a complete challenger against the incumbent under a frozen evaluation. See [design and trust boundaries](docs/architecture.md) and [Snowball protocol](SNOWBALL.md).

## Use SIEVE with your own AI agent

**Experimental Agent Exchange.** Bring your own model and authorized search tools. The local CLI accepts a frozen contract and complete reported outcomes, then automatically records typed feedback for future use. No network access, API key, dependencies, telemetry or automatic adoption.

```sh
git clone https://github.com/immaotianyi/SIEVE.git
cd SIEVE
node agent/cli.mjs describe
node agent/smoke.mjs          # zero-external-call temp-ledger smoke
node agent/cli.mjs help       # JSON usage summary
```

Requires Node.js 20+ and a trusted local POSIX filesystem. Follow the [copy-and-paste agent instructions, fast path and troubleshooting](agent/README.md). `node agent/cli.mjs doctor LEDGER` inspects a ledger read-only (journal chain, pending task, lock); `node agent/session.mjs` is an optional head-tracking convenience wrapper with the same validators. [Machine-readable protocol](agent/protocol.json) supports JSON files or stdin.

```mermaid
flowchart LR
    A["Any shell-capable Agent"] --> B["start: freeze task"]
    B --> C["Caller uses approved research tools"]
    C --> D["finish: report evidence and actions"]
    D --> E["Private journal + automatic diagnosis"]
    E --> F["Next-task advisory / repeat hold"]
    F --> B
    E -. "Redacted, human-reviewed feedback" .-> G["Maintainer validation"]
    G -. "Independent acceptance only" .-> H["Future version"]
```

The exchange does not verify the caller's claims or enforce its external calls. It preserves self-reported unknowns, failure and budget violations, and cannot change SIEVE policy. [Native guarded R12 pilot](operational/README.md) remains separate and limited to explicitly authorized scoped tasks.

## Choose a path

| Audience | Start here |
|---|---|
| New reader | [Architecture](docs/architecture.md) / [中文说明](docs/README.zh-CN.md) |
| External AI agent | [Integration guide](agent/README.md) / [protocol](agent/protocol.json) |
| Operator | [DESF offline replay](desf-preprod/README.md) / [guarded native pilot](operational/README.md) |
| Researcher | [Evaluation](EVALUATION.md) / [Snowball](SNOWBALL.md) / [Experiments](experiments/) |
| Contributor | [AGENTS](AGENTS.md) / [Live handoff](handoff.md) / [Feedback issue](https://github.com/immaotianyi/SIEVE/issues/new/choose) |

## What is verified?

| Area | Boundary |
|---|---|
| DESF 0.3.1-preprod | Historical offline dossier, 28 recorded unit controls, 20 frozen contract cases, 17 real-repository candidates; 8 scoped E2 cells, 60 unknown |
| R12 | Scoped default for known official runtime documentation; not a general research release |
| Operational infrastructure | Historical native 65/65 controls and signed fixture-only counterevidence reopening at exact [CI run](https://github.com/immaotianyi/SIEVE/actions/runs/49137732441); not business readiness |
| Agent Exchange | Experimental; 7/7 local interface controls passed at [exact qualification CI](https://github.com/immaotianyi/SIEVE/actions/runs/49228229008); external-agent observations only; no independent semantic acceptance |
| M1–M4 | PARTIAL / not jointly verified for one accepted general version |
| M5 / absolute preproduction | NOT_GIVEN / NOT_DEMONSTRATED |
| Production / business gate | CLOSED |

Do not mix synthetic fixture evidence, pinned source evidence, executed behavior, independent comparative acceptance and authorization. [Original full project overview](https://github.com/immaotianyi/SIEVE/blob/842024d480f8317a4c9e50d4f9520e89c6b1972c/README.md) is preserved at its exact commit.

## Reproduce the original offline engine

Python 3.10+, standard library only:

```sh
cd desf-preprod
python -B -m desf verify --run results/run1
python -B -m unittest discover -s tests -v
python -B -m desf run --out results/operator-replay-001
python -B -m desf verify --run results/operator-replay-001
```

Use a new or empty output directory. The historical path does not install or execute upstream projects. Preserve run1 unchanged.

## Repository map

```text
agent/           External-agent JSON CLI, protocol, examples and tests
docs/            Human guides and Mermaid diagrams
desf-preprod/    Frozen historical baseline, fixtures, evidence and results
sieve_live/      Scoped research implementations and experimental candidates
operational/     Guarded pilot, journals, evidence replay and controls
experiments/     Versioned contracts, observations, failures and decisions
evaluation/      Evaluation and independent-acceptance development
handoff.md       Latest exact checkpoint
AGENTS.md        Engineering and evidence-governance rules
```

See [roadmap](ROADMAP.md), [absolute preproduction proof](PREPRODUCTION.md), [goal M1–M4](experiments/goal-m1-m4-001.json) and [historical handoff](desf-preprod/handoff.md). The original PPT Infra branch is a separate historical project, not a SIEVE release.

## Contribute feedback responsibly

Use the local agent exchange to capture a gap; share only an explicitly reviewed, redacted, reproducible public report via the issue template. Maintain the exact version, frozen requirements, failure and unknowns. An optional aggregate-only [feedback packet](agent/README.md#optional-automated-public-feedback-handoff) supports approved handoff to maintainers without private task content. No automatic upload, central trust or self-approved improvement. Do not commit private records, credentials or unlicensed third-party material.

## License and brand assets

Original SIEVE software and documentation are licensed under the [MIT License](LICENSE). Third-party code, data, source excerpts, and other external materials retain their applicable terms; this license does not relicense them. The project name and logo identify SIEVE and do not imply endorsement or grant trademark rights.

Logo: [SVG](docs/assets/sieve-logo.svg) · [PNG (1024 × 1024)](docs/assets/sieve-logo.png).
