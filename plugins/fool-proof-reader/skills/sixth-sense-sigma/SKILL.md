---
name: sixth-sense-sigma
description: "Plan and triage an analysis verification. Use for Fool-proof-reader, 이 분석 결과를 어떻게 검증할까, 수치 이상 징후 or an unexpected metric that needs a testable explanation. Select evidence and rigor. Hand off a repeatable process failure to monte-steps-simulation."
---

# Sixth-sense-sigma

For a broad conclusion, [derive the necessary checks](../claim-decomposer/SKILL.md). When the decision depends on a threshold or policy, [establish which rule governs](../rule-verifier/SKILL.md) before interpreting the result.

**Deterministic checks · 결정론적 검증.** Run every executable check in code. For numerical claims use the [Python calculation guide](../../references/calculations.md). Never use model arithmetic as verification. Identify each decision-critical amount and its strongest disconfirming input. Retain the source digest, unit, exclusions, result and unresolved assumptions. If execution is blocked, record HOLD for the affected claim and state the missing test.

Identify the most consequential way this analysis could mislead its reader. This draft uses the name for anomaly triage. A hunch starts an investigation.

1. Write one claim in the reader’s words. Name the decision it affects, period, population, unit, row grain and tolerance. Separate a true total, complete detail, correct interpretation and a causal explanation into different claims.
2. Identify an expected relationship from a definition, independent reference, boundary or baseline. Before inspecting the result, state what would contradict it. An unusually large movement can be real.
3. Use [verification methods](../../references/methods.md) to record the rigor needed and resources available. Address documents, data and people. Explain gaps and select additional methods. Most consequential first, then the cheapest check that can change the decision. Record proxies and their limits.
4. Run deterministic checks on permitted evidence. Preserve the source locator, expected and observed values, exact tolerance and residual on the [checklist](../../templates/checklist.md). Keep common-source checks linked. Never invent an owner’s confirmation.
5. When a comparison, grouping or formatting rule could hide a relevant difference, use [Visual-grammar](../visual-grammar/SKILL.md). If the inference is questionable, use [Red-devil-teaming](../red-devil-teaming/SKILL.md). For step errors, use [Monte-steps-simulation](../monte-steps-simulation/SKILL.md). A focused request can start at the named skill. Use [AB-compare-tester](../ab-compare-tester/SKILL.md) for a full side-by-side comparison in Excel.
6. Apply the [grading guide](../../references/grading.md). A recorded PASS covers its named claim and checks only. Cite the underlying records and identify the least expensive missing observation that could change the decision.

Return a short decision record per claim. Include verdict, exact scope, strongest supporting and contrary observations, skipped methods, uncertainty and next test. If all you have is a suspicion, name the first discriminating test and leave the claim open.

**Example.** Four labelled rows sum to USD 120. That supports a total. To test coverage, align the source and report by ID before accepting any breakdown.
