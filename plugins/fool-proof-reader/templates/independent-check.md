# Independent check · 독립 교차검증

## Give each reviewer separately

- Decision question, frozen scope and definitions
- Same authorized starting snapshot or named independent evidence source
- Unit, period, grain, cut-off, exclusions and tolerance decided in advance
- A blank end table with key, result, method, evidence locator, uncertainty and exceptions

Withhold the other result and intermediate work. Ask each team to derive the result independently and keep its steps. Use authorized reviewers only. If one person is available, apply two different procedures and disclose the common reviewer. If both use the same source, label that dependence.

Each reviewer should run a reproducible calculation and supply the raw input fingerprint, formula or code, output, unit and rounding rule. Use [the calculation guide](../references/calculations.md) for supported claims. A second language-model answer supplies no computational evidence.

## Reconcile after both results are frozen

| Key | Result A | Result B | Signed residual | Within tolerance? | Shared source / assumption | First divergence |
|---|---:|---:|---:|---|---|---|
| | | | | | | |

Compare coverage first. Examine disagreements by key before netting. Agreement depends on the tested scope. A shared omission may survive both calculations.

**Worked check.** Net from signed values gives 100 + 20 − 20 + 20 = 120. Gross less returns gives (100 + 20 + 20) − 20 = 120. These calculations share their source. Independently aligning source and report IDs exposes a duplicate B and a missing D even though both sums agree.
