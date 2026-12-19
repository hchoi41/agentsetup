# Local harness · 테스트 하네스

Python 3.11 or later. Run commands from the extracted root, or replace `.` after `python -B` with the ZIP path. External input paths are relative to your current directory. The Excel command creates a new local workbook. The other commands return results to the console. See the [workbook guide](ab-compare.md) for the extra runtime used only by `ab-compare` and `test --xlsx`. Keep private rows and state local.

| Command | Reads | Returns |
|---|---|---|
| `python -B . demo` | Synthetic examples | Separate claim, row and process outcomes. Exit 0 means the expected differences were detected. |
| `python -B . test` | Bundled tests | Regression results including negative cases |
| `python -B . test --xlsx` | All tests including workbook file checks | Generates temporary XLSX files and tests deliberate corruption |
| `python -B . ab-compare comparison.json output.xlsx` | A paired metric packet, `@age` or `@orders` | A new grouped workbook and a count summary. Exit 0 for export or 3 for invalid data or a write failure. |
| `python -B . match source.csv report.csv` | Two CSV files | Full alignment, exceptions, counts and unit totals |
| `python -B . fingerprint source.csv` | A UTF-8 CSV snapshot | SHA-256 digest, units, included count and exclusions |
| `python -B . calc metric.json --source source.csv` | One structured numerical claim and frozen source | Recomputed exact and rounded result, unit and difference |
| `python -B . grade review.json --source source.csv` | One review ledger and a frozen source | Calculation, evidence coverage, limitations and unresolved checks |
| [`python -B . decompose '@fx' --inventory '@fx' --checklist '@fx'`](claim-checks.md) | Structured plan, optional inventory and user list | Check order, alternative sources, gaps and a side-by-side mapping. No merits verdict. |
| [`python -B . verify-rule '@lift'`](authority.md) | One claim with its own governing register and source | Rule screening, calculation where possible and the scoped verdict |
| `python -B . sample-trace` | Seeded example code | A fresh JSON packet with step and replay evidence |
| `python -B . trace trace.json` | One recorded packet | Local checks, final check, evidence gaps, first observed failure and reproduction counts |

For `match`, `calc`, `grade`, `verify-rule` and `trace` the exit codes are 0 for PASS, 1 for FAIL, 2 for HOLD or CONFLICT and 3 for invalid data. Invalid command syntax uses Python’s argument parser exit 2. Inspect the structured verdict. A comparison that could not run provides no positive evidence.

See the [calculation guide](calculations.md) for supported operations, source pins, precision and evidence. Add `--report published.csv` to `calc` or `grade` to check one exact metric ID in a delivered CSV. Without that file, the published value remains UNTESTED. A new export or a changed formula requires a fresh run.

## Align two tables

Use UTF-8 with a header row. A UTF-8 byte order mark is accepted. Preserve the exact IDs and unit codes. Match one included source row to one report row. For one-to-many allocations, first define the correct composite key or a separate allocation rule. Preserve the raw rows.

- Required columns are `id,amount,unit,label` in any order. Only the source can add `exclude_reason`. A nonempty reason marks a declared exclusion. Confirm authority for each reason yourself.
- IDs are case sensitive. Blank IDs, ambiguous headers, unexpected columns, malformed rows, outer whitespace and invalid numbers must be resolved. Duplicate source IDs require review. Duplicate report IDs fail the one-to-one contract.
- Use plain signed decimal amounts, up to 30 integer digits and 12 fractional digits. No group separators, exponents, percentages or formulas. Decimal comparison is exact. For another tolerance, apply a justified normalization on copies and record it.
- Blank amounts or units stay unknown. Totals for a table with incomplete included values stay null. Distinct units are never added together. The alignment exposes row numbers, expected and actual records and first-order discrepancies. The `match` command reads CSV. The separate Excel exporter checks its generated workbook before delivery.

## Grade a review

Copy [review.json](../fpr/examples/review.json). Write the structured `claim` and `calculation`, `scope`, `rigor` (quick, standard or high), `resources` and a nonempty `required` list before testing. Address all six methods even if some were skipped. Use the [execution links](calculations.md) for numerical data and a second calculation. Each linked check supplies `computed`, `method`, `source`, `origin`, `reason` and, for data, `channel`. Omit status and result on linked rows. All other rows require `method`, `status` and `reason`.

- Methods are `document`, `data`, `owner`, `logic`, `independent` and `simulation`. For data entries, `channel` is `database`, `erp` or `local`. Cover all three channels. Numerical approval requires one supporting data check linked to the executed formula. For a specific indispensable source add `required_channels` with the relevant channel names. For example, `["erp"]` prevents local support from satisfying an ERP claim. Verify evidence identity manually.
- `support`, `contradict` and `uncertain` require `source`, `origin` and `result`. Use a stable origin ID for a record and all its derivatives. Count a second procedure using the same rows as one origin. `skip` and `unavailable` require the reason. Include the missing question or restriction.
- An optional `proxy` includes `indicator`, `rationale` and `limit`. The command ignores it for the verdict.
- See [grading](grading.md) for precedence. For high rigor the draft requires two distinct supporting origins and support from a different procedure or simulation. Provide visible text and printable origin IDs. The checker normalizes compatibility variants, case and spacing before counting origins. Source IDs and reasoning are supplied by the reviewer. The tool cannot authenticate sources, judge whether the methods are genuinely independent or decide whether the original claim is well formed.

## Localize and replay a failure

A packet represents a **single linear path** in one version. Model branches as separate paths with the shared input identified. Each next `input` must equal the previous `actual`. If a transformation occurs in between, give it its own step. Carry any other context in `state`. Record the final reference separately. Use a copy of [the small trace](../fpr/examples/trace.json) or generate a larger example with `sample-trace`.

- `case` and `version` are nonblank strings. `order` is the declared sequence of unique step names. `steps` contains the observed steps in that order. Missing observations stay visible.
- Every step supplies `step`, `input`, `state` (an object), `rule`, `expected` and `actual`. Use an empty state object only when no other state is known to matter. Each item in `replays` has the same fields and an additional unique `attempt` string within that step. A separate version needs a separate packet.
- `final` contains the independent `expected` value and the observed `actual`. A local expectation is based on the actual handoff. Keep these tests separate.
- Use JSON integers in minor units or explicit decimal strings for precision. Comparison uses canonical JSON with sorted object keys. List order and JSON types matter. Null means unknown anywhere in a snapshot. Nonfinite numbers, decimal tokens that lose precision when read and duplicate JSON keys are invalid. Adapter inputs and outputs must be JSON types, including string keys. Never use binary floating-point JSON numbers for exact high-precision comparisons.
- The repeat denominator includes comparable attempts only, excluding the original, changed inputs/state/rules and unknown evidence. An identical rule with another faulty value counts as a different failure. To test a broader signature, define it before running, store the raw output separately and compare normalized outcomes. Keep control outputs in the original packet.
- A failing replay after a passing original is a separate observation. The step's `replays` counts report failure frequency across all comparable replays. The first failing attempt becomes the anchor for a `replay_only_issues` record. Only later comparable attempts count toward replication of that failure. A passing original with three identical failing replays therefore reports three failures in three attempts and two reproductions in two later attempts.
- A SHA-256 digest identifies the supplied snapshot. Keep the source evidence and timestamps independently. A digest computed during review cannot authenticate who produced that evidence.

### Attach a trusted local step

The CLI never imports user-provided executables. Within an authorized, isolated Python process, a reviewer can import [observation](../fpr/replay.py) from the extracted plugin and run a trusted adapter. The function takes independent copies, evaluates the reference and the actual function, and freezes the values. Both functions accept the step input and state.

```python
from fpr.replay import observation, diagnose

def measure(value, state):
    return value - 1

def reference(value, state):
    return value

def capture():
    return observation("copy", 8, {}, "Exact copy", measure, reference)

initial = capture()
packet = {"case": "copy-demo", "version": "1", "order": ["copy"],
          "steps": [initial],
          "replays": [dict(capture(), attempt=str(i)) for i in range(3)],
          "final": {"expected": 8, "actual": initial["actual"]}}
print(diagnose(packet)["issues"][0]["repeatability"])
```

This intentionally faulty function returns 7 on all three replays. The CLI’s `trace` command evaluates recorded observations. It cannot rerun an external system or infer omitted state. Use [the example adapter](../fpr/example.py) for a full synthetic run. Stop before any uncontrolled side effect.
