---
name: 6-sigma
description: >-
  This tester runs a user's multi-step process many times and snapshots each step's output for an AI or person to judge. Despite its name, it does not explain or teach Six Sigma, DMAIC or defect metrics. Skip explanations or slide outlines about quality methods, a general statistics question, a single unit test or a code review. Skip any simulation that is not meant to find errors at each step of a multi-step process, including a Monte Carlo estimate of a single quantity such as pi, an integral or a completion probability. Simulate runs or repeat them on dummy inputs for a data pipeline, an AI workflow or the skill's worked example, then tally error rates at each step. Requests for these tests may say “6-sigma”, “six sigma this process”, “where does this process/pipeline go wrong”, “test each step / substep”, “error tally”, “systematic or random errors”, “Monte Carlo test of a pipeline”, or “snapshot each step's output”.
---

# 6-sigma

The skill tests a process by simulation (for example Monte Carlo simulation) and by actual runs on dummy inputs, and takes snapshots of each substep's outputs (as many as requested). It then marks and tallies where errors occur most often and whether they are systematic or random.

Why: AI outputs can be hard to understand, especially under time pressure, because an AI can produce more text than a person has the attention or time to read.

## Workflow

1. Before running, write a JSON test definition. List the substeps in order. Give each an intended result, an observable error criterion, a snapshot format and the number of snapshots requested in each mode. Describe input distributions, name the condition fields to investigate, set the simulation count and seed, and specify dummy inputs and repeats. For a controlled comparison, specify a pair of fixed inputs that differ in the condition of interest, repeats per arm and snapshot counts per substep in each arm. Use neutral names and include the information an assessor needs to judge the result.
2. Write the process adapter in Python. For another language, use a Python adapter that calls the requested executable with `subprocess.run`, an argument list and a documented input/output format. Pass it a seed drawn from `rng` if it uses randomness. Capture each substep's immediate input and observed output, including downstream inputs that were already wrong on arrival.
3. Run `simulate` to sample inputs from the stated distributions and run the process N times. Run `actual` to execute the process K times on each dummy input. Run the probes. The engine records all substep outputs and selects the first requested runs of each mode independently for each substep. Size the actual sample to include complete repeat groups. For a `png` step, supply one screen capture for every selected slot.
4. Build the assessment sheet. It carries each snapshot's identifier, digest, intended result and error criterion. Give the assessor the sheet and any PNG assets it references. Keep the process implementation, checks and earlier assessments out of that handoff.
5. Have an AI or person judge every snapshot against the stated result. Tell the assessor to judge each snapshot using only the sheet and any PNG assets it references and to open no other file, and give an AI assessor either those files with no file access beyond them or the sheet and any referenced images in its prompt with no tools at all. Record `error` or `ok`, a reason for each error, and the assessor's name in a copy of the marks template. Preserve the id and SHA-256. An assessor working from the sheet alone can return the same five CSV columns directly.
6. Run `precheck`, `tally` and `report`. The report opens with assessed cases, errors and rates by substep. It gives the run counts, requested and saved snapshots per substep and mode, assessor names, concentrations, named tests, error traces and agreement with the automated checks. The AI's or person's marks are the marks of record.
7. Run `verify` using a separate empty replay directory. It reruns the main modes and probes, checks the snapshots and counts, recomputes the tally and reconciles the report with the marks. For a supplied capture it verifies and reuses the original supplied bytes. A new screenshot requires a new observation by its supplier.

## Reading the evidence

Start with the numerator and denominator. The overall rate includes probe arms, which can deliberately overrepresent a condition. The separate simulation and actual columns show how often errors appeared in those samples.

For each affected substep the report shows errors under each recorded condition value. A two-sided Fisher exact test compares a suspect condition with its control. Repeated actual runs show whether the same dummy always failed or changed between success and failure. A two-sided Wald–Wolfowitz runs test checks for unusual ordering within a mode and condition. The report gives its minimum counts and decision rule. A random verdict describes observed variation on fixed inputs. A systematic verdict identifies a reproducible association in this test. Small counts, conflicting results and untested conditions can give an inconclusive verdict. Report that uncertainty.

## Adapter contract

Use the [worked definition](example/test_definition.json) as the schema example. Adapter and dummy directory paths are relative to the definition. Use portable identifiers for substeps, condition fields and probe names. Give each probe a neutral name such as `repeat_1` because the assessment sheet shows `probe_<name>_a` and `probe_<name>_b`. Condition fields are top-level scalar input fields. Adapter inputs, outputs and intermediate evidence must be finite JSON data.

- `SUBSTEPS` is the ordered list of substep names.
- `sample_inputs(rng)` returns one input object drawn from the stated distributions.
- `load_dummy_inputs(directory)` returns an ordered list of `{"key": "unique name", "inputs": {...}}` records. Use a stable order.
- `run_process(inputs, rng, run_id)` executes the process once and returns a dictionary keyed by substep. Each value is `{"input": observed_step_input, "output": observed_step_output}`. Save values as they were at the handoff if later code mutates them. The run id is a string such as `r0001`.
- `CHECKS` maps each substep to a function taking the observed step input and output and returning `True` for agreement with the intended result or `False` for an error. These functions supply a separate agreement measurement.

Use the supplied random generator, fixed input ordering and stable serialization. On replay, external commands need the same executable, data and environment. Keep the definition and adapter with the results. If the definition moves independently or is on another volume, set `SIX_SIGMA_DEFINITION` to its current path before `precheck` or `report`.

## Commands

Run these from the skill directory. Replace angle-bracketed arguments with values. Quote paths containing spaces.

```text
python scripts/six_sigma.py run --def <test_definition.json> --mode simulate|actual|both --out <dir> [--seed N]
python scripts/six_sigma.py probe --def <test_definition.json> --out <dir>
python scripts/six_sigma.py add-snapshot --out <dir> --file <capture.png> --run-id <r0001> --mode <mode> --substep <name>
python scripts/six_sigma.py sheet --out <dir>
python scripts/six_sigma.py precheck --out <dir>
python scripts/six_sigma.py tally --out <dir> --marks <marks.csv>
python scripts/six_sigma.py report --out <dir> --marks <marks.csv>
python scripts/six_sigma.py verify --def <test_definition.json> --out <dir> --marks <marks.csv> --rerun-out <separate-empty-dir>
```

`add-snapshot` fills a selected run/mode/substep slot. It can also replace that slot's text rendition with a supplied PNG. There is one assessed case per slot. The engine preserves the supplied bytes separately and embeds the case header in the indexed PNG. Rebuild the sheet and obtain current marks after changing a rendition.

The [example instructions](example/README.md) give the exact commands, the assessor handoff and the location of the saved run.
