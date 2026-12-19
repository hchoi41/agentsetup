# Apply one governing rule · 기준 검증

[Rule-verifier](../skills/rule-verifier/SKILL.md) handles decisions in ordinary language. The CLI checks a single numeric assertion under an externally established register. The skill must still verify that the original words, scope, source population and executable rule agree. For nonnumeric decisions, cite the actual governing passage, evidence location and observed condition. For example, a validated digital receipt satisfies an explicit “paper OR digital” requirement without a paper copy.

## Quick runs

```powershell
python -B . verify-rule '@fx'
python -B . verify-rule '@lift'
python -B . verify-rule '@rebate'
```

Each example includes its own claim, data and a fictional [register](../fpr/examples/registry.json). The fixture digest is embedded only for these demos. The first two failures are expected.

| Assertion | Rule and calculation | Outcome |
|---|---|---|
| [FX claim](../fpr/examples/fx-case.json) · [rows](../fpr/examples/fx.csv) | MX §4. USD 120,000 less 25,000 and 35,000 leaves 60,000. The closing rate movement is 60 KRW per USD. | FAIL. KRW 3,600,000 is KRW 600,000 below the reported amount. |
| [Positive lift](../fpr/examples/lift-case.json) · [rows](../fpr/examples/lift.csv) | W18 §4. For this illustration the internal charter explicitly governs. East rose 6 percentage points and West rose 7. Subtract West from East. | FAIL at −1 pp. Zero would also fail. A board-only brief would leave this internal decision on HOLD. |
| [Rebate](../fpr/examples/rebate-case.json) · [rows](../fpr/examples/rebate.csv) | RB §4. Net sales of USD 100,000 times 0.02. The approved factor must match the contract. | PASS for the USD 2,000.00 amount only. |

For an independent calculation, run `Rscript --vanilla fpr/examples/recheck.R` or source [recheck.R](../fpr/examples/recheck.R) in RStudio. The script uses base R. Its formulas are specific to the supplied examples. The workbook-ready profit example is in [claim checks](claim-checks.md).

### Pilot checks preserved · 재현한 사례

The worked cases adapt fictional pilot materials. Example register entries are illustrative. Original pilot evidence and scores remain untouched.

| Condition | Expected result | Where to repeat it |
|---|---|---|
| Incomplete collections history | Missing settlement amounts leave the movement on HOLD. With the complete data the proposed amount fails. | `test_missing_collections_even_on_a_reconciled_digest` and `verify-rule '@fx'` |
| Pilot charter versus a board-only brief | The internal charter gives −1 pp. A board brief alone or with unclear authority gives HOLD. | `test_board_only_is_not_internal_authority` and `verify-rule '@lift'` |
| Ambiguous facility names or repeat certificates without site IDs | Both routes support HOLD. Three verified distinct IDs pass. A repeated ID fails on the complete list. | `test_facility_evidence_witnesses` and `recheck.R` |
| West distributor card | Example W §3 requires at least 3% growth in net revenue per case at the frozen April mix. Growth is about 3.088%. Exactly 3% also passes. | `test_west_price_boundary` and `recheck.R` |
| Exact versus rounded growth | 15% meets both tests. At 14.5% only the rounded test passes under the example presentation rule. | `test_rounding_at_strict_half`, [profit comparison](claim-checks.md) and `recheck.R` |

Run the named Python tests together with `python -B . test`. Their [source](../fpr/decision_tests.py) preserves the original conditions. In every example the specific measurement rule matters.

### Alternate proof of an unresolved result

The R file tests two independent ways to justify a HOLD. With three verified certificates, “North Works” and “N. Works” might be one facility or two. Alternatively, even without the names, knowing that repeat certificates are allowed and the site-ID crosswalk is absent leaves the distinct count open. Both evidence sets permit a count below three and a count of three. A complete mapping to three different sites passes. Two documents mapped to one site fail the three-site test on this complete roster.

An identical error code is also insufficient to establish identical execution settings. If the strict flag could be 0 or 1, the replay could match or differ. Both possibilities remain until the actual effective flag is recovered. In each example a human checks that the stated possibilities really fit the records. R verifies their consequences. Agreement between two possible scenarios alone cannot establish a universal conclusion.

## Use real evidence

1. **Set the basis outside the claim.** Verify the governing document, approvals, clause, amendments and scope in the authorized record system. Reconcile the approved transcription of the register with the original provision. Obtain the expected SHA-256 from a separately controlled copy or record. A digest calculated from an untrusted file cannot establish permission or authenticity. Do not supply an example register for real decisions.
2. **Check the data.** Reconcile the export to its source population, dates and units. Pin that snapshot before comparing. `python -B . fingerprint inputs.csv` prints its digest and summary. Keep source locations, exclusions, extraction steps and evidence of completeness. Reconcile any change before taking a new pin.
3. **Apply one test.** Populate the assertion and separate register below. Reuse the stable check ID from the plan where available. An inventory locator alone cannot satisfy the check. Test independent alternative evidence on its own reconciled snapshot. Preserve counterevidence even when another test passes.

```powershell
python -B . verify-rule case.json --register rules.json --pin $approvedDigest --source inputs.csv
```

The paths refer to local files. The register pin and the case source digest for this command accept exactly 64 hexadecimal digits in either case. In PowerShell, `Get-FileHash -Algorithm SHA256` reads a local digest. Compare it with the approved value from a different trusted path. Set `$approvedDigest` from the separately verified register record. Inputs are read-only. A missing or mismatched pin leaves the assertion open. Never combine a demo shortcut with external flags.

### Input details

- **Case JSON.** Start with one of the three linked cases. Supply `check`, exact `claim`, originating record family `origin`, `metric`, `scope`, `as_of` (measurement date or last covered day, YYYY-MM-DD), output `unit`, `asserted`, `source_ref` and the original CSV's `source_sha256`. For a period-based claim supply `period_from` as its first day. Both bounds are inclusive. Omitting it requests a single-day check. Keep the separate review or authorization date in the evidence log. A quarterly claim needs the full quarter even if signed later. A new or expiring provision partway through the period produces HOLD. Resolve amendments or split the scope before combining results. An optional `required_rule` object contains `id` and `version` strings. It cannot select one of several competing rules. Use a true or false JSON boolean for an assertion about a threshold. Use a quoted decimal for a reported amount.
- **Register JSON.** The `rules` array uses unique IDs and version strings, a distinct `origin`, approving `authority`, precise `reference`, `definition`, `metric`, `scope`, `from`, `through` and `status`. Use exact metric and scope keys including population and purpose. The date bounds are inclusive. Capture status for the reviewed period and purpose as of the decision date. Check historical approvals before using an export that lists current status only. An approved rule is eligible. Entries explicitly marked `draft`, `withdrawn` or `superseded` cannot supply a governing rule. See the [v6 screening examples](changes-v6.md). An incomplete draft with a different identity does not block the active version. An inactive entry that repeats the active ID and version and could cover the same scope still requires reconciliation, including when its scope is unknown. An approved entry with unclear scope requires review. Do not rely on lexical version order or recency for priority. The register must have a single record per ID and version. Repetitions or contradictory status records for an active identity require reconciliation. Competing versions with incomplete evidence or identical structured terms stay on HOLD. Different executable provisions give CONFLICT even when both happen to give the same answer. A reviewer must resolve priority or equivalence. See each conditional calculation under `alternatives`. Top-level `execution` means a governing rule was selected and the assertion evaluated. A case spanning amendments needs separate tests for each interval.
- **Exceptions.** Use `exceptions: []` only after verifying none apply. A missing or nonempty exception list keeps the result open. Review and document any exception before using an independently authorized, specific replacement rule.
- **Purpose and population.** When using the linked review or including these fields, provide a `purpose` and `population` in the case. Give each candidate rule an approved list of `purposes` and the exact `population`. A pilot charter may supply a pilot criterion while the same measure needs a separate definition for a board report.
- **Context.** Normally every included row participates in the formula. A gross and net definition may require the same ledger but use different inputs. Only when authorized, identify the included rows used solely for context in the rule, for example `"context_only":{"returns":"Gross basis before returns"}`. These rows remain subject to identification and unit checks. They cannot include the rate constant or eliminate all operands. Use `exclude` only for actual exclusions.
- **Source CSV.** Use UTF-8 and the header `id,amount,unit`. Optional fields are `label` and `exclude_reason`. Use plain decimals without grouping separators. With header `id,amount,unit,exclude_reason`, a record `T1,100,USD,Training` requires `"exclude":{"T1":"Training"}` in the rule. The included records must have empty reasons. Fingerprinting reports the digest, included count, excluded IDs with reasons and included units. The R illustration reads the three-column demonstration records only.
- **Operands.** `units` maps every required CSV row ID to its expected unit. Optional `constants` pins contract values as quoted decimals. `exclude` maps excluded IDs to exact reasons. No implicit exclusions. Use the [formula grammar](calculations.md), including the explicit unit operator `apply_rate` and the bounded count operator `share_pct`. In the lift fixture, `_y` means converted people and `_n` means all eligible people, including converters. The rule provides the formula. Its leaves must account for the full included snapshot.
- **Test.** For example, `{"op":"gt","value":"0"}` compares the exact result to zero before rounding. Supported comparisons are `gt`, `ge`, `lt`, `le` and `eq`. `{"op":"reported","places":2,"rounding":"half_even"}` checks a reported amount rounded once. Use `half_up` for ties away from zero. Unsupported tests require a separate review. Do not substitute a calculation that changes the comparison.

### Read the response

Inspect `screening`, the selected `rule`, `execution`, exact result, reason and any source gaps. PASS (0) or FAIL (1) addresses **one structured predicate**. HOLD or CONFLICT (2) requires resolution. Malformed requests or unreadable paths may return INVALID (3). An invalid rule or unsupported expression inside an otherwise readable request leaves the test on HOLD.

For policy-backed claims keep the rule result alongside [evidence grading](grading.md) and the original [checklist](../templates/checklist.md). Inspect the actual published value separately. A general `calc` or `grade` result does not check policy applicability. A passing predicate cannot clear another open requirement or authorize action. An authorized reviewer must confirm any judgment about legal effect, coverage or causation.
