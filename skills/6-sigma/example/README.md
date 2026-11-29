# Order totals

An order desk receives a currency, quantity and unit price in minor units. The process parses the order, converts the subtotal to US cents, adds a service charge and renders the amount due. Judge each handoff using the input that actually reached it. For example, the service charge can be correct for the subtotal it received even when the conversion step produced the wrong subtotal.

`test_definition.json` gives the result expected at each handoff. The simulation samples 200 orders. Actual mode processes five dummy orders six times each. The `repeat_1` probe compares currencies using the same quantity and price in both arms and runs 12 orders per arm. The definition requests 40 simulation snapshots, 72 actual snapshots and 26 per probe arm, for 164 assessments.

## Run from the skill folder

Use Python 3.9 or later. The commands work in PowerShell and POSIX shells. `example/output/` holds the saved run in the assembled example. These commands generate that run from the source files. Use a separate empty directory for each verification replay.

```text
python scripts/six_sigma.py run --def "example/test_definition.json" --mode both --out "example/output"
python scripts/six_sigma.py probe --def "example/test_definition.json" --out "example/output"
python scripts/six_sigma.py sheet --out "example/output"
```

Give a separate AI assessor only `example/output/assessment_sheet.md` and the following instruction:

> Read every snapshot on the sheet. Judge the observed substep output against its intended result and error criterion, using the input to that substep. Return one CSV row for every snapshot, with the header `snapshot_id,sha256,mark,reason,assessor`. Copy the id and digest exactly. Use `error` or `ok`, explain each error, and use `AI assessor 1` as your assessor name. Quote CSV fields containing commas, quotes or newlines.

Save the assessor's CSV as `example/output/marks.csv`. `marks_template.csv` has the same ids and hashes with blank assessment fields. The assessor can deliver the CSV in batches if needed. Assemble them with one header. The tally checks coverage and hashes.

```text
python scripts/six_sigma.py precheck --out "example/output"
python scripts/six_sigma.py tally --out "example/output" --marks "example/output/marks.csv"
python scripts/six_sigma.py report --out "example/output" --marks "example/output/marks.csv"
python scripts/six_sigma.py verify --def "example/test_definition.json" --out "example/output" --marks "example/output/marks.csv" --rerun-out "../six-sigma-example-replay"
```

Read `example/output/report.md` for the tally, condition comparisons, repeat results and snapshot paths. `verify.json` records the replay checks and lists the identical, differing and missing snapshot ids. Include the verified `output/` in the assembled skill.
