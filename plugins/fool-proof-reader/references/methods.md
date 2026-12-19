# Verification principles and method selection · 검증 원칙

Use this page to choose evidence before grading a claim. The proposed rigor levels below are adjustable. The source outline names the methods and the trade-off between rigor and resources.

## Principles

- Start from a decision and a falsifiable claim. Keep the subject, unit, population, period, precision, scope and exceptions attached to the result. Decide whether an error would change the decision.
- Separate **what should happen** in a specification, **what happened** in a record, and **what someone explains**. Resolve disagreement by checking version, timing and scope. Keep each account with its source and any unresolved differences.
- Choose the frame before applying its rules. State what it forces the reader to compare and which decision-relevant differences it may hide. Try another frame on the same evidence if the first one cannot distinguish competing answers.
- Preserve the original artifact, row keys and query or formula. Identify the origin of each extract. An ERP export, its spreadsheet copy and a screenshot can all describe one underlying observation.
- Record what you expected and the allowed difference before comparing. Define treatment of signs, blanks, rounding and missing keys. A missing observation stays unknown.
- Execute every rule that can be tested reliably. Recompute material figures with [Python](calculations.md), reconcile by ID, and recalculate spreadsheet formulas before relying on them. Use the model for hypotheses, rule selection and interpretation. Its written arithmetic carries no verification weight.
- Preserve the executable rule, exact input snapshot, expected value, observed value, units, rounding, differences and limitations. If a necessary test cannot run, mark the affected claim HOLD. Include counterexamples and failed checks even when a separate total agrees.
- Minimize sensitive data. Use authorized read-only sources and synthetic fixtures. Avoid sending information, contacting owners or repeating transactions without permission.
- Report the limit of what was checked. With an unfixable issue, retain the affected scope, reproduction conditions, risk and any workaround.

## Default checks · 기본 검증

| Method | Test | Evidence to keep |
|---|---|---|
| Documents · 서류 | Compare the claim with an effective manual, interface specification or definition. Check grain, exceptions and cut-off. | Section, version, effective date, exact rule, conflicting versions |
| Database · 데이터베이스 | Recompute from the appropriate tables. Check joins, filters, row counts and key coverage. | Query version, snapshot, parameters, totals and exception keys |
| ERP · 전사적 자원관리 | Reconcile to the applicable report or document lines with matched entity, period, currency and posting state. | Report ID, run time, filters and line references |
| Local data · 로컬 자료 | Compare saved extracts, formulas, cached values, units and hidden rows with their source. | File version or digest, sheet and range, source lineage, refresh time |
| Responsible person · 담당자 | Ask what really happens in the disputed case. Request an example and the effective date. | Role, authorized statement or note, date, referenced record, unresolved questions |

If an owner is unavailable, draft a precise question and mark it unanswered. If a method does not apply, explain why. A contradiction between a specification and an owner can indicate two different scopes. Check both before judging.

## Additional checks · 추가 검증

| Trigger | Method | Decisive observation |
|---|---|---|
| Implausible number or inference | Logic, unit tests, aggregate bounds, sign checks, denominators | A violated invariant or an inference that depends on an unobserved premise |
| Error would matter, or sources share a pipeline | [Independent calculation or separate teams](../templates/independent-check.md) | Agreement or residual by key, with shared assumptions and sources named |
| Competing explanations or intermittent behavior | Hypothesis testing and controlled simulation | The observation predicted under each alternative, the frequency under each condition and uncertainty |
| The choice of axes, grouping or labels affects what a reader can see | [Visual-grammar](../skills/visual-grammar/SKILL.md) | Distinctions preserved or lost across [comparison frames](comparison-frames.md), including omissions exposed by alignment |
| Internal step suspected | [Monte-steps-simulation](../skills/monte-steps-simulation/SKILL.md) | Recorded location and repeatability, with an actionable issue even when a fix is unavailable |

## Settings · 검증 강도와 자원

Record consequence and uncertainty separately from available time, people, computing budget and data access. If constraints prevent the required work, narrow the claim or hold the decision. Keep the required rigor visible.

| Draft mode | Situation | Efficient starting point |
|---|---|---|
| Quick | Reversible exploration | One direct test of the claim and the most discriminating counterexample. Label untested areas. |
| Standard | Recurring operational decision | Compare the governing rule with source records. Recompute a material result another way. Resolve relevant practice gaps. |
| High | Hard-to-reverse or material decision | Two distinct evidence origins, a different procedure or tested prediction, and review of unresolved risks. Document actual independence. |

**Proxy example.** Record source credibility as low, medium or high with currency, traceability, directness and independence as reasons. Use that rating to choose what to examine first. Document what the shortcut could miss. The ledger does not turn a proxy into supporting evidence. An unresolved contradiction remains visible even when the more familiar source has a high rating.
