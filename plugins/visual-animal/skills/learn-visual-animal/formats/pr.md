# PR

What the reader wants to know: how was it before · how does it work now · what do I need to watch for

| Depth | Section | What to fill |
|---|---|---|
| brief | One-line summary | What changed when who does what. Behavior, not implementation |
| | Why it changed | One thing that could have happened if left as is. If the description has no real scene, `(example)` |
| | Before → after | **One and the same situation** in two lines. Mark only what changed |
| | What did not change | One thing easy to mistake as changed |
| | Watch out for | One thing users might run into |
| detailed | Sequence | The changed sequence, in 3–5 steps |
| | Differences by situation | Table: situation · before · after. If the same, `same` |
| | Test coverage | What tests checked / did not check |
| in-depth | Changes by file | One line per file on why it was touched |
| | Alternatives and trade-offs | Approaches rejected, downsides of this one |
| | Review points | file:line and the question to ask |

- Diagram: before on top, after below. The same boxes in the same spots.
- Mistakes: the description is the author's word; the changed lines (diff) are the fact. If they differ, use the changed lines and note that they differ.
- Structure borrowed from: [Google eng-practices](https://google.github.io/eng-practices/review/developer/cl-descriptions.html) — the first line says what changes, the body says why and the downsides
