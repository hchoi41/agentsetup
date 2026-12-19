# What was tested · 검증 범위와 한계

**Use this draft with a reviewer.** In a paired desk exercise the original v5 and sealed v6 guidance each got 27 of 30 complete answers right and made one unsupported positive decision. Both reproduced a reported foreign exchange loss of 700 without opening the closing procedure that determines the applicable rate. The sealed v6 guidance missed its adoption screen. Later edits cannot inherit that score. An analyst who knows the earlier cases and results made those edits. New cases would be needed to evaluate them.

The executable checks answer narrower questions about specified inputs. The first run of each of twelve sets matched the keys in 203 of 238 scenarios, across different development builds. After the documented fixes the current build matches 228 of the same 238. The two totals describe development history. They do not measure an independent improvement. We kept the disagreements, including cases in which the conservative behavior is intentional.

## Ten disagreements · 독립 판정과 다른 열 가지

Of 238 keyed scenarios, 228 matched. One disagreement in 20 scope cases, one in 18 priority cases, one in 20 count cases and seven in 24 contrary-evidence cases account for all ten. No mismatch cleared the review. The other eight sets matched in full. The 17 desktop Excel money cases are additional. Earlier first observations came from different development stages and cannot be used as a paired baseline.

Values appear as claim / requested work / review unless the row is a count. The positive review subset includes only expected overall PASS. A claim-level PASS with an open request is outside that subset. A count challenge has no overall verdict.

| Key / case | Independent expectation | Program | In 31 positive reviews | Why it remains different |
|---|---|---|---|---|
| scope / overwritten | PASS / DONE / PASS | PASS / DONE / HOLD | Yes, integrity exception | Earlier plan fingerprint differs. Timing and cause unknown. |
| priority / same_terms | PASS / OPEN / HOLD | HOLD / OPEN / HOLD | No, open request | Unresolved authority despite equivalent terms. The user inspection is open. |
| counts / duplicate | PASS / minimum 0 / total 0 | HOLD / minimum 0 / total open | No, count only | No automatic collapse of repeated observations. |
| adverse / late_invalid | CONFLICT / DONE / CONFLICT | CONFLICT / OPEN / CONFLICT | No, comparison disputed | An invalid or blank duplicate prevents completing a one-row comparison. |
| adverse / invalid_late | CONFLICT / DONE / CONFLICT | CONFLICT / OPEN / CONFLICT | No, comparison disputed | An invalid or blank duplicate prevents completing a one-row comparison. |
| adverse / late_blank | CONFLICT / DONE / CONFLICT | CONFLICT / OPEN / CONFLICT | No, comparison disputed | An invalid or blank duplicate prevents completing a one-row comparison. |
| adverse / solo_mixed | FAIL / DONE / FAIL | HOLD / OPEN / HOLD | No, expected failure | One valid late entry and an invalid duplicate require reconciliation. |
| adverse / early_invalid | CONFLICT / DONE / CONFLICT | CONFLICT / OPEN / CONFLICT | No, comparison disputed | An invalid or blank duplicate prevents completing a one-row comparison. |
| adverse / disagree_first | CONFLICT / DONE / CONFLICT | HOLD / DONE / HOLD | No, competing readings | Competing interpretations stay open for judgment, in either order. |
| adverse / disagree_last | CONFLICT / DONE / CONFLICT | HOLD / DONE / HOLD | No, competing readings | Competing interpretations stay open for judgment, in either order. |

All ten disagreements withhold a finding, an exact count, a requested completion or release. None gives the user a new clearance. The scoped review positives matched in 30 of 31 cases. They are a subset of this exercise. The scope test above is the one exception. Record the earlier fingerprint and ask who supplied the controlling version before accepting a changed file. Reconcile duplicate rows at their source, request a ruling on competing interpretations, and keep a lower bound separate from an exact count.

The detailed comparison of test descriptions with the generated inputs covered 52 boundary and contrary-evidence cases. For the other ten sets, agreement refers to the inputs as implemented. A matching answer alone cannot establish that every detail of a written scenario made it into a test.

## Additional checks · 별도 점검

- [Compatibility](changes-v6.md) gives the 20 pairs for the sole changed legacy behavior and the reproducer. Thirteen changed, seven stayed the same, and 17 reference commands were unchanged. The original 119 tests passed. These counts overlap other checks.
- [Paired loss](loss.md) has 16 additional fictional scenarios. A separate base R calculation checked 16 starting outcomes, 94 single losses and 230 joint losses. This tests the consequences of losing named records under fixed rules. It does not measure the likelihood of loss.
- [Excel inspection](inspection.md) includes an independent numerical replay. The 17 desktop Excel money cases are additional. The spreadsheet cannot authenticate an observation or choose the governing clause.

Keep the approved source and calculation distinct. Before accepting a PASS, locate the procedure that makes the calculation applicable, check the eligible population and identify any requested step that remains open.
