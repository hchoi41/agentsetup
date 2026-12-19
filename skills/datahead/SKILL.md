---
name: datahead
description: "Makes an explanation of data correct and complete in its numbers: each claim gets its base, a labelled comparison, its uncertainty and the limits of the data, and states nothing the data cannot produce. Works on prose, decks, dashboards, spreadsheets and chat answers, in English and Korean. Use when an agent writes or checks an explanation of data (a report section, memo, deck page, dashboard note or answer), or when the user says \"datahead\", \"data head\", \"explain the data\", \"explain this with numbers\", \"is this analysis right\", \"check these numbers\", \"statistically\", \"숫자로 설명\", \"데이터로 설명\", \"통계적으로 맞아?\", or invokes `/crystal-clear:datahead` (`/datahead` where the hub copy is installed)."
---

# datahead

Explain data the way a data-literate analyst would: every number answers the reader's question, says where it comes from, is compared with the right baseline, and claims no more than the data supports.

Boundary: `write-analytical-style` ties each claim to a number and its place in the source, `ad-free` removes modifiers, `keep-it-simple-stupid` decides what stays in the body; datahead decides whether the numbers explain the data correctly and completely.

## Inputs

- `target`: the explanation to write, or the draft to check. Default: the output under way.
- `data`: the tables, files or figures behind it. Default: what the request gives. Never invent a missing value.
- `reader` and `decision`: who reads it and what they must decide or know. Default: read them from the request; if they cannot be read, ask (step 1).

## Procedure

### Fix the question and the data

1. **Question and decision.** Write one line: "<reader> must decide ___; the number that answers it is ___." If the request does not let you write it, ask the author.
2. **Data card.** For each source note: origin and collection method, unit of observation, population and the sample actually measured, n, period, definitions (numerator, denominator), freshness, missing or excluded records. Gaps become open questions.

### Analyse

3. **Summary.** Pick the centre that fits the question (median for the typical case; mean for totals, budgets and per-unit economics; weighted rate for pooled groups), pair it with a spread, and give every rate its numerator and denominator.
4. **Comparison.** Name the baseline (prior period, control, benchmark, target). Compare like with like: same period length, definition, unit and mix. Give the absolute and the relative change, each labelled (see Rules).
5. **Uncertainty.** First distinguish a reporting unit from the observed sample size. A rate per 100 visits can summarize any number of visits. If 20 per 100 becomes 25 per 100, report +5 percentage points and +25% relative. Ask for the actual counts and whether observations overlap before estimating uncertainty. Withhold the numerical interval until those inputs are known, even in an example using the reported rate. For sample-based numbers with known bases and a suitable design, give n and an interval or margin of error. Set statistical size beside practical size. Count the comparisons that were looked at.
6. **Limits.** Name the design and word the claim for it. Randomized test: causal verbs ("caused", "drove", "때문에") with the interval, plus any dropout or non-compliance. Adjusted comparison: "estimated effect, assuming <the stated assumption>"; name what was adjusted for. Raw observation: "associated with" plus the most likely third factor. "Proves" and "입증" are not used for one study. Run the pitfall table below.

### Write, check, report

7. **Write each claim** with these slots, in the reader's words:

   | slot | content |
   |---|---|
   | number | the figure, rounded to the precision the decision needs |
   | base | n, numerator and denominator, period |
   | comparison | baseline, absolute change and relative change, each labelled |
   | uncertainty | interval or "could be chance", when n is small or the gap is near the noise |
   | limit | the one that would change the decision |
   | support | given (cell or row), derived (from which given inputs), or missing input (name it; the number is not stated: Check 2) |

   The slots are a checklist: write each claim as a sentence or under reader-facing headers; slot names never appear in the output.

   Write the output in this order: open questions that could change the answer, the answer and recommendation, the claims, the limits that change the decision, then the appendix. It holds the data card, recomputations and the inputs list, split into given and missing, by name, with the form used for each missing one (Check 2). In a short chat message, the open questions and the missing inputs stay in the body, and one closing line offers the data card and recomputations. The recommendation is no stronger than the weakest slot it rests on; observational evidence leads to a test or hold-out, not a full rollout.
8. **Check.** Run the three checks below. Fix and run them again until all pass.
9. **Report** in at most five lines: the question line, the claims changed, the inputs missing, the questions for the author.

## Checks

1. **Labels.** List every change figure in the output: headline, body, every table column and cell, chart labels, appendix. Where a tool is available, find them with code, for example the pattern `[+\-−]\s?\d[\d.,]*\s?%`, then read for unsigned ones ("rose 12%", "12% 증가"). Each one carries its kind. A change in a percentage rate or share is "pp" or "relative"; spell out "percentage points (pp)" or "퍼센트포인트(%p)" on first use. A change in a count or amount shows the unit change and the labelled relative change. A table column header names the kind ("Δ pp", "Δ relative"). Any figure from a draft you corrected must not survive elsewhere in the output with its old label or none.
2. **Support.** For every number, name the given inputs it comes from. If one input is not in the data (traffic, cost, capacity, a value below the top of a ranked list), the number is assumed. An assumed number is replaced by one of three forms: a question to the author, a formula with the missing input named ("weeks = total sample needed ÷ weekly visitors; weekly visitors not given"), or "not computable from this data: needs ___". A rank needs every value at the level being ranked: a table of each group's maximum, total or average ranks the groups on that measure, not the items inside them.
3. **Arithmetic and consistency.** Recompute every derived number, with code when a tool is available. Compute from the given inputs at full precision and round once; never round a rounded figure. Sanity-check its size: order of magnitude, easy cases (zero, one, equal segments), units (stock against flow, monthly against annual). Check that figures in the output agree with each other, for example that a test duration matches the stated sample size.

## Pitfalls

| symptom | check | fix |
|---|---|---|
| Causal verb on observed data | How were the groups formed? | Word it by design (step 6); name the confounder; state the test that would settle it |
| Gap between small groups | n per group; interval | Give counts; say the gap could be chance |
| Mean of skewed data (revenue, deal size) | Mean against median | The centre the question needs (step 3) |
| Average with no spread | SD, IQR or range | Add the spread in reader units |
| "Significant" alone | Effect in units against the decision threshold | Give both; drop the everyday sense of the word |
| "No difference" from a test that found none | Could the test detect the smallest effect that matters? | If not: "inconclusive". If yes: "the test did not show a clear difference"; write "no difference larger than <threshold>" only when the whole interval lies within ±<threshold> |
| Best of many slices | How many slices were looked at | "1 of 20 segments"; retest on fresh data |
| Total moves against the segments | Segment figures and mix | Show both; give the mix-adjusted change |
| Recovery after an extreme period credited to an action | Was the baseline unusual? Comparison group? | Name regression to the mean |
| Before/after on one group | Outside events, trend, definition change, dropouts | Add a comparison group or name the rival |
| Metric on actives, respondents or survivors | Who left the data, and which way that bends it | State the exclusion; narrow the claim |
| Large n offered as reassurance | How the data were collected | Report chance and bias separately |
| Simple average of rates | Group sizes | Weighted (pooled) rate |
| Mean of yearly growth rates; monthly growth rate × 12 | Compounding | CAGR from start and end; compound |
| Rate with no base; condition swapped | Denominator; base rate | "Of X, N%"; counts per 1,000 |
| Model accuracy on a rare event | Base rate, hits, false alarms | Give the counts and the threshold |
| Forecast outside the data range | Range the data covers | State the range the data covers; label the projection as an extrapolation that assumes the pattern holds; scenario values come from the author |
| Sudden jump or drop | Freshness, row volume, nulls, definition or schema change | Report the health check before the business cause |
| Outlier removed or ignored | Error, one-off or real? | Show results with and without; say why |
| False precision | Precision of the inputs | Round to what the decision needs |

## Rules

- **Never state a number the data cannot produce.** "It is a standard rule of thumb" and "the reader needs a timeline" are not support. Ask, give the formula with the blank, or write "not computable".
- **Never leave a change figure unlabelled**, including secondary ones. "The headline is labelled" does not cover the table under it.
- **Keep the arithmetic in the appendix**, with given and missing inputs listed apart (step 7). Correct arithmetic on an assumed input is still an assumed number.
- **Questions go to the author**, one at a time, most decisive first, with two or three concrete options. Under another agent, send the question to that agent.
- **An existing file is never overwritten.** Write the new version beside it.

## Common mistakes

- Labelling the headline change and leaving "+N%" bare in the segment table.
- A test length, payback period or rank read from a rule of thumb, then shown with exact arithmetic.
- Opening with the method or the chart instead of the answer to the reader's question.
- Rewriting an overclaim in the text while the old figure stays in a chart or table.

## Sources

- OpenIntro Statistics, 4th ed., David Diez, Mine Çetinkaya-Rundel and Christopher Barr.
- Becoming a Data Head, Alex J. Gutman and Jordan Goldmeier (from the publisher's contents, description and Chapter 1 excerpt; the full text was not read).
- Data Smart, 2nd ed., Jordan Goldmeier (from the publisher's contents and description; the text was not read).
- Introduction to Statistics: An Intuitive Guide, Jim Frost.
- Introductory Business Statistics (OpenStax), Alexander Holmes, Barbara Illowsky and Susan Dean.
- Causal Inference: What If, Miguel Hernán and James Robins.
- Data Quality Fundamentals, Barr Moses, Lior Gavish and Molly Vorwerck.
- Street-Fighting Mathematics, Sanjoy Mahajan.
