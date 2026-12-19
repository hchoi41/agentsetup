# Fool-proof-reader

A local verification toolkit. Start with the conclusion you want to use. Keep the original claim, the applicable rule, what the records show and the work still open.

**The sealed v6 guidance did not meet its adoption screen.** Use it with independent review. The [test record and all ten disagreements](references/checks-v6.md) explain what the executable checks establish and what remains uncertain.

## Give the assistant one sentence · 한 문장으로 검증 요청하기

> Verify this analysis. Decide what to check, run the checks and show the strongest statement the evidence supports.
>
> 이 분석 결과를 검증해줘. 검증 항목은 네가 정하고, 실제로 확인한 내용과 아직 필요한 근거를 나눠서 알려줘.

Attach the analysis or paste the claim. The assistant prepares the checks. For a limited review, say “Only check these items.” For an independent comparison, ask for a recorded plan **before** showing your list. If the list is already visible, request an informed comparison. See the [three review modes](references/linked-review.md).

**Limited time or access?** Ask which records could settle the decision within the budget. Use the [record check](references/records.md) before and after opening files. Treat an early list based on titles as provisional. Confirm the actual clauses before relying on a positive decision. The [passage check](references/passages.md) traces quotations to each file and line.

## Try one case locally · 예시 실행

In the folder with the ZIP, use Python 3.11 or later. These commands work without plugin installation. Quote sample names beginning with @ in PowerShell.

```powershell
python -B .\20261219_create_skill_foolproof_plugin_draft_v6.zip review '@late'
python -B .\20261219_create_skill_foolproof_plugin_draft_v6.zip review '@procedure'
python -B .\20261219_create_skill_foolproof_plugin_draft_v6.zip review '@clean'
```

| Case | What the evidence shows | Review |
|---|---|---|
| `@late` | The amount matches USD 2,000. One eligible delivery missed its cutoff. | FAIL · exit 1 |
| `@procedure` | The rebate and all four carrier times check out. The requested check against the depot archive is open. | HOLD · exit 2 |
| `@clean` | The amount and all four individual deliveries satisfy the specified rules. | PASS · exit 0 |

To see which records carry the decision, add `--sensitivity`. The program removes access to one available record and its declared copies in memory, then recalculates the finding and requested work. It keeps every original source, conflict and verdict intact. For a decision supported by interchangeable records, [try losing two records at once](references/loss.md).

All three are fictional. A counterexample or unresolved procedure can be the correct result of a successful check. Run `python -B . test` after extraction from the folder containing `__main__.py`. Seven skills share the two manifests. Direct calculation and review use standard Python. Use [Excel and R](references/inspection.md) to change a cutoff example, try a rounding tie or repeat the calculations. Exporting Excel files also requires the Codex spreadsheet runtime.

**For a real decision**, verify scope, document purpose, approved versions, the original evidence and the user's instructions. Keep the review pending wherever a material judgment remains. A successful calculation alone cannot supply an authentic source, prove causation or authorize action. See [v6 compatibility](references/changes-v6.md).

## Decide what to verify · 검증 항목과 적용 기준
> $claim-decomposer Check the claim that operating profit rose 15% because of production efficiency. Derive the checks first. Compare your list with mine once I share it, then use $rule-verifier on each disputed condition.

Use [claim-decomposer](skills/claim-decomposer/SKILL.md) to choose the checks, keep your own list, or compare both. For an existing check go straight to [rule-verifier](skills/rule-verifier/SKILL.md). You can use plain language. The optional CLI inspects structured records prepared by the reviewer.

From the extracted directory, try these fictional examples. In PowerShell quote names beginning with @.

```powershell
python -B . decompose '@close' --passages '@close' --budget 2
Rscript --vanilla fpr/examples/close-recheck.R
python -B . decompose '@fx' --inventory '@fx' --checklist '@fx'
python -B . verify-rule '@fx'
python -B . verify-rule '@lift'
python -B . verify-rule '@rebate'
Rscript --vanilla fpr/examples/recheck.R
```

The first two commands locate the evidence for an illustrative close and repeat the loss of 700 in base R. The FX plan then exposes missing collections data. The next command uses a completed example and identifies an overstatement of KRW 600,000. A signed net conversion test gives −1 percentage point. These two deliberate failures exit 1. The rebate matches USD 2,000 and exits 0. [Base R](fpr/examples/recheck.R) reads the three example CSVs and recalculates the figures separately. It also checks alternative evidence for a hold, a fixed-mix price card, and exact versus rounded profit growth, including half ties. See [checklist comparison](references/claim-checks.md) and [the register format](references/authority.md) for your own evidence.

## Verify a number and its published value · 수치 검증

For each important number, run [the Python check](references/calculations.md) against a frozen source. Compare the actual reported value, then assess the evidence and interpretation. Models can choose questions and explain discrepancies. Arithmetic approval requires execution.

```powershell
python -B . calc '@orders' --source '@orders'
python -B . calc '@wrong' --source '@orders'
python -B . grade '@orders' --source '@orders' --report '@altered'
```

These commands assume an extracted copy. The first reproduces USD 120. The second catches a reported USD 121. The third reproduces the correct calculation and catches a later change to USD 121 in the delivered table. The last two commands intentionally exit 1.

**Moving from v3.** A text-only review still shows its evidence coverage. Its automated verdict stays HOLD when the record alone would pass. Use [a structured claim](fpr/examples/review.json) and supply the original CSV explicitly. In a numerical ledger, link the data check with `"computed": "formula"` and a same-source second procedure with `"computed": "crosscheck"`. Omit status and result on both. Python fills those from the current run. Arithmetic, coverage and human judgment remain visible separately. A successful run does not certify the source, selected rule or surrounding prose.

## Compare A and B in Excel

Ask **AB-compare-tester** to compare two subjects across all relevant metrics. It builds a side-by-side workbook, groups related metrics up to five levels deep and lists gaps in the evidence. Run a complete example with the following command.

```powershell
python -B .\20261219_create_skill_foolproof_plugin_draft_v6.zip ab-compare '@orders' orders.xlsx
```

Use `@age` for the 홍익 and 영희 example or pass your own [JSON file](references/ab-compare.md). Start with the [discovery checklist](templates/comparison.md). Use `test --xlsx` to include the workbook and tampering tests.

## Which result needs checking?

| Start here | Use it to | Keep |
|---|---|---|
| [Claim decomposer](skills/claim-decomposer/SKILL.md) | Choose what would establish or overturn the conclusion | Original lists, dependencies, criteria and gaps |
| [Rule verifier](skills/rule-verifier/SKILL.md) | Apply the relevant rule to the evidence | Authority, applicable version, exact comparison and limits |
| [Sixth-sense-sigma](skills/sixth-sense-sigma/SKILL.md) | Turn a suspicious result into a testable question and choose evidence | Claim, scope, rigor, method and gap |
| [Red-devil-teaming](skills/red-devil-teaming/SKILL.md) | Challenge the inference with a rival explanation or independent path | Counterexample, prediction and decision impact |
| [Visual-grammar](skills/visual-grammar/SKILL.md) | Choose the frame that forces the relevant comparison | What the rule reveals, hides or leaves unclassified |
| [AB-compare-tester](skills/ab-compare-tester/SKILL.md) | Inventory A and B across all meaningful metrics and expose one-sided evidence | Grouped XLSX, up to five category levels, definitions, sources and gaps |
| [Monte-steps-simulation](skills/monte-steps-simulation/SKILL.md) | Locate a failing step and test its reproducibility | Replay recipe, x of n comparable attempts and known issue |

The grading defaults are draft design choices. Visual-grammar starts with the choice of comparison and uses formatting to test it. [Compare 홍익 and 영희](references/comparison-frames.md) to see when the question calls for a different frame. Monte-steps-simulation follows the clarified purpose of locating errors and testing replication. A documented issue can remain open when the cause or repair is unknown.

## Demo rule R1

In [the source](fpr/examples/source.csv), include USD orders A through D once each. Exclude training order E. Use the signed amounts. The control total is USD 120.

| Claim | Evidence | Result |
|---|---|---|
| The included orders net to USD 120. | 100 + 20 − 20 + 20 | PASS for the fixture |
| The [report](fpr/examples/report.csv) covers each order exactly once. | Both sides have four rows and USD 120. B appears twice and D is absent. | FAIL |
| The [control](fpr/examples/control.csv) covers each included order. | Reordered rows match by ID, amount, unit and label. | PASS |
| These orders reconcile to a live ERP. | No live ERP evidence was provided. | HOLD |

A separate order example converts 4 × EUR 11.86 using 1.10 instead of the synthetic rule of 1.20. The charge is correct for the amount received. A duplicated receipt line has its own failure signature. Compare the recorded state before interpreting replay counts.

## Working materials

1. [Select methods](references/methods.md) and fill the [checklist](templates/checklist.md).
2. Run a [separate calculation or team check](templates/independent-check.md) when it adds evidence.
3. Consult the [command and file formats](references/harness.md). Start with the sample [review](fpr/examples/review.json) or [trace](fpr/examples/trace.json).
4. [Grade the claim](references/grading.md) and keep a [known issue or open observation](templates/issue.md) for each material unresolved fault.

Keep source files, expectations and observations apart. Record limits before sharing a decision. The tools recompute decimal claims, compare labelled CSV rows, diagnose a linear JSON trace, check an evidence ledger and export paired observations to Excel. They cannot authenticate sources, prove that the metric inventory is complete or confirm a root cause on their own.
