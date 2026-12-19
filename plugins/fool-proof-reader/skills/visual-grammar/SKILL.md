---
name: visual-grammar
description: "Choose and test a comparison frame for an analysis. Use when a matrix, table, label, alignment or emphasis makes a difference visible or hides it. Ask which rule applies and what comparison it forces. Use for 비교 틀 선택, 비교 기준, 2×2 매트릭스, 라벨 누락 and 서식으로 데이터 검증."
---

# Visual-grammar

**Deterministic checks · 결정론적 검증.** Run every executable check in code. For numerical claims use the [Python calculation guide](../../references/calculations.md). Never use model arithmetic as verification. Execute each boundary, bucket and membership rule. Reconcile the resulting IDs, counts and sums before and after the change of frame. Check unclassified and multiply classified records separately. If execution is blocked, record HOLD for the affected claim and state the missing test.

A frame forces a comparison. Choosing which rule to apply is itself part of verifying the analysis.

**Start with the question.** What must the reader compare to decide whether the claim holds? Before putting anything in a cell, say why these axes, categories or visual rules suit that comparison. Name one difference the frame could hide that would matter to the decision.

## Choose the frame · 비교 틀 선택

| What the reader needs to compare | A frame to try | Check its limits |
|---|---|---|
| Membership on either side of one threshold | A split or one labelled column | Where does the boundary go? Would exact values change the answer? |
| The intersection of two binary criteria | A 2×2 matrix | Does each axis matter to the question? Can each case be placed from evidence? |
| Two subjects across several properties | A side-by-side table, one property per row | Can the reader compare like units, definitions and dates across each row? |
| The same two criteria under a third condition | Repeat the same matrix for each condition | Keep the original axes and boundaries fixed. Check coverage across panels. |
| A difference in magnitude or order | Exact values, a common scale or a ranked view | Do the bands hide the gap or reverse the visible order? |

## Apply and reconsider · 적용과 재검토

1. **State the rule.** Identify the items, required evidence, units, boundary cases and how to handle overlaps, missing facts and exclusions. Keep the source intact.
2. **Try to place each item.** Record what falls together, separates, fits nowhere or fits more than once. Keep unplaced items visible. A blank cell, an unknown value and a zero count mean different things.
3. **Challenge the choice.** Ask whether two cases could occupy the same cell and still give different answers to the original question. If so, try a frame that preserves the missing distinction. If the needed fact was never observed, identify that gap.
4. **Revisit the frame when the question grows.** Keep it if the new detail leaves the decision unchanged. Add a view, split into comparable panels or replace it when another property matters. Say which conclusion survives and which was specific to the first rule.

**Example.** 홍익 and 영희 are both over 30. A split at 30 puts both on the same side. It cannot rank their ages. Sex as a second axis might separate them if that distinction is relevant and the categories are known. Their names supply no evidence for it. See the [worked comparison](../../references/comparison-frames.md) for two possible matrices and a change of frame.

For an exhaustive comparison of two subjects, pass the chosen frame and missing distinctions to [AB-compare-tester](../ab-compare-tester/SKILL.md). Its Excel outline allows up to five levels of groups.

## Use formatting to test the chosen rule · 서식으로 검증

Once the comparison is clear, apply one rule at a time. Keep the before and after views and identify which rule first exposes an exception.

| Pass | Apply one rule | Inspect what the rule exposes |
|---|---|---|
| 1. Line up | Place expected and reported rows side by side using a stable key. Keep both unmatched sides. | Missing, extra, repeated or shifted rows, including filtered or hidden data |
| 2. Label | Give each in-scope row its expected label and compare it with the existing one. | Blank labels, unexpected categories, conflicting mappings, explicit exclusions and their reasons |
| 3. Align units | Show unit, period, sign and precision next to each value. Use consistent decimal alignment. | Text numbers, cross-unit comparisons, rounded-away differences, blanks rendered as zero |
| 4. Emphasize exceptions | Mark deviations in a separate column with a text reason. Keep normal rows accessible. | Every item left outside the rule, including an exception hidden by a filter, subtotal or merged cell |
| 5. Reconcile | Compare counts and amounts by unit and by key before and after each transformation. | Offsetting variances, changed data and differences hidden by the grand total |

Keep one before/after observation per rule, with the key and location. Make sure formatting alone did not change any raw values. Distinguish an approved exclusion from a missing item. A surprising color only identifies a candidate.

When one included source row should match one report row, export read-only UTF-8 copies following the [CSV contract](../../references/harness.md). From the unpacked plugin root run:

```text
python -B . match fpr/examples/source.csv fpr/examples/report.csv
python -B . match fpr/examples/source.csv fpr/examples/control.csv
```

The first example deliberately fails. Both files show four in-scope rows totalling USD 120. B appears twice, D is absent and E is explicitly excluded. The reordered control passes. The command tests this one-to-one rule only. It cannot choose the right frame. For a legitimate many-to-many mapping, first define the allocation rule. Inspect workbook formulas, filters, formatting, hidden rows and rendered appearance separately when applicable.

## Return

Give the question, the frame and why it fits, what it forces the reader to compare, what it hides, and the narrowest supported conclusion. If the frame changes, show the original and revised readings side by side. List any exceptions with their source locations and impact. For a transformation that introduced an error, preserve both sides and use [Monte-steps-simulation](../monte-steps-simulation/SKILL.md).
