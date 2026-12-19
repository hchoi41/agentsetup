# Grading the claim · 판정 기준

Grade one claim at a time. These proposed rules distinguish the truth of a claim, the completeness of its review and the condition of a process. The reviewer signs off only on the scope supported by the underlying evidence.

| Verdict | Test | Decision |
|---|---|---|
| PASS · 범위 내 통과 | Required checks support this specific claim, the origin and scope are defensible, no unresolved material counterevidence | State what was established, by which checks, with limits |
| FAIL · 불일치 | A valid test contradicts the claim or a strict process rule fails | Identify the exact broken condition, impact and smallest counterexample |
| HOLD · 판단 보류 | Evidence is incomplete, definitions are ambiguous, or the required rigor cannot be met | Name the missing discriminator and keep the claim open |
| CONFLICT · 근거 상충 | Supporting and contradictory tests coexist for the same claim | Retain both, reconcile definitions and provenance, then narrow or re-evaluate |
| INVALID · 입력 점검 필요 | The input contract cannot be read safely | Correct a copy of the input and rerun. No substantive verdict was produced. |

## What the commands establish

- `match` checks a one-to-one row contract. A definitive violation is FAIL even if other fields are unknown. Unresolved source ambiguity, unknown amounts or no included rows give HOLD in the absence of a definite violation. Inspect every issue. A blank label on a reported row violates the labelling rule.
- `trace` judges each local transformation on its observed input and the separate end result. Any direct failure, including a failing comparable replay, yields FAIL for the overall trace. The recorded original, the final result and the replay results remain separately visible. UNTESTED means no comparable replay. A control with changed conditions cannot establish recurrence. Missing observations, unexplained handoffs or nulls otherwise yield HOLD. A final PASS can coexist with a failed process. A failed final check with no identified step leaves location open.
- `calc` recomputes [one structured numerical claim](calculations.md) from a pinned snapshot. Adding `--report` checks that metric in the delivered CSV. The arithmetic verdict and publication check remain separate.
- `grade` runs that same computation and checks the ledger. Its `coverage_verdict` records declared support, contradictions, missing evidence and gaps. A manual contradiction alongside support gives CONFLICT. A numerical mismatch against the executed rule gives FAIL. A disagreement between executed methods gives CONFLICT. Missing requirements give HOLD. A proxy cannot replace a required source.
- The combined result prioritizes CONFLICT, then FAIL, then HOLD. PASS requires both a successful live recomputation and sufficient declared evidence including a data row linked to the executed formula. Declared support for numerical data and independent calculations cannot substitute for a completed run. A narrative claim alone can receive a complete coverage result and still remain HOLD. Assess qualitative claims manually.
- Keep the decision on the actual claim separate from a software result. The reviewer checks the validity of the rule, sources and scope. An automated PASS cannot resolve a different claim or authenticate a description of an external review.

## Manual release check

Answer each material question with a locator and observation. If the answer is unknown, record the effect on the decision.

1. Is the question precise enough to disprove? Do the time, grain, population, units and tolerance match the intended decision?
   - For comparisons, could the same display fit two different answers? If so, hold the broader claim until a better frame or new evidence distinguishes them. Preserve any narrower claim the evidence supports.
2. Do the original records support the particular statements attributed to them? Did the analysis account for excluded records and blank values?
3. Could two agreeing checks share the same blind spot? Was an alternative explanation tested where needed?
4. Can another reviewer reproduce the check and trace an exception to the first supported location?
5. Does the conclusion remain within the evidence? Are the residual risk and unresolved issues clear?

**Example.** Claim A, “the four included orders net to USD 120”, passes under demo rule R1. Claim B, “each order appears exactly once in the report”, fails because B appears twice and D is missing. A claim that those fixture rows match a live ERP is on hold. Keep all three judgments.
