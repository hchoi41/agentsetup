# Recompute a reported value · 수치 재계산

Use the language model to identify a testable claim, explain the definition and look for missing evidence. Run the calculation in Python. Carry the resulting value and unit into the analysis directly. If the rule cannot run, leave the numerical conclusion open.

## Three checks for the same number

| Question | Command | Limit |
|---|---|---|
| Does the number follow from the supplied inputs and rule? | `calc` | One structured numerical claim per run |
| Did the number reach the delivered table unchanged? | Add `--report` | One exact metric ID in the supplied CSV. Without this file the published row stays UNTESTED |
| Do the required sources and checks support that claim? | `grade` | Includes fresh calculation and declared coverage. The reviewer still inspects source quality, definitions, excluded rows and narrative |

From the extracted plugin root, use these three examples. The third intentionally exits 1.

```powershell
python -B . calc '@ratio' --source '@ratio'
python -B . grade '@orders' --source '@orders' --report '@published'
python -B . grade '@orders' --source '@orders' --report '@altered'
```

The synthetic approval share is 7 of 11 decided claims, or 63.64%. The four included orders net to USD 120. The altered table shows USD 121. A correct calculation and a changed final table can coexist.

## Use your own snapshot · 원자료 고정

1. Identify the metric and rule before checking the reported result. Save an authorized UTF-8 CSV. Keep original file, extraction query, parameters, date, record keys, units and source locator. Use one stable row ID per quantity. Retain signs. Leave zero distinct from missing.
2. Run `python -B . fingerprint source.csv`. Compare the row count, units and exclusions with the intended population. Record the SHA-256 against this frozen export before running the analysis. A checksum binds bytes, including line endings. It cannot establish origin or completeness. Investigate changed bytes before accepting a new fingerprint.
3. Copy [orders.json](../fpr/examples/orders.json) for a calculation or [review.json](../fpr/examples/review.json) for a full review. Replace the example claim, source digest, rule, expression, exclusions, precision and evidence with the actual ones. A standalone calculation can omit `crosscheck`. In a review that requires a second calculation, its absence leaves that requirement unmet and the claim on HOLD. Use [ratio.json](../fpr/examples/ratio.json) for a nested denominator.
4. Run `python -B . calc metric.json --source source.csv`. To check a delivered value directly, use a read-only export with the metric ID and add `--report published.csv`. For an evidence ledger run `python -B . grade review.json --source source.csv --report published.csv`. Keep JSON output and exit status. On PowerShell 7 use `$LASTEXITCODE` immediately after running.
5. Use the returned `verified_line` only within its numerical scope. Check the report row again after any edit. Attach the source and report digests, expression, exact fraction, reported amount, computed amount, difference, unit, exclusions, precision, coverage gaps and reviewer judgment. Run once per material figure. A source omission, mistaken formula, sign convention or wrong denominator can survive a perfect recomputation.

## Input contract · 입력 규칙

Use [source.csv](../fpr/examples/source.csv) or [ratio.csv](../fpr/examples/ratio.csv) as a model. Required columns are `id,amount,unit`. Optional columns are `label,exclude_reason`. IDs and units are exact and case sensitive. Use a period as the decimal separator, up to 30 integer digits and 12 fractional digits. Use quoted plain decimal strings in JSON. A missing value on an included row blocks the check. Exclusions must appear in both the source and `calculation.exclude` with matching IDs and reasons. Every included ID must be used. Every reference in both expressions must resolve to an included ID. Referencing an excluded or unknown ID returns HOLD (exit 2). A report uses the same first three columns, unique IDs and no exclusions. Its `id` must exactly equal `claim.metric`. Other report rows receive no assurance. See [a matching publication](../fpr/examples/published.csv).

The `claim` has `metric`, `reported` and `unit`. The `calculation` has `source_sha256`, a human-readable `rule`, `formula`, `places` (0–12), `rounding` and `exclude` (an empty object if none). An expression consists of `op` and an `args` list of row IDs or nested expressions. No user-supplied code runs. Use unscaled ratios in unit `1`. A value in unit `%` is already a percentage, for example 12.5 for 12.5%.

| Operation | Meaning and constraint |
|---|---|
| `sum`, `mean` | One or more like-unit quantities. Mean weights arguments equally. A nested mean needs a justified weighting rule. |
| `count` | Count distinct direct row IDs, output unit `rows`. Zero amounts count. |
| `subtract` | First minus second, like units |
| `multiply` | Two factors, at least one in unit `1` |
| `apply_rate` | Quantity times an explicit rate. USD × KRW/USD returns KRW. Use case-sensitive simple unit codes that start with a letter. |
| `share_pct` | Event count divided by positive eligible count, times 100. Both counts must be whole numbers with events between zero and the denominator, inclusive. |
| `divide` | First divided by a nonzero second. Like units give `1`. A divisor in unit `1` preserves the numerator’s unit. |
| `percent` | First divided by the nonzero second, times 100. Like units give `%`. Check that a share uses a suitable population. |
| `change_pct` | Original first, new second. Change divided by the positive original, times 100. Output `%`. |
| `pp` | First percentage minus second, both in `%`. Output `pp` (percentage points, 퍼센트포인트). |

A sum, mean or count rejects any ID used more than once anywhere below it. Subtraction, multiplication, percentage change and percentage-point differences require distinct input IDs on each side. Only `divide` and `percent` may reuse IDs across their arguments. For reuse, the numerator must be an individual row or a sum of rows forming a strict subset of an additive denominator. Both arguments must consist only of row IDs and sums. The result lists the allowed overlap in `reused_ids`. Check the part and whole definitions. A ratio like `C / C` cannot be used to pretend that C contributed to a total. A non-overlapping expression can still be the wrong rule for the business question. Expressions have a 12-level depth limit, a node budget of 200,001 and a 2,048-bit bound on each rational result. Snapshots accept up to 100,000 rows and 32 MiB. Preserve a full population reconciliation if preparing a smaller input.

## Link a numerical ledger to execution · 실행 근거

In [review.json](../fpr/examples/review.json), the data row uses `"computed": "formula"` and the second procedure uses `"computed": "crosscheck"`. Supply the method, channel for data, source locator, origin and reason. Use the same origin for both links. Each link may appear once. Leave out `status` and `result`. Python derives them in `computed_checks` from this run. A hand-entered status or result on a linked row is INVALID. The second procedure must agree exactly before rounding and shares the original data. It can earn procedure credit only.

The primary formula must have a linked data row for automated numerical approval. A required second calculation with no executed expression yields HOLD. Retain an outside team’s declaration separately. A declared supporting result for numerical data or an independent calculation has no execution credit. It cannot satisfy a required calculation or additional channel. Check distinct sources in separate runs and reconcile the outcomes. Contradictions and explicit uncertainty still affect the verdict.

## How to read the result · 결과 해석

Python uses exact rational arithmetic (`fractions.Fraction`) from decimal strings. It rounds once at the stated precision. At a tie `half_up` rounds away from zero and `half_even` chooses the even digit. Zero tolerance applies after rounding. A reported value with nonzero digits beyond `places` returns HOLD (exit 2). Python preserves the submitted value and never rounds it to fit. The sign of `reported_minus_computed` is reported minus calculated. The optional final CSV comparison tests the exact published amount against the computed value at `places`. A different amount gives FAIL (exit 1). A supplied snapshot missing the exact case-sensitive ID or using a different unit gives HOLD (exit 2). If the calculation itself fails, the report comparison remains UNTESTED.

An optional second expression, `crosscheck`, must use every included row and differ from the primary expression. The checker compares both exact results before rounding. Disagreement yields CONFLICT. It can detect a changed formula. A different grouping on the same rows shares the inputs. Validate the independence and relevance of both approaches separately.

- **PASS** covers exactly what ran. `calc` gives arithmetic only, plus a publication comparison when requested. `grade` also requires evidence coverage and a supporting data channel.
- **FAIL** means a computed discrepancy or a failed evidence check. **CONFLICT** takes precedence where results conflict. Read all component outcomes.
- **HOLD** (exit 2) keeps a claim open when inputs, precision, checks or evidence are inadequate. Unsupported operations, division by zero, incompatible units, excluded and unknown IDs all return this result. A legacy prose claim may still show `coverage_verdict` PASS. A qualitative judgment belongs to the reviewer.
- **INVALID** means the command cannot safely read its input. Fix a copy and rerun. Never convert an execution failure, a missing cell, a model estimate or a screenshot of a prior result into a successful check.

For unsupported calculations, preserve the independent Python program, tested SQL or recalculated Excel formulas, exact inputs and output. Verify a known answer and a deliberately incorrect one. Record these as separate evidence. This version accepts only the named operations for automated numerical approval. It does not execute spreadsheet macros, evaluate arbitrary expressions, validate a live ERP or read free-form prose as an amount.
