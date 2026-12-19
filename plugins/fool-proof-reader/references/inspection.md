# Inspect a result in Excel or R · 계산과 판정 재현

**Can the total be right and the conclusion still fail?** In the fictional `@late` case the rebate is correct. Four deliveries have the same four recorded times as a clean comparison file. Two times belong to different deliveries. One now misses its own cutoff.

## Start with Excel · 엑셀 실험

If you already have the example workbook, open a copy. Otherwise extract the package, open PowerShell in the folder with `__main__.py` and choose a new output folder.

```powershell
python -B . review '@late' --out review-example --xlsx --sensitivity
```

An exit code of 1 here means the late delivery contradicted the claim. Open `review-example/review.xlsx`. Exporting a workbook uses the [Codex spreadsheet runtime](ab-compare.md). Omit `--xlsx` for a report and base R replay that require only Python 3.11+ to create. The Excel file contains no macros or connections. Recalculate after edits.

| Where to look | What to do | What to expect |
|---|---|---|
| Decision | Read C9, C10 and F6 | The reported amount passes, the delivery condition fails and the combined review fails. |
| Members | Match every part of the key to the roster and input lines | D-A, 47, r3, 2026-05-02 arrived at 10:59 UTC. It had to arrive **before** 10:20. |
| Experiment | Set the yellow F6 to 620, then to 619 | Exactly 10:20 fails. 10:19 passes. The observation is 39 minutes after 10:20 and 40 minutes from the last qualifying whole minute. |
| Experiment | Leave F6 at 619 and set F8 to 659 | The two times have traded places. All four meet their own deadlines. Both totals are 2,546 minutes. Compare H11 with the recorded result on Decision. |
| Recalculate | Set the yellow D6 to 120000.25 | After the 20,000 deduction the 2% rebate is 2,000.005. Ties round away from zero. The amount due is 2,000.01, so the report is one cent short. |
| Recalculate | Set D9 to 2000.01 | The trial matches. The original report and the overall decision stay fixed. |
| Sensitivity | Compare the carrier and sales rows | Losing access to the carrier log removes the decisive timing evidence. Losing access to the sales ledger leaves the late delivery established. |

Keep the original untouched. A suggested swap illustrates a test of the inference. It does not establish a transposition in the source or authorize changing one. For a genuine correction, preserve the prior export, obtain the corrected source, repeat the review and compare the two results.

### What appears in another review

- Decision records the review, substantive finding and status of requested work. Read Requests when a procedure remains open. Compare Routes, Rules, Screening and Sources before relying on a positive finding.
- With the optional `--sensitivity` flag, Sensitivity shows one hypothetical loss of access at a time. The reported finding always uses the full available evidence. A missing copy does not remove its parent. Losing a parent blocks dependent copies. A source that changes only a requested procedure still matters.
- Candidates appears for contested provisions. Match input `[1]` and `[2]` to Candidate 1 and Candidate 2 in `review.txt`. For `@policies`, one delivery at exactly 10:20 fails a strict test and passes an inclusive one. When terms agree, a common conditional result still leaves authority open.
- Experiment appears for the first eligible universal test. It needs a single complete route with one integer observation and limit per member, each at most 10¹² in magnitude. Whole minutes of the UTC day run from 0 through 1,439. A suggested swap is optional. Blank, erroneous or invalid trial inputs keep the affected test open. Another decisive violation can still defeat “all”.
- Recalculate covers the first eligible net amount times a constant rate, rounded once to two decimals with half ties away from zero. The case must have one rule, one route, no exclusions or context-only inputs, and a reported amount. Amount inputs are limited to cents and 100 million in magnitude. Rates must be positive whole basis points through 100%. Compare D13 through D16 with the recorded values in C. Amounts retains the exact inputs.
- The workbook supports up to 2,000 individual comparisons, including conditional readings, and 6,000 rows across its main tables. Length and layout limits also apply. If a report cannot fit, export the full machine-readable result without `--xlsx`. The workbook is an inspection copy. Do not infer that omitted judgments have passed.

## Recompute from original rows · 원자료로 재계산

For a separate calculation using just base R, run the [example script](../fpr/examples/cases/reperform.R) from the extracted folder or source it in RStudio.

```powershell
Rscript --vanilla fpr/examples/cases/reperform.R
```

This standalone script reads the fictional sales and delivery files directly. It reconstructs the net rebate and tests the reported amounts. It compares the full delivery keys with the roster and checks the strict time boundary. It shows the same total in the two different assignments. It assumes the stated exercise rules and cannot establish which document governs a real case.

## Recompute exported operations · 계산 과정 재실행

```powershell
Rscript --vanilla review-example/recheck.R
```

This second script reads `operations.csv`, `predicates.csv` and `members.csv` from its own folder. It recomputes the arithmetic in base R using fractions, including explicit handling of rounding ties. The `reading` column separates selected tests from conditional `candidate_1`, `candidate_2` and subsequent tests. Only executed numerical predicates and decisive individual comparisons appear. The full record retains gaps, missing members and objections. The script stops when an integer intermediate could reach 2⁴⁶ in magnitude. Treat an unavailable replay as pending.

Matching the exported arithmetic does not independently validate the input transcription, source, scope, applicable rule, completeness of the key set or approval. A replay of zero tests supplies no numerical support. Check the raw files separately for consequential decisions.

## Protect the report · 파일 변경 확인

Keep the export receipt SHA-256 printed by the original command separately. In PowerShell assign that previously retained value to `$receipt`.

```powershell
python -B . check-export review-example --pin $receipt
```

This checks only the files named by the receipt. INTACT means those bytes still match. An intact report can contain a failed claim. A missing prior digest gives UNCONFIRMED. A changed export calls for inspection, including possible edits to an Excel copy. Extra files outside the receipt are unverified. The export digest, reviewed case digest and pre-disclosure design digest serve three different purposes. Never substitute one for another.

See [the linked review workflow](linked-review.md) for selecting evidence and preparing a case.
