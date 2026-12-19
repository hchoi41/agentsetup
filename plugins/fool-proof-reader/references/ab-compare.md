# AB-compare-tester · Workbook guide

Use the [skill](../skills/ab-compare-tester/SKILL.md) and its [discovery checklist](../templates/comparison.md) to find the metrics first. The exporter compares the rows you supply. It cannot tell whether you missed a relevant question, whether a source is authoritative or whether two definitions really match.

## Make a comparison

From the unpacked plugin root run one of the following in a writable location. Each command creates one new file. A ZIP path can replace the dot after `-B`.

```powershell
python -B . ab-compare '@orders' orders.xlsx
python -B . ab-compare '@age' age.xlsx
python -B . ab-compare comparison.json comparison.xlsx
python -B . test --xlsx
```

The Excel command and the additional workbook tests need the Codex workspace runtime with Node and `@oai/artifact-tool`. Python 3.11+ looks under `~/.cache/codex-runtimes/codex-primary-runtime/dependencies`. For another trusted bundle, set `FPR_DEPS` to its dependencies folder containing `node/bin` and `node/node_modules`. No installation, sign-in or network fetch occurs. The other commands use Python's standard library alone. Run the tests locally before distributing workbooks. A successful export means that a workbook was created. It gives neither side a passing grade.

### Read the two examples

- [Orders](../fpr/examples/comparison.json) compares the bundled [source](../fpr/examples/source.csv) and [report](../fpr/examples/report.csv) under [R1](../README.md). The net amounts match. The report has three distinct order IDs. A second USD 20 for B offsets the missing USD 20 for D. Collapse the groups to see where differences concentrate. Expand **By reference order** to see the two equal charges side by side. Grouping uses the reference amount, so a missing charge stays in the comparison. Zero rows for D is observable in the complete file. Its reported per-row amount has no applicable row.
- [Age frame](../fpr/examples/age-frame.json) keeps 홍익 and 영희 in the same over-30 band. Exact ages and sex remain unknown. The [original frame](comparison-frames.md) explains how the choice of axes changes the answer.

## Prepare the input

Save UTF-8 JSON. Start from either example or this small, **illustrative** case. Replace the sample figures and locators with your evidence.

```json
{
  "a": "Option A",
  "b": "Option B",
  "question": "What changes if we switch pickup services?",
  "scope": "Illustrative July offers for one parcel in the same zone.",
  "coverage": "Pickup is the only topic in this short example. Other services remain unexamined.",
  "metrics": [
    {
      "id": "P01",
      "groups": ["Fulfilment", "Pickup"],
      "metric": "Pickup available",
      "kind": "text",
      "unit": "yes / no",
      "definition": "Can a driver collect the parcel at the origin?",
      "a": "Yes",
      "b": "No",
      "source_a": "Illustrative offer A, collection terms",
      "source_b": "Illustrative offer B, drop-off only clause",
      "basis": "Aligned"
    },
    {
      "id": "P02",
      "groups": ["Fulfilment", "Pickup"],
      "metric": "Pickup fee",
      "kind": "number",
      "unit": "USD",
      "definition": "Incremental fee for one collection including tax.",
      "a": 0,
      "b": "N/A",
      "source_a": "Illustrative offer A, no collection charge",
      "source_b": "Illustrative offer B, drop-off only clause",
      "basis": "Aligned",
      "note": "B has no pickup service. Its fee does not apply."
    }
  ]
}
```

| Field | Rule |
|---|---|
| `a`, `b` at the top | Distinguish the two subjects by name or version. |
| `question`, `scope`, optional `coverage` | State the question and shared frame. Keep these short for the opening view. Note exclusions, gaps and limits to the sweep. |
| `metrics` | Supply one record per distinct property in the union of both inventories and the decision and domain checks. |
| `id` | Stable, unique, starts with a letter or digit. Use ASCII letters, digits, periods, underscores and hyphens. |
| `groups` | Supply one to five consecutive names from broadest to narrowest. The metric itself is a separate leaf. Reuse exact group names. Branches and leaves at each level follow first appearance. |
| `metric`, `definition`, `unit` | State what is measured and how. Preserve the denominator, date, population and relevant threshold. Use different labels for distinct time periods or definitions under one path. |
| `kind` | `number` uses a signed B − A gap in the stated unit. `rate` uses fractions such as 0.125 for 12.5% and reports percentage-point gaps. `text` uses exact, case-sensitive comparison with no numerical gap. Keep identifiers as text. |
| Row `a`, `b` | Use JSON numbers for quantities. Zero is a measured value. Use text for categories, `null` for unknown and `"N/A"` for structural inapplicability. Keep the other side visible. |
| `source_a`, `source_b` | Locate each observation or state precisely what evidence is missing. Preserve original amounts and conversion details if values were normalized. |
| `basis`, `note` | Use `Aligned` only for a shared definition and scope. Use `Review` for incompatible units, periods, populations, conflicting sources or unresolved conversions. Explain any Review or N/A in `note`. If units differ, use text with each original unit visible until normalized. |

Do not trim leading zeros from codes. Normalize labels only with a documented rule. For approximate matches preserve the original values and document the decision tolerance separately. Display precision is no substitute for that tolerance.

## Independent check at export · 저장 결과 검산

Python reopens the generated XLSX bytes before creating the destination. It compares source values, IDs, definitions and paths to the input packet. It checks headers, group titles, outline levels, index links, status and gap formulas, stored results, group totals and seven summary cells. A stray populated cell or formula outside that expected layout blocks delivery. A mismatch aborts export before writing either the workbook or its optional preview files. The returned `python_check` records counts and the SHA-256 of the file.

Integer gaps must match exactly. For noninteger gaps the workbook check allows four representable floating-point steps at the expected difference. For nearly equal inputs, a guarded ROUND formula preserves the supplied decimal scale when necessary. A workbook that cannot represent the difference safely must be rescaled. The separate [claim calculation](calculations.md) uses zero tolerance after explicit rounding.

This check concerns the generated file and supplied observations. Recalculate the workbook after edits and verify any material derived value against the original evidence. Use a new version when the precision or unit changes.

## Inspect and edit

**Compare** opens with all groups expanded. Use Excel's outline buttons to collapse or open branches. Each heading shows the number of metrics, differences and open questions. Open covers Unknown and Review. The top line separates N/A. The total counts distinct metric rows. Differences have no automatic weight.

Edit blue values, basis and evidence on the same row. Source columns J and K and explanation L are to the right. Change the observation and its source together. The updated comparison and counts recalculate in Excel. When adding metrics, changing precision, definitions or hierarchy, update the JSON and generate a new filename. Edits in Excel do not flow back to JSON. Preserve the input and each issued version.

**Metric index** lets you filter across the five levels, read definitions and follow an ID back to its row. Expand the outline before following links to hidden rows. Keep the grouped sheet in its generated order.

**Interpret the result.** A missing observation on either side gives Unknown. A known pair with incompatible basis, missing source, invalid type or unexplained inapplicability needs Review. A justified inapplicable value gives N/A. Only comparable pairs get Same or Different. Verify that the source really supports each value, especially after manual edits. Check one difference, one equality and each type of gap before returning the XLSX. A confirmed difference can be expected, informative or a problem. Apply [grading](grading.md) to a specific claim separately.
