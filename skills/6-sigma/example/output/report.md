| substep | assessed | errors | rate | simulate rate | actual rate |
|---|---:|---:|---:|---:|---:|
| parse | 12 | 0 | 0.000 | 0/4 (0.000) | 0/6 (0.000) |
| convert | 70 | 40 | 0.571 | 10/16 (0.625) | 18/30 (0.600) |
| charge | 12 | 0 | 0.000 | 0/4 (0.000) | 0/6 (0.000) |
| receipt | 70 | 15 | 0.214 | 3/16 (0.188) | 9/30 (0.300) |

# Order totals

## Run and snapshot counts

| mode | runs | substep | requested | saved | assessed errors / cases (rate) |
|---|---:|---|---:|---:|---|
| simulate | 200 | parse | 4 | 4 | 0/4 (0.000) |
| simulate | 200 | convert | 16 | 16 | 10/16 (0.625) |
| simulate | 200 | charge | 4 | 4 | 0/4 (0.000) |
| simulate | 200 | receipt | 16 | 16 | 3/16 (0.188) |
| actual | 30 | parse | 6 | 6 | 0/6 (0.000) |
| actual | 30 | convert | 30 | 30 | 18/30 (0.600) |
| actual | 30 | charge | 6 | 6 | 0/6 (0.000) |
| actual | 30 | receipt | 30 | 30 | 9/30 (0.300) |
| probe_repeat_1_a | 12 | parse | 1 | 1 | 0/1 (0.000) |
| probe_repeat_1_a | 12 | convert | 12 | 12 | 12/12 (1.000) |
| probe_repeat_1_a | 12 | charge | 1 | 1 | 0/1 (0.000) |
| probe_repeat_1_a | 12 | receipt | 12 | 12 | 1/12 (0.083) |
| probe_repeat_1_b | 12 | parse | 1 | 1 | 0/1 (0.000) |
| probe_repeat_1_b | 12 | convert | 12 | 12 | 0/12 (0.000) |
| probe_repeat_1_b | 12 | charge | 1 | 1 | 0/1 (0.000) |
| probe_repeat_1_b | 12 | receipt | 12 | 12 | 2/12 (0.167) |

Probe arm mapping: a = suspect, b = control.

Assessor(s): AI assessor 1.

## Error concentrations

Highest overall error rate including probes: convert 40/70 (0.571).

Each condition value with an error is examined. Counts pool the modes for description. Fisher comparisons use matching fixed-input probes when assessed, otherwise the main condition split. These are exploratory comparisons.

Decision rule: use two-sided p < 0.05, at least six assessed cases per Fisher arm and at least three repeats per complete dummy. Systematic requires elevated rates in every comparison and every repeat failing on each of at least two complete dummies in the selected condition. Random requires mixed outcomes on at least two complete dummies, no always-failing complete dummy, no significant Fisher difference, and at least one informative order test. An order test is informative with eight cases and at least two of each outcome. A significant informative order test or insufficient or conflicting evidence gives inconclusive. Constant outcomes have no testable ordering.

### convert

- currency = "EUR": 40/40 (1.000) (highest rate).
- currency = "USD": 0/30 (0.000).

#### currency = "EUR"

Observed errors across modes: 40/40 (1.000).

- Two-sided Fisher exact test, probe_repeat_1_a vs probe_repeat_1_b ("EUR" vs "USD"): 12/12 (1.000) vs 0/12 (0.000), p = 7.39602e-07.
- Actual repeat consistency, 02-mail: 6/6 (1.000), complete.
- Actual repeat consistency, 03-pickup: 6/6 (1.000), complete.
- Actual repeat consistency, 05-phone: 6/6 (1.000), complete.
- Wald–Wolfowitz runs test, simulate in run order: 10/10 (1.000) errors, 1 runs, one outcome only, insufficient variation or count for an order decision.
- Wald–Wolfowitz runs test, actual in run order: 18/18 (1.000) errors, 1 runs, one outcome only, insufficient variation or count for an order decision.
- Wald–Wolfowitz runs test, probe_repeat_1_a in run order: 12/12 (1.000) errors, 1 runs, one outcome only, insufficient variation or count for an order decision.

Verdict: **systematic**.

### receipt

- currency = "EUR": 8/40 (0.200).
- currency = "USD": 7/30 (0.233) (highest rate).

#### currency = "EUR"

Observed errors across modes: 8/40 (0.200).

- Two-sided Fisher exact test, probe_repeat_1_a vs probe_repeat_1_b ("EUR" vs "USD"): 1/12 (0.083) vs 2/12 (0.167), p = 1.
- Actual repeat consistency, 02-mail: 2/6 (0.333), complete.
- Actual repeat consistency, 03-pickup: 2/6 (0.333), complete.
- Actual repeat consistency, 05-phone: 2/6 (0.333), complete.
- Wald–Wolfowitz runs test, simulate in run order: 1/10 (0.100) errors, 3 runs, p = 1, insufficient variation or count for an order decision.
- Wald–Wolfowitz runs test, actual in run order: 6/18 (0.333) errors, 9 runs, p = 1.
- Wald–Wolfowitz runs test, probe_repeat_1_a in run order: 1/12 (0.083) errors, 3 runs, p = 1, insufficient variation or count for an order decision.

Verdict: **random**.

#### currency = "USD"

Observed errors across modes: 7/30 (0.233).

- Two-sided Fisher exact test, probe_repeat_1_b vs probe_repeat_1_a ("USD" vs "EUR"): 2/12 (0.167) vs 1/12 (0.083), p = 1.
- Actual repeat consistency, 01-counter: 1/6 (0.167), complete.
- Actual repeat consistency, 04-web: 2/6 (0.333), complete.
- Wald–Wolfowitz runs test, simulate in run order: 2/6 (0.333) errors, 3 runs, p = 0.8, insufficient variation or count for an order decision.
- Wald–Wolfowitz runs test, actual in run order: 3/12 (0.250) errors, 6 runs, p = 1.
- Wald–Wolfowitz runs test, probe_repeat_1_b in run order: 2/12 (0.167) errors, 4 runs, p = 0.909091.

Verdict: **random**.

## Error traces

| snapshot id | path | mark reason |
|---|---|---|
| simulate_r0001_convert | simulate/convert/simulate_r0001_convert.csv | expected 5693 (4x1186x1.20), got 5218 |
| simulate_r0003_convert | simulate/convert/simulate_r0003_convert.csv | expected 1915 (1x1596x1.20), got 1756 |
| simulate_r0004_convert | simulate/convert/simulate_r0004_convert.csv | expected 960 (1x800x1.20), got 880 |
| simulate_r0006_convert | simulate/convert/simulate_r0006_convert.csv | expected 1555 (4x324x1.20), got 1426 |
| simulate_r0007_convert | simulate/convert/simulate_r0007_convert.csv | expected 385 (3x107x1.20), got 353 |
| simulate_r0007_receipt | simulate/receipt/simulate_r0007_receipt.md | expected one line USD 3.88, got two lines |
| simulate_r0008_convert | simulate/convert/simulate_r0008_convert.csv | expected 5346 (5x891x1.20), got 4901 |
| simulate_r0010_convert | simulate/convert/simulate_r0010_convert.csv | expected 12936 (5x2156x1.20), got 11858 |
| simulate_r0011_convert | simulate/convert/simulate_r0011_convert.csv | expected 9283 (4x1934x1.20), got 8510 |
| simulate_r0012_receipt | simulate/receipt/simulate_r0012_receipt.md | expected one line USD 78.11, got two lines |
| simulate_r0013_convert | simulate/convert/simulate_r0013_convert.csv | expected 2959 (1x2466x1.20), got 2713 |
| simulate_r0014_receipt | simulate/receipt/simulate_r0014_receipt.md | expected one line USD 52.29, got two lines |
| simulate_r0016_convert | simulate/convert/simulate_r0016_convert.csv | expected 7045 (3x1957x1.20), got 6458 |
| actual_r0002_receipt | actual/receipt/actual_r0002_receipt.md | expected one line USD 4.68, got two lines |
| actual_r0007_convert | actual/convert/actual_r0007_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0008_convert | actual/convert/actual_r0008_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0008_receipt | actual/receipt/actual_r0008_receipt.md | expected one line USD 8.47, got two lines |
| actual_r0009_convert | actual/convert/actual_r0009_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0010_convert | actual/convert/actual_r0010_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0010_receipt | actual/receipt/actual_r0010_receipt.md | expected one line USD 8.47, got two lines |
| actual_r0011_convert | actual/convert/actual_r0011_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0012_convert | actual/convert/actual_r0012_convert.csv | expected 840 (2x350x1.20), got 770 |
| actual_r0013_convert | actual/convert/actual_r0013_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0013_receipt | actual/receipt/actual_r0013_receipt.md | expected one line USD 5.76, got two lines |
| actual_r0014_convert | actual/convert/actual_r0014_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0014_receipt | actual/receipt/actual_r0014_receipt.md | expected one line USD 5.76, got two lines |
| actual_r0015_convert | actual/convert/actual_r0015_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0016_convert | actual/convert/actual_r0016_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0017_convert | actual/convert/actual_r0017_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0018_convert | actual/convert/actual_r0018_convert.csv | expected 571 (4x119x1.20), got 524 |
| actual_r0020_receipt | actual/receipt/actual_r0020_receipt.md | expected one line USD 32.51, got two lines |
| actual_r0024_receipt | actual/receipt/actual_r0024_receipt.md | expected one line USD 32.51, got two lines |
| actual_r0025_convert | actual/convert/actual_r0025_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| actual_r0026_convert | actual/convert/actual_r0026_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| actual_r0027_convert | actual/convert/actual_r0027_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| actual_r0027_receipt | actual/receipt/actual_r0027_receipt.md | expected one line USD 15.72, got two lines |
| actual_r0028_convert | actual/convert/actual_r0028_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| actual_r0028_receipt | actual/receipt/actual_r0028_receipt.md | expected one line USD 15.72, got two lines |
| actual_r0029_convert | actual/convert/actual_r0029_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| actual_r0030_convert | actual/convert/actual_r0030_convert.csv | expected 1559 (1x1299x1.20), got 1429 |
| probe_repeat_1_a_r0001_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0001_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0002_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0002_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0003_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0003_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0004_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0004_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0005_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0005_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0006_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0006_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0007_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0007_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0008_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0008_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0009_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0009_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0009_receipt | probe_repeat_1_a/receipt/probe_repeat_1_a_r0009_receipt.md | expected one line USD 8.47, got two lines |
| probe_repeat_1_a_r0010_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0010_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0011_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0011_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_a_r0012_convert | probe_repeat_1_a/convert/probe_repeat_1_a_r0012_convert.csv | expected 840 (2x350x1.20), got 770 |
| probe_repeat_1_b_r0001_receipt | probe_repeat_1_b/receipt/probe_repeat_1_b_r0001_receipt.md | expected one line USD 7.70, got two lines |
| probe_repeat_1_b_r0009_receipt | probe_repeat_1_b/receipt/probe_repeat_1_b_r0009_receipt.md | expected one line USD 7.70, got two lines |

## Rule-based agreement

The AI or person supplied the marks of record. The rule-based pre-check compares recorded substep inputs and outputs for agreement only.

Agreed on 164/164 snapshots.

Disagreeing ids: none.
