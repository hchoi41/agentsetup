# Verify quotations against local records · 인용 위치 확인

**LOCATED only answers “Where do these exact words occur?”** A quote from a proposal may be perfectly accurate even when the final terms say something different. Always inspect the surrounding material for scope, version, exceptions and opposing evidence. A complete set of citations grants no approval.

## Try the close · 결산 예제

After extraction run from the folder containing `__main__.py`.

```powershell
python -B . decompose '@close' --passages '@close' --budget 2
Rscript --vanilla fpr/examples/close-recheck.R
```

The first command checks 14 excerpts against the approved example bytes. It records the condition, source, one-based line and column, and quote for each match. Read [PE3 section 4](../fpr/examples/close-procedure.md) and the [activity table](../fpr/examples/close-activity.csv) yourself. A receipt on 1 November occurs after the cutoff. The reversed invoice contributes zero. The remaining balances are 30,000, 40,000 and zero. At the booked rate of 96 and closing rate of 95 per 100 units, the loss is 700 reporting units. [Base R](../fpr/examples/close-recheck.R) computes that result separately from the activity CSV. The script verifies this fictional example only.

## Use on authorized records · 적용 방법

The assistant prepares a [plan](../fpr/examples/close-plan.json) and a separate [passage list](../fpr/examples/close-passages.json). Keep the originals read-only and preserve the earlier plan. Obtain consent for the relevant records under the normal review authority. Use small UTF-8 text, Markdown, CSV or JSON snapshots in the same local folder as the passage list. For a PDF or workbook retain the original and independently check the transcription and page or cell references. Never execute a submitted file.

1. Run `python -B . decompose plan.json --budget 2`. If a checklist applies, include `--checklist items.json` on both runs. Preserve `plan_sha256` and, when present, `support.requests_sha256`.
2. Use schema `passages-1`. Include the plan digest and the request digest only when a checklist has items. For each selected source ID give one local filename and its approved file SHA-256. The same document can be used for several questions.
3. Each citation names a `target` such as `claim:authority` or `request:U1`, its `source`, a `role` of `support` or `oppose`, and `quote`. Copy 12 to 2,000 printable characters from a single physical line. An optional positive `line` narrows the search. A citation must match exactly once in that range. Match case, spacing and punctuation literally. Initial UTF-8 BOM and CR/LF variants are recognized when resolving lines. File hashes cover the original bytes.
4. Review the list and its allowed file set against the actual task. Take the SHA-256 of the final list and keep it in a separate trusted record. For instance `Get-FileHash -LiteralPath passages.json -Algorithm SHA256` computes the digest. A new digest cannot establish earlier approval. Use the retained value as `$passagesPin`.

```powershell
python -B . decompose plan.json --passages passages.json --passages-pin $passagesPin --budget 2
```

One complete route is required per question. Assign a quotation to each question it supports. This test considers a route cited if each required file has at least one located supporting quote for that question. It cannot tell whether the quotes prove every part of a condition. A material objection must be retained. If an unplanned source is needed, preserve the old plan, document the reason for the new route, and get its applicability confirmed before relying on it.

| Status | Effect |
|---|---|
| LOCATED · exit 0 | All listed quotes located, no flagged opposition or duplicate bytes, and declared routes covered. Assess relevance and perform the actual checks. |
| REVIEW · exit 2 | Resolve a gap, changed bytes, ambiguous match, opposing quote or other issue. No evidence files are opened when the passage-list digest is missing or mismatched, the plan or requests differ, or the cap is too small. |
| INVALID · exit 3 | Correct the schema, target or filename. No result on the assertion. |

The list selects one to 64 distinct records and up to 512 excerpts. Use at most 1 MiB for the list, 8 MiB per file, 32 MiB total file content and 128 MiB cumulative bytes searched across excerpts. Use separate smaller inspections when the search limit is reached. Keep overall limits and unresolved questions visible across the parts.

The optional ID-only record check and the passage check are separate. A located quote cannot close a procedure. Use the [linked review](linked-review.md) to execute supported predicates and record any open work.
