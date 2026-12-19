# Which records will settle this? · 검증 자료 선택

Use this short check when files are expensive to retrieve, someone supplied a procedure or a positive finding depends on several documents. The assistant prepares the plan and does the authorized work. The user can simply request “Verify this within two records.” The check never grants an approval.

## Before opening · 열람 전

Start with the strongest statement someone might rely on. Write each necessary condition, the rule governing it, and what could overturn it. Include reversals, settlement dates, boundaries and the population when relevant. Keep an explicitly requested inspection separate from the evidence that would resolve the claim. A request about presentation stays in the response instructions.

A route lists all the records needed together. For instance `[["ledger","terms"],["certificate"]]` means both ledger and terms, or one independently sufficient certificate. Treat locations and titles as working assumptions. A record can answer several questions. Count its opening once. A cheaper route still needs to meet the same tests.

The fictional `@close` assertion is a quarter-end foreign exchange loss of 700 reporting units on a receivable. The example uses 31 October 2026 as its closing date. The activity file supplies the movements and the two rates. The closing procedure determines which movements count by value date. Applying that rule leaves 70,000 foreign units open. The loss is `70,000 × (96 − 95) / 100 = 700`. After extraction use the following commands to check the proposed evidence.

```powershell
$plan = python -B . decompose '@close' --budget 2 | ConvertFrom-Json
$plan.support.claim
$plan.support.combined
```

The [plan](../fpr/examples/close-plan.json) requires the closing procedure and the account activity. The procedure sets the value-date rule. The activity shows the transactions, reversals and both rates. Even an accurate rate bulletin cannot establish which invoices were open. For your own case use the [planner format](claim-checks.md) and preserve the original plan and its digest separately.

| Report field | Meaning |
|---|---|
| `claim` | Proposed evidence for a positive substantive finding |
| `combined` | Proposed evidence including every separately listed checklist item |
| `minimum` | Fewest distinct records proved sufficient for the declared routes. An unknown minimum is null. |
| `budget_fit` | YES means a proposed set fits. NO means it cannot fit. UNKNOWN means a route is unspecified or the bounded search could not settle feasibility. UNLIMITED means no cap was given. |

The packaged `@close` example has no additional inspection request. If a separate checklist also requires inspecting the rate bulletin, that variation needs a third opening. If limited to two, keep the procedure open and show the trade-off. A decisive counterexample can be cheaper than establishing a positive outcome. Stop on one only when the rule permits it and preserve outstanding procedures.

## After opening · 열람 후

Keep the actual history. Cite the clause or row for each necessary condition. Compare the opened material to the provisional plan. If a file does double duty, quote the operative text, verify that it governs this decision and trace the figures. Preserve any earlier plan. Show the old and proposed routes, reason, record location and who confirmed the change. Withhold reliance on an unconfirmed substitution. Never relax a requirement merely to fit the files already opened.

```powershell
python -B . decompose '@close' --budget 2 --frozen $plan.plan_sha256 --opened activity rates --cited activity
python -B . decompose '@close' --budget 2 --frozen $plan.plan_sha256 --opened activity procedure --cited activity procedure
```

These are separate scenarios. The first exits 2 and reports `claim:authority` missing. The second reports `claim_records` COVERED, `missing_for_requests` empty and overall `controls` COVERED. It exits 0 for record coverage only. Neither command reads financial evidence or validates 700. Both lists are required for this phase. Pass an empty list by giving its flag without IDs. An invalid digest or malformed input exits 3. A planning run alone can exit 0 even when the budget is insufficient.

| `decompose` phase | Exit code |
|---|---|
| Plan only | 0 for a valid plan, even when the proposed records exceed the budget |
| IDs supplied | 0 for overall `controls` COVERED and 2 for BLOCKED. A missing mandatory request blocks coverage even if the claim records are complete. |
| [Check passages](passages.md) | 0 for LOCATED and 2 for REVIEW |
| Invalid inputs | 3 |

- **Claim records · 주장 근거** require at least one complete route of inspected **and** cited IDs per condition. A citation to an unopened record blocks reliance. Check `missing_for_claim` and `citations_without_access`.
- **Procedures · 요청 절차** require access to the actual requested material. Opening a file cannot establish that a procedure ran. Verify performance separately. An item without specified evidence keeps coverage unresolved. Inspect `missing_for_requests` even if `claim_records` is COVERED.
- **Overall controls · 검토 상태** also reflect any excess openings. BLOCKED may leave the claim itself supported and a procedure open. COVERED still requires inspecting content, resolving contradictory evidence and applying the rule. `opened_outside_plan` is informational. Preserve all adverse observations.

The digest covers the base plan only. Record the budget, checklist, actual openings, citations and decisions separately. Supplied IDs cannot authenticate access or prove completeness, source independence or chronology. A plan can omit a necessary condition. For real records use the [linked review](linked-review.md) to check the approved scope, source files, calculations and outstanding procedures. The structured review and this optional planning control are separate commands.
