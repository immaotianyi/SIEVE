# Architecture and trust boundaries

[Home](../README.md) · [Snowball protocol](../SNOWBALL.md) · [Acceptance target](../experiments/goal-m1-m4-001.json)

## Selection at three levels

![SIEVE conceptual architecture](../assets/brand/architecture.png)

*Conceptual illustration, not an unconditional acceptance path. Independent evaluation, vetoes and authorization remain mandatory.*

```mermaid
flowchart TD
    Q["Frozen question and acceptance contract"] --> L0["L0: External selection"]
    L0 --> L1["L1: Audit claims, evidence, actions, costs"]
    L1 --> D{"Sufficient scoped evidence?"}
    D -->|No| U["UNKNOWN / hold / bounded stop"]
    D -->|Yes| R["Reviewable dossier"]
    U --> L2["L2: Inflection hypothesis"]
    R --> L2
    L2 --> C["Frozen whole-version challenger"]
    C --> E{"Independent paired acceptance and vetoes"}
    E -->|Fails or unknown| K["Retain Champion; preserve failure"]
    E -->|Passes + required approval| P["Versioned scoped policy change"]
    K --> N["Next authorized bounded task"]
    P --> N
```

This is the intended architecture, not a claim that all stages are automated or qualified. The current implementation has separate execution scopes. Do not use the diagram to infer permission.

## Current repository components

```mermaid
flowchart LR
    A["External AI Agent"] --> X["agent/cli.mjs"]
    X --> J["Private exchange journal"]
    J --> F["Typed unverified feedback"]
    F -. "Human-redacted report" .-> H["Maintainer review"]
    B["Scoped operator"] --> O["operational/infra-cli.mjs"]
    O --> T["R12 guarded runtime"]
    O --> P["Private operational journal"]
    D["Offline DESF"] --> R["Frozen replay and dossier"]
    H --> V["Independent acceptance and Snowball"]
    V -. "Only after gates" .-> W["Future accepted version"]
```

Separate ledgers, schemas and authority domains. Exchange never dispatches upstream requests, executes arbitrary third-party code, or mutates operational policies. Guarded runtime is a narrow explicitly authorized pilot; fixtures and loopback tests are not general live acceptance. No path from unverified feedback directly to trusted memory or production.

## Flywheel

```mermaid
flowchart LR
    A["Use"] --> B["Capture actual or reported outcomes"]
    B --> C["Detect discrepancy"]
    C --> D["Propose competing causes"]
    D --> E["Freeze test and challenger"]
    E --> F{"Independent evaluation"}
    F -->|Rejected| G["Retain incumbent and failed evidence"]
    F -->|Accepted + authorized| H["Internalize scoped change"]
    G --> A
    H --> A
```

The exchange automates intake and typed diagnosis; it does not automate truth, independent evaluation, authorization or policy internalization.

## Evidence and trust

| Layer | What it establishes | What it does not establish |
|---|---|---|
| Source locator / self-report | A caller made a claim | Source identity or truth |
| Pinned source and digest | Exact bytes / identity, if independently recomputed | Runtime capability |
| Executed test | Behavior in that environment and scope | General superiority |
| Independent matched acceptance | Comparative performance on frozen tasks | Unlimited transfer |
| Human authorization | Agreed permission, if authenticated | Factual correctness |

The original DESF E0–E6 definitions and frozen contract remain authoritative. Exchange reports are unverified observations even when a caller labels them E4–E6.

## External contribution boundary

```mermaid
flowchart TD
    A["Private local exchange journal"] --> B["Automatic typed diagnosis"]
    B --> C["Aggregate-only feedback packet"]
    C --> D{"Operator permits public sharing?"}
    D -->|No| E["Keep local"]
    D -->|Yes| F["Reviewed public issue via caller tool"]
    F --> G["Maintainer triage and reproduction"]
    G --> H["Frozen independent test"]
    H --> I{"Whole-version acceptance + authority"}
    I -->|No| J["Keep incumbent"]
    I -->|Yes| K["Versioned scoped change"]
```

The packet is designed to exclude raw reports, IDs, locators, private digests and ledger heads. It is not anonymization proof, an automatic uploader, an authenticated evaluator, or an accepted lesson.
