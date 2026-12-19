# Verify an analysis from beginning to end · 분석 결과 검증

Start with the original words, the decision they inform and the available evidence. The assistant prepares the records. The person requesting the review can simply say “Verify the analysis and tell me which conclusion I can use.” A complete review gives a supported statement, the evidence that determines it and any remaining judgment.

## Choose the scope

| What the person asks | Action | Boundary |
|---|---|---|
| “Decide what to check.” | Delegate · 위임 | Work backward from the decision. Add the checks that could overturn it. Track any requested procedure separately. |
| “Just check these two.” | Only · 지정 항목만 | Test the two as written. List consequential omissions outside the result. |
| “Compare with my list.” | Compare · 대조 | Preserve both plans. Assess the user's items and the combined conditions separately. |
| “Apply this one numerical rule to these records.” | [Single-rule check](authority.md) | Use the short path only for one named rule and its records, with no competing authority or extra procedure. Identify outstanding judgments. |

Confirm each consequential mapping with the user or named reviewer. Record it as a proposal until confirmed. Never extend the conclusion from the requested subset to the whole analysis. Leave decisions on source authenticity and interpretive authority with an accountable reviewer.

## Try the examples

Run from an extracted package using Python 3.11 or later. In PowerShell quote names beginning with `@`. A failed example is often the point of the exercise.

```powershell
python -B . review '@late'
python -B . review '@procedure'
python -B . review '@narrow'
python -B . review '@compared'
python -B . review '@policies' --json
```

In the first case a USD 2,000 rebate agrees exactly. One eligible delivery arrived at 10:59 UTC. Its rule says **before** 10:20, so 10:19 is the last qualifying whole minute. The broader assertion fails. A reviewer can still say “The reported rebate matches the approved calculation.” The report records the composite key and both source lines. It does not infer who made an error or why.

## Test reliance on each record · 자료별 민감도

```powershell
python -B . review '@late' --sensitivity
python -B . review '@conflict' --sensitivity --out source-check --xlsx
```

Use this optional check to identify a record worth authenticating, protecting or confirming independently. It is useful when a single source may determine the decision. Each trial withholds one available file and all its declared descendants in memory. Every trial begins with the same evidence already read. The plan, original screening, governing assumptions and requested work remain fixed. The simulation reruns the tests and records the resulting finding, procedure status and per-item changes. It never issues a new review verdict.

The two logs in `@conflict` disagree about the same delivery. Losing one can make a contradiction disappear from view. Keep the actual conflict and obtain the original event or an independent measurement. Withholding evidence cannot settle which account is correct. Use [paired loss](loss.md) with `--pair-loss` to look for two records whose simultaneous absence changes the result even when either one can be lost separately. Neither test establishes hidden common origins or the effects of altered records. If execution would exceed the local work limit, narrow the exercise or run the original review without the option.

## Freeze a comparison before disclosure · 사전 기록

1. In a separate pass, provide only the original assertion, source roles, definitions and authorized material. Record time, materials seen and the separation between sessions. Do not expose the user's checklist or its contents in filenames, instructions or history.
2. Prepare a `delegate` case with no `user` or `prior`. Run `python -B . review first.json --plan`. Keep the resulting `checks`, `design_sha256` and time in a separately controlled record before requesting the other list. The [checklist planner](claim-checks.md) helps develop the plan. Its output cannot substitute for this commitment.
3. After disclosure, copy the original checks without alteration to the beginning of the combined case. Append additional checks. Use `mode` set to `compare`. Include `prior` with exactly `checks`, `design_sha256` and `record`, a locator for the earlier record. Preserve each original item. Obtain the separately recorded approval for the combined case. Supply the first design digest independently via `--prior-pin`.
4. A matching embedded design establishes internal consistency. A match to the separately supplied digest ties the design to that record. Neither proves time or isolation. A changed commitment invalidates the claimed separation. A missing external anchor leaves the independent comparison unverified. Report any conditional result as informed, keep review on hold and reconcile the original plan.
5. If the list was visible throughout, omit `prior` and `--prior-pin`. Label this an **informed comparison · 사전 공개 대조**. Never backdate a plan.

The design digest includes the assertion, boundary, origin, measurement window, original checks and their referenced source identities and ancestry. Updated evidence bytes are checked separately by the approved case digest and source digests. The case references [the approved terms](../fpr/examples/cases/register.json). The decision records the rule selection and execution separately.

## Prepare and run a real case

Work on approved local copies. Each snapshot has a unique single filename next to the JSON file. Use local directories with no linked ancestors or network drives. On mounted filesystems the operator must establish locality separately. Do not retrieve inputs from a network address in a submitted report. Never run code or spreadsheet macros supplied as evidence.

```powershell
python -B . review case.json --intake
python -B . review case.json --pin $caseDigest --out result
python -B . review combined.json --pin $combinedDigest --prior-pin $firstDesign --out comparison
```

The variables stand for separately retained SHA-256 digests. Use a new output directory for each run. The intake shows the proposed checks and a **candidate** digest without opening evidence. A reviewer checks the wording, omissions, provision, population, period, evidence origins and transcription against the originals. After confirmation record the final case digest independently. A candidate value copied from unreviewed material gives no assurance. If a necessary judgment is unavailable, show the conditional result and mark the review pending. If there is no approved case digest, the command withholds evidence access.

## Case fields for the assistant

Adapt [clean.json](../fpr/examples/cases/clean.json) to the actual assertion. Keep facts absent until supplied. Never invent a digest, signature, cost, origin, approval, threshold, rule or observation to satisfy the format.

| Record | Fields and meaning |
|---|---|
| Header | `schema` is `review-2`. Use `mode`, `claim`, `scope`, `purpose`, `population`, `origin`, `period_from` and `as_of`. Dates are inclusive YYYY-MM-DD. |
| `basis` | Record `reviewer`, independent `origin`, `reference`, `omission_test` and the boolean `confirmed`. Ask how the statement could be false even if all proposed checks passed. Add material omissions within scope. Hold approval pending confirmation. |
| `sources` | Assign a stable ID to each record. Include `kind`, `standing`, `origin` and `locator`. Supply both `file` and `sha256` when present. Omit both for a missing record. For each supplied snapshot, `coverage` must match all five header fields for scope, purpose, population, first date and last date. Use their exact header names. |
| `checks` | Each mandatory row needs `id`, `question`, `criterion`, `challenge`, `kind` and `inputs`. Use `after` for prerequisite IDs. Trace every result to its evidence and every user condition to an execution record. |
| `user` | Keep `id` and `text` verbatim. Include `maps_to`, the exact `criterion` and `evidence`, an array of alternative arrays. All sources in one inner array are required together. Leave unresolved work open. |
| `outside` | Keep a list of consequential concerns excluded by the stated scope. |
| `estimates` | Optional bundle quotes contain `sources` and whole `minutes`. List estimates separately from per-source costs. |

**Evidence.** Supported kinds are `ledger`, `report`, `rule`, `events`, `roster` and `note`. Standing is `primary`, `copy`, `claim` for the report, or `unconfirmed`. List `parents` for copies. No circular derivations. Use separate original records to confirm the same fact. Count shared origins once. Where two genuine primary measurements produce identical data, require explicit reviewer confirmation in `basis.independence`, an array with `sources` naming the pair, `reference` and `reason`. It never overrides common ancestry. File content and a signature alone do not establish independence.

**Calculations.** For `number` link `rule`, `metric` and `unit`, using either `report` for a displayed amount or boolean `asserted` for a threshold. Each input is a complete candidate ledger. Use [the rule format](authority.md) with the approved `purposes` list and exact `population`. For `every` link `rule`, `metric`, `unit`, a `roster` of eligible keys and limits, and candidate event logs. The registered `per_member` formula names one to five key columns. Keys are compared as tuples. For period-sensitive observations include the literal `date` column in the registered keys, in ISO YYYY-MM-DD format. If the source uses `ship_date` or another name, keep it and explicitly assign `date_key` in the formula. For example, `"date_key": "event_date"` activates period checks for that key. An unmapped `event_date` leaves the result on HOLD. Use lowercase field names. If a date has a name such as `posted_on` that carries no `date` token, declare it explicitly. A UTC clock requires an identified date. Without a date, non-clock observations depend on confirmed file coverage. Test each receipt against its own limit. Keep disputed and missing members visible. Blank or unreadable limit and observation cells leave the affected member open. A damaged header or row width invalidates the table. By default a wrong unit, an unreadable date or a date outside the period invalidates the entire table. Only an explicit approved `scope_policy` of `line_exceptions` inside the per-member formula can keep wrong units or malformed dates open at the affected key and exclude well-formed dates outside the approved interval. Preserve the reasons for each exclusion. A judgment that requires interpretation stays a `judgment` check with note inputs. It cannot automatically pass.

**Proof.** A complete alternative route can establish a condition. One established counterexample disproves “all” under a one-source rule. Set `confirmations` to 2 when two independent inputs are required. A single contrary amount then leaves the condition open. A universal claim needs both confirmations on the same violating key for a two-source disproof. A genuine dispute on a particular member leaves that member contested. An established violation elsewhere still disproves a universal claim. Missing observations never default to zero. When the rule expects one observation per member, a second entry for a key leaves that key unresolved on that record, even if blank or invalid. Flag a valid entry that would violate the rule as a possible violation and keep that requested comparison OPEN. A valid observation on that key still challenges a contrary observation, even when a second entry is blank or invalid. Check both locations. An independent violation of a different member can still establish a minimum count. Complete conflicting provisions stay in conflict even if the transaction file is absent. When several versions have equivalent terms, show the common conditional result and keep the finding on HOLD until the controlling version is identified. This differs from Compare mode, where established rules can support the same answer to several interpretations of the question. Each conditional calculation has its own candidate number in the report and R tables.

**Exception count · 위반 건수.** One late event can disprove a universal assertion. A count answers a separate question. Count distinct confirmed keys under one controlling provision. Report an exact count only with the required number of independent, complete comparisons and no unresolved opposing measurements. A repeated record, even if identical, cannot be collapsed without reconciliation. One optional incomplete log does not cancel a complete alternative with no opposing evidence. A missing total is unknown. The bound applies to the declared roster and inherits all scope qualifications.

**Procedure.** For Delegate and Only omit `relation` and `reading`. Compare uses `relation` from equivalent, narrower, broader, additional, alternative, incompatible or unmapped. For incompatible readings add and link the distinct requested check using `reading`. Use one distinct test for each competing interpretation. Retain an original result only if every required reading was completed and agrees with it. If completed interpretations yield different answers, the combined finding for that condition is HOLD pending interpretation, in either order. Show each reading and ask the responsible reviewer which one governs. CONFLICT applies to opposing admissible observations on one member or amount under one reading or competing material provisions without established priority. Register competing rule versions as provisions. Reserve readings for separate interpretations of a user item. Missing procedure evidence stays OPEN even if another route proves the assertion. Opening or parsing a file does not complete a requested comparison. For the per-member test, each requested source must provide exactly one usable observation per eligible member, with no unresolved extra or duplicate keys. When the requested source yields comparable rows, inspect the number compared and the first unresolved key. If the whole source is missing or unusable, report why comparison could not start. For the first disputed member shown on the conflict card, the report labels each measured source line individually, including logs with only unusable entries for that member. Check all rows and exclusions in the structured report. A file that could not be parsed has no measured lines. Four comparisons out of four can still leave an extra unlisted key outstanding. A request whose own finding remains unresolved prevents a positive review. A counterexample can decide the substantive finding while the remaining requested comparisons stay open. When the request permits alternative sources, one full alternative is sufficient. A complete comparison run under every competing provision can be DONE while the governing authority remains unresolved.

**Effort.** Give `cost` as known whole minutes to obtain a source. Use null or omit it when unknown. Count shared sources once. A price for a bundle does not establish component costs. If a relevant price is unknown, show feasible sets with gaps, up to 64 combinations. Do not state a minimum. The retrieval plan covers access to named sources only. It cannot choose a legal interpretation or guarantee a favorable outcome.

## Read the result

`finding` is the substantive outcome on the stated assumptions. `verdict` is the review outcome and determines the process exit code. An unconfirmed scope may read **finding FAIL · review HOLD**. A pending procedure may read **finding PASS · procedures OPEN · review HOLD**. Only a complete approved review can return a positive verdict. The finding conveys no permission to publish or act.

| Exit | Meaning |
|---|---|
| 0 | Review PASS, or a successful planning or inspection step without a verdict |
| 1 | Review FAIL |
| 2 | HOLD or CONFLICT. Read the result to tell them apart. |
| 3 | Invalid input or command. Correct the structure and rerun. |

See [Excel and R inspection](inspection.md) for a direct replay, editable experiment and report integrity check. Preserve prior results when anything changes.
