# Review checklist · 분석 결과 검증표

Copy once per material claim. Keep the original file and the original question.

**Claim / decision / reader** —  
**Scope / period / population / unit / grain** —  
**Reference and tolerance, including rounding** —  
**Consequence if wrong / required rigor / resources available** —  
**Required checks and stop rule before testing** —  
**Proxy, rationale, shortcut risk and independent check** —

**Verification plan · 검증 계획**

- [ ] Preserve the requested scope, [derive the checks](../skills/claim-decomposer/SKILL.md) and identify the first unresolved prerequisite. For comparisons keep both original lists and the point of first exposure.
- [ ] Identify the [applicable criterion](../skills/rule-verifier/SKILL.md), authority, version, effective period, exceptions and evidence for each consequential check. Record alternate proofs and remaining judgment separately.

**Executable checks · 실행 검증**

- [ ] Record raw source, extraction logic, SHA-256, keys, units, exclusions and the frozen expected result.
- [ ] Run [the calculation](../references/calculations.md) from source. Attach rule, engine, command, exact result, rounding, difference and exit code. Link numerical data to `formula` and the second procedure to `crosscheck`. Let the tool populate both results.
- [ ] Compare the delivered row with `--report` or record why publication is untested. Check every material number separately.
- [ ] Try a known failure and a clean control. Preserve both. If required evidence or execution is missing, hold that claim.
- [ ] Separate arithmetic, coverage and human judgment. Read the original result at its source.

| Evidence route | Required? | Source locator, date and shared origin | Expected / observed | Outcome or reason skipped |
|---|---|---|---|---|
| Manual or specification | | | | |
| Database | | | | |
| ERP | | | | |
| Local file | | | | |
| Responsible person | | | | |
| Logic | | | | |
| Independent method or team | | | | |
| Hypothesis or simulation | | | | |

- [ ] Reconcile keys, counts, signs, units and totals at the relevant level. Keep exceptions and authorized exclusions separate.
- [ ] Name the [comparison](../references/comparison-frames.md) the question requires. Explain why the chosen frame or rule fits and what it hides.
- [ ] For an A and B comparison, [inventory both subjects](comparison.md), include one-sided and unknown metrics, and reconcile the metric IDs to the exported workbook.
- [ ] Check the boundary and unplaced cases. Could two cases in one cell give different answers? If so, change the frame or identify the missing evidence.
- [ ] Apply visual rules one at a time. Preserve the first revealing view and check whether source values changed.
- [ ] Keep contrary evidence and alternative explanations. Distinguish methods that use the same input.
- [ ] For process faults, retain step evidence, exact reruns, controls and an [issue record](issue.md).
- [ ] Record what remains untested, whether the decision is safe within scope, and the least costly next test.

**Verdict and exact scope** —  
**Evidence that could overturn it** —  
**Known issues, open observations, downstream impact** —  
**Next action, responsible person if assigned, and recheck condition** —  
**Reviewer / date / artifact version** —
