---
name: red-devil-teaming
description: "Try to falsify an analytical conclusion using counterexamples, rival hypotheses, independent teams or a different calculation. Use for 반례, 대안 가설, 독립 검산 or cross-checking an inference. Focus on claims and assumptions."
---

# Red-devil-teaming

**Deterministic checks · 결정론적 검증.** Run every executable check in code. For numerical claims use the [Python calculation guide](../../references/calculations.md). Never use model arithmetic as verification. Run the alternative calculation independently before opening the original result. Compare exact values before rounding when the rules permit. Name any shared inputs and show a counterexample that would change the conclusion. If execution is blocked, record HOLD for the affected claim and state the missing test.

This draft uses the name for challenging an analysis. Look for the strongest plausible alternative with a different observable prediction.

1. Restate the exact claim, the scope in which it could hold, and the action it would justify. Write down the assumptions the conclusion needs. Separate arithmetic, coverage and causality.
2. Pick the assumption most likely to change the action. Identify a counterexample or rival mechanism. Predict in advance which observation would separate the explanations. Record what would leave the question undecided.
3. Choose a genuinely different procedure. Rebuild from line items, invert the formula, compare independent sources or use [blind team briefs](../../templates/independent-check.md). Agree on units, population, time window, rounding and tolerance first. A second run of the original query tests stability. An alternative formula on the same rows shares any source omissions.
4. Use a safe boundary case, negative control or counterfactual. Change one condition where feasible. Label simulated observations. Retain failed attempts and compare results at the lowest shared level. Two wrong methods can agree.
5. Report claims that survived the specified challenge, any counterexample, the residual risk and a discriminating next check. A successful challenge to a causal claim may leave the descriptive number intact. Use [grading](../../references/grading.md) for unresolved evidence. Send the earliest suspect step to [Monte-steps-simulation](../monte-steps-simulation/SKILL.md) when a trace is available.

**Example.** A report says every order appears once because the count and net total reconcile. Replace order D, worth USD 20, with another copy of B, also USD 20. Both checks still pass. One such example disproves the implication. Use the [row check](../visual-grammar/SKILL.md) to determine whether the real report has that problem.

**Return** the claim, rival, prediction, procedure, independent and shared inputs, observation, decision impact and the narrowest justified conclusion. Do not contact people or commission external work without authority.
