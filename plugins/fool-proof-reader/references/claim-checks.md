# Plan the checks · 검증 항목 설계

Use [claim-decomposer](../skills/claim-decomposer/SKILL.md) in ordinary language. The optional `decompose` command checks a proposed plan for missing dependencies and compares two structured lists. A reviewer still decides which assertions matter and whether a document can establish them.

## Worked example · 손익 변동

> Did operating profit rise 15% because of production efficiency? Make your list first. I will share mine afterwards.

Illustrative first pass, saved before reading the other list.

| ID | Check | What would establish it |
|---|---|---|
| P1 | Are the two years comparable? | Same group, currency, accounting policy and comparable period. Reconcile changes first. |
| P2 | What were both totals? | Approved group statements or a subsidiary reconstruction with eliminations. |
| P3 | Was growth exactly 15%? | From P1 and P2, test the signed change against the positive starting amount. |
| P4 | Did efficiency change the result? | Reconcile operational efficiency to cost, holding mix, input prices and output comparable. Check timing and plausible rival explanations. Determine whether the claim means any contribution or a specific share. |

The second list arrives. Retain it and compare conditions side by side.

| User's exact words | Link | Decision consequence |
|---|---|---|
| “Check the group and both years.” | P1 | Same concern. Confirm which reporting basis applies. |
| “Rebuild profit from the subsidiary accounts.” | P2 | An alternate source may establish the totals. The specifically requested reconstruction still needs doing. |
| “15% after rounding is fine.” | P3 | Different criteria. Record both results and identify the rule governing the presentation. |
| “Check the currency label on the slide.” | User only | Inspect the slide before clearing the presentation. |
| — | P4 only | A causal explanation needs additional evidence. |

Assume the comparable signed totals in B2 and B3 are 8,000 and 9,200 in USD thousands. Verify the rate in Excel with `=(B3-B2)/B2` formatted as a percentage. Exact equality uses `=100*(B3-B2)=15*B2`. For the specified whole-percent comparison use `=ROUND(100*(B3-B2)/B2,0)=15`. Both pass here. Try B3 = 9,184. The exact test fails and the rounded test passes. At B3 = 9,160 the result is exactly 14.5%. This example rounds ties away from zero as Excel ROUND does, giving 15%. Base R round() uses ties to even, so the R example uses integer arithmetic to apply the Excel convention. Check the same controls in [R](../fpr/examples/recheck.R).

If P1 and P2 establish the assumed totals on the same basis, the supported sentence is “Operating profit rose 15%.” Until then the result is conditional. Hold the causal attribution, requested reconstruction and slide label separately until their evidence is available. Ask for a cost bridge and underlying operational records, consolidation detail and the slide. A bridge can quantify a contribution without establishing causation by itself.

## Check a plan and compare lists

Run from the extracted folder. The bundled [FX plan](../fpr/examples/fx-plan.json), [inventory](../fpr/examples/fx-inventory.json) and [user list](../fpr/examples/fx-user.json) are fictional. Use them as editable examples. The CLI reads UTF-8 JSON and writes JSON to standard output. No supplied instructions are executed.

```powershell
$first = python -B . decompose '@fx' | ConvertFrom-Json
python -B . decompose '@fx' --frozen $first.plan_sha256 --inventory '@fx' --checklist '@fx'
```

Replace each named example with a local file for another case. Before opening the second list, retain the original first list, its digest, date, which records were visible and the reviewer. A changed plan fails the optional frozen comparison. The digest covers the normalized JSON, including list order. It cannot prove who saw which list first.

- **Plan.** Supply `claim`, `scope` and a nonempty `checks` array. Each check has unique `id`, `question`, `criterion`, `evidence` and optional `after` prerequisite IDs. A circular or undefined dependency is invalid. Use one ID for a single condition. A causal assertion and its underlying number need separate IDs.
- **Evidence.** In `[["opening","receipts"],["reconciled_balance"]]`, either the first two sources together or the last source alone can support this step. A route is a candidate until its contents are checked. `--inventory` maps each known source ID to a locator. Absent inventory means no files have yet been located. The shortest missing route appears first. Choose by reliability and effort. If a listed file is insufficient, remove its ID from the working inventory, keep its location and the reason in the review log and rerun with the remaining assets.
- **Checklist.** `--checklist` is an ordered array with user `id` and verbatim `text`. Map each matched item using `maps_to` after freezing the plan. Omit it for user-only items. Optional `criterion` and `evidence` expose differences. Several user items can refer to one check. Keep a compound item verbatim in the original report. In the comparison input represent it by subparts U2a and U2b with verbatim excerpts, one mapping each. Retain the link to U2. Do not enter U2 as a second, unmapped copy. Exact wording and route comparisons are mechanical. Only an informed reviewer can decide semantic agreement. If the user supplied only a list, derive a plan limited to that list and do not call it independent.

The example shows why two dated cash receipts are insufficient. The amounts or a reconciled closing balance are missing. `principal` blocks `fx`. The rate check can still go ahead. The separate user request U2 requires a bank record, even after a reconciled rollforward resolves the balance. The original plan gaps, missing user evidence and items without a specified user source are recorded separately in `checks_with_gaps`, `user_checks_with_gaps` and `user_evidence_unspecified`. Only after reading the listed records can a reviewer confirm coverage. After retrieving the missing evidence, test the assertion with [rule-verifier](authority.md). A completed planning command exits 0 even when gaps remain. Do not use its exit code as a verdict.
