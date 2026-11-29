# Repository

What the reader wants to know: what does this do · who does what inside · where is the code that does X

| Depth | Section | What to fill |
|---|---|---|
| brief | One-line summary | What it takes in and what it does for you. For ELI5, one analogy |
| | Big picture | Diagram: 3–5 boxes. By job, not by folder name |
| | One request, walked through | One request from coming in to going out, in 5 steps |
| | What to remember | Up to three. Easiest to misunderstand first |
| detailed | Code map | Table: job · folder or file. Answers "where is X" |
| | Behavior by situation | Table: when this · then this. Defaults, failures, limits first |
| | Invariants | Promises the code never breaks (e.g., saving happens in one place only) |
| in-depth | One step, zoomed in | One of the 5 steps above, by file:line |
| | Cross-cutting concerns | Config, error handling, logging, permissions |
| | First change | Files to open first, commands to run |
| | Not read | Parts skimmed or not seen |

- Diagram: the way in runs left to right, the way back runs downward. Match the arrow numbers to the step numbers in `One request, walked through`. Draw a loop only once and write `back to step 2`.
- Mistakes: do not copy the folder list as is. If it is large, draw only one path and say so.
- Structure borrowed from: [matklad ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html) — big picture → what is where → rules it keeps → things that span many places
