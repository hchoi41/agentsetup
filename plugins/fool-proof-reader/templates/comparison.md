# Metric discovery and coverage · 비교 지표 점검표

**A / version** ____   **B / version** ____   **As of** ____

**Question / scope** ____   **Users / constraints / thresholds** ____

## Discover independently

Keep the first two lists separate until both are complete. Include qualitative attributes, observed outcomes and stated promises. Distinguish these in the row definitions.

| Pass | What to look for | Candidate metrics and evidence locations |
|---|---|---|
| A alone | Trace A from first use through exit. Include exceptions, footnotes, dependencies and unique features. | |
| B alone | Start from B’s own terms and use cases. What would a table built around A miss? | |
| Decision | What could rule out either option, change the choice or matter to someone else affected? | |
| Domain | Check relevant specifications, practice, typical failure modes and edge cases. What might both sources omit? | |

## Test the combined list for omissions

Adapt these prompts to the subjects. Add domain rows freely. For each area, enter the metric IDs retained or a reason for exclusion. Record missing evidence separately.

| Area | Examples to consider | IDs or exclusion reason | Open questions |
|---|---|---|---|
| Scope and fit | Eligible users, location, prerequisites, exclusions | | |
| Capabilities and limits | Supported tasks, maximum load, offline use, exceptions | | |
| Outcomes and quality | Yield, accuracy, defects per 1,000 units, customer experience | | |
| Timing and scale | Earliest start, typical and worst delay, capacity at peak | | |
| Money and resources | Initial fee, recurring cost, labor hours, cost per completed unit | | |
| People and workflow | Training, ownership, accessibility, support hours, handoffs | | |
| Dependencies and risk | Compatibility, concentration, safety controls, time to recover | | |
| Change and exit | Renewal terms, switching cost, export format, end of support | | |
| Domain-specific | Supplier minimum order size, role reporting line, or course credit transfer | | |
| ____ | | | |

## Resolve the rows

**Metric ID / group path / metric** ____   **Definition and common basis** ____

**A value / source / date** ____   **B value / source / date** ____

**Supported comparison or gap** ____   **Impact / evidence needed** ____

Suppose A offers pickup. Check B for the same service under other names. If B’s brochure omits pickup, availability and fee are both unknown. If B explicitly rules it out, record “No” for availability and “N/A” for the fee.

## Stop test · 종료 기준

- [ ] Every distinct candidate maps to a row or a documented exclusion. Both subjects were checked for each row. Relevant metrics with no values yet remain visible.
- [ ] Reverse A and B, revisit each relevant area and ask what changes under ordinary, extreme and exit conditions. Record newly discovered metrics ____ and repeat until a full pass adds none.
- [ ] Count distinct rows ____ and identify unresolved comparisons ____ including missing, conflicting or incompatible evidence. List unexplored areas and why ____.

If evidence or time runs out first, report partial coverage. Preserve the missing questions and identify which answers could change the conclusion. Transfer the results to the [workbook input](../references/ab-compare.md).
