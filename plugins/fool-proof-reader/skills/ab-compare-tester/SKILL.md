---
name: ab-compare-tester
description: "Use AB-compare-tester to compare two subjects across every relevant quantitative and qualitative metric in a grouped Excel workbook (.xlsx). Use for A와 B 전 항목 비교, 두 대상의 차이점과 공통점, 지표별 비교표, or 엑셀 비교표. Exclude statistical A/B experiments, significance tests and sample sizing."
---

# AB-compare-tester · 두 대상의 종합 비교

**Deterministic checks · 결정론적 검증.** Run every executable check in code. For numerical claims use the [Python calculation guide](../../references/calculations.md). Never use model arithmetic as verification. Recompute material derived inputs on each side before comparing them. Retain their evidence. Require the exporter’s Python check of workbook formulas and stored results. Python checks each A/B metric pair, formula and cached result against the comparison packet. A discrepancy blocks the file. Record HOLD for the comparison, name the failed check and rerun after resolving it. Keep any unverified original value open. If execution is blocked, record HOLD for the affected claim and state the missing test.

Deliver a working **.xlsx** with A and B side by side, one row per metric. Keep similarities, differences, features unique to either side and unanswered questions visible.

> $ab-compare-tester Compare the two attached supplier proposals for our July launch across every relevant metric. Group the rows and flag any gaps that could change the launch date. Return an Excel workbook.

## Discover the metrics · 비교 지표 찾기

1. Name A and B precisely, including versions and dates where relevant. State the question, scope and constraints. For an open comparison, cover the full subject without assuming the user wants a recommendation.
2. Follow the [discovery and coverage checklist](../../templates/comparison.md). Inventory A on its own. Start a fresh list for B from its own evidence. Independently ask what the decision requires and what a domain specialist would check even if neither source mentions it.
3. Combine all four lists. Test each item against both sides. Merge synonyms only when definitions match. Keep one-sided metrics and rows where both values are unknown. Repeat the checklist’s stop test until a full pass adds no new relevant metrics.

## Organize and compare · 분류와 비교 기준

- Group related metrics under shared headings, broad to specific. Use **1–5 consecutive category levels** per path. The metric sits outside the five. Leave unused levels blank. Split large groups wherever a useful distinction exists and avoid padding short paths.
- Under `Delivery → Lead time`, separate promised and observed days. A deeper path such as `Cost → Operations → Utilities → Electricity → Peak demand` can group billed kW and the tariff per kW per month.
- Define the same unit, denominator, period, population, conditions and thresholds for both sides. Preserve original values and document conversions. Compare quantities only on a common basis. Describe qualitative differences using the same criteria. Flag mismatched evidence and state what would resolve it.
- Cite the source location and date for each side when available. Distinguish observations from estimates. For an unknown, record what was checked and what remains missing. Use zero or “No” only with supporting evidence. Explain each “N/A”.

In the [age example](../../references/comparison-frames.md), 홍익 and 영희 both fall in `> 30`. Age 30 belongs to `≤ 30`. Exact ages and sex remain unknown. Sharing a band cannot establish an age ranking.

## Build and verify · 엑셀 결과물

Prepare the input using the [workbook instructions](../../references/ab-compare.md). Run this command from the unpacked plugin root.

```text
python -B . ab-compare comparison.json comparison.xlsx
```

Reopen the workbook. Reconcile metric counts and paths against the checklist. Spot-check both sources, any conversions, boundary cases and missing values. Confirm that labels and values are readable. Deliver the file with a brief account of key differences, unresolved gaps and their impact. Apply weights or choose a winner only when requested and the decision criteria support it.
