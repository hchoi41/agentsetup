# Single file (code · config · prompt)

What the reader wants to know: what goes in and what comes out · when is it used · where do I change it

| Depth | Section | What to fill |
|---|---|---|
| brief | One-line summary | What it takes and what it returns |
| | Use | Who, while doing what |
| | Input and output | Diagram: input → what it does → result |
| | One input, walked through | One input, all the way through |
| | Watch out for | One thing that goes wrong without an error |
| detailed | Rules | Table: when this · then this |
| | Values and defaults | Values that change the outcome when changed |
| | Where to change | What you want · line to change · what changes with it |
| | File map | line range · what it does |
| in-depth | Conflicting rules | With line numbers |
| | Dependencies | Files and requests pulled in from outside |

- Diagram: if there are several results, one line per result.
- Mistakes: do not read it out line by line from top to bottom.
- Structure borrowed from: reading by tracing one input by hand (no separately verified source)
