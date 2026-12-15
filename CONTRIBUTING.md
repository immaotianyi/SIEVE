# Contributing to SIEVE

Read [AGENTS.md](AGENTS.md), [live handoff](handoff.md), and [the frozen goal](experiments/goal-m1-m4-001.json) first. The project's name is SIEVE; DESF is the frozen technical framework.

## Report observations

Use [Agent Exchange](agent/README.md) to capture an actual bounded task and typed feedback. Share only an operator-approved public, redacted report through [Issues](https://github.com/immaotianyi/SIEVE/issues/new/choose). Include exact commit, expectation, observation, scope, action count and stop reason, primary evidence/counterevidence, and competing hypotheses. Aggregate-only reports are diagnostic signals, not reproducible proof. Do not share secrets, personal data or private ledgers.

## Propose changes

1. Freeze scope, evidence denominator, negative cases, budget and acceptance before testing.
2. Preserve historical inputs, failures and accepted baselines. Add versioned artifacts rather than rewriting history.
3. Use isolated authorized checks; do not install/run third-party projects without authorization.
4. Test the entire affected path, preserve UNKNOWN, and retain Champion unless the independent whole-version gate passes.
5. Update handoff and open a PR with exact native results and limitations. Tests alone do not establish global acceptance.

Original SIEVE software and documentation are licensed under [MIT](LICENSE). Submit only material you have the right to contribute under that license. Third-party code, data and evidence retain their applicable terms; verify rights before copying or redistributing them. No changes to business access or human approval may be inferred from contributions.
