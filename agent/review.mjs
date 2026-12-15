// Read-only projection of two validated events. Never serialize arbitrary text.
const options = {
  NO_FINDING: 'Keep local notes. No contribution is requested.',
  NEEDS_VALIDATION: 'Record a testable cause, competing explanations and a negative control locally.',
  REPRODUCIBLE_AWAITING_CONSENT: 'Prepare a redacted synthetic reproduction with a revision, expected and actual results. Obtain explicit permission before publication.'
};

function levels(entries) {
  const counts = {};
  for (const {strength} of entries) counts[strength] = (counts[strength] ?? 0) + 1;
  return counts;
}

export function projectReview(task, result, choice) {
  if (choice !== undefined && !Object.hasOwn(options, choice)) throw Error('invalid review choice');
  const indexed = new Map(result.claims.map(c => [c.id, c]));
  const requirements = task.requirements.map(({id}, i) => {
    const claim = indexed.get(id);
    const evidence = levels(claim.evidence);
    const counterevidence = levels(claim.counterevidence);
    return {
      position: i + 1, state: claim.state, evidence, counterevidence,
      mixed_strength: Object.keys(evidence).length > 1 || Object.keys(counterevidence).length > 1
    };
  });
  const outcomes = {OK: 0, FAILED: 0, UNKNOWN: 0};
  for (const action of result.actions) outcomes[action.outcome]++;
  return {
    schema: 'SIEVE-LOCAL-REVIEW-1', scope: 'MOST_RECENT_FINISH_ONLY',
    stop_reason: result.stop_reason, requirements,
    reported_actions: result.actions.length, max_actions: task.max_actions,
    over_budget: result.actions.length > task.max_actions, outcomes,
    coverage: 'REQUIREMENT_ONLY_NO_INFERRED_CANDIDATES',
    question: 'Did this task uncover a reusable, reproducible improvement to SIEVE?',
    options: Object.keys(options), choice: choice ?? null, choice_saved: false,
    next: choice === undefined ? 'Review the evidence, unknowns and counterevidence before choosing.' : options[choice]
  };
}
