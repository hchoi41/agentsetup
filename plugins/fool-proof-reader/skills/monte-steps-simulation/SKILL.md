---
name: monte-steps-simulation
description: "Locate the step where a process error first appears and test whether that same error can be replicated. Use for 오류 발생 단계, 재현성 검증, repeat failures, intermittent discrepancies and known issues. Collect evidence at each handoff. A single quantity forecast is outside scope."
---

# Monte-steps-simulation

**Deterministic checks · 결정론적 검증.** Run every executable check in code. For numerical claims use the [Python calculation guide](../../references/calculations.md). Never use model arithmetic as verification. Generate a numerical expectation from each observed handoff using a tested reference calculation. Verify the handoff separately. Preserve the actual inputs, code, state, outcomes and failure signature for replay. A recorded expectation alone cannot establish correctness. If execution is blocked, record HOLD for the affected claim and state the missing test.

**Where does the error occur, and can it be replicated at that step?** A confirmed cause, an available repair and a verified fix are separate results. A reproducible known issue is useful even when a fix is impossible.

## Locate

1. Define the failure signature, end reference and expected behavior for each step before testing. Fix the version, input, state, environment, random seed or generator state, tolerance, number of attempts and stop conditions appropriate to the risk. Protect originals. Use synthetic, isolated or read-only runs. Record inputs or secure references sufficient to reproduce the test.
2. Capture each immediate input and output at the handoff, before later mutations. Compare each output with an independent expectation for the input it **actually received**. Also compare the final result with a reference derived from the original case. A correct downstream calculation can carry an upstream error. A matching final result can conceal offsetting errors.
3. Identify the first **observed** local divergence. If data disappear between two steps, inspect the boundary. If earlier evidence is missing, name the unobserved interval. Avoid assigning a cause to the first visible symptom. Record later independent errors separately.

## Replicate

4. Isolate each suspect step. Replay its captured input with the same version, rule and state. Use distinct attempt IDs. Count exact recurrences, passes, different failures, unusable observations and changed conditions separately. Exclude the original observation from replay counts. If the original passed and a replay fails, identify the first failing replay and test whether it recurs on later attempts. Keep the failure rate across all comparable attempts separate from the replication count after the first failure. If only an end-to-end rerun is possible, state that limit.
5. Change one factor at a time. Record comparison results separately, including a control. Rerun on fresh inputs to test generality. Exact replay with a fixed seed checks repeatability under that state. Varying seeds describes sensitivity. One occurrence or zero recurrences cannot establish randomness.
6. Report **x of n comparable attempts**. If no comparable replay exists, say untested. If x is zero, say not reproduced in this sample. Mixed results warrant an intermittent observation or further investigation of unrecorded state. Repeated failures under a condition support further investigation of a systematic pattern. Repetition alone cannot establish the fundamental cause.

## Preserve the issue

7. File a [known issue or open observation](../../templates/issue.md) for every material unresolved finding. Give a replay recipe, evidence and limitations. Describe impact, competing explanations and a safe workaround if known. A confirmed failure can coexist with unknown cause and unavailable repair.
8. When authorized, test a suspected cause by changing one factor in an isolated copy. Before calling a repair verified, repeat the original failure case, a control, neighbouring cases and the full output check. Preserve earlier evidence and record any other failures.

Use the [harness](../../references/harness.md) for a linear trace. The demo executes actual synthetic step code. The `trace` command evaluates recorded evidence. For a new process supply a trusted adapter or capture observations manually. A separate installed `6-sigma` skill can supply step snapshots and repeated probes. Keep its original files and distinguish assessed samples from all runs.

**Return** the earliest supported location, evidence gaps, independent downstream effects, exact reproduction count and controls, issue status, cause status, repair status and the next discriminating test.
