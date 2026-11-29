# Good examples — drawio-drill-updown

Diagrams the owner judged good. The skill reads this index before it builds a diagram and opens at most one file from it.

## How to add an example

1. Copy the `.drawio` file into this folder. If you still have the JSON spec it was compiled from, copy that too, with the same base name.
2. Name it `<topic>_<levels>.drawio`, lowercase with hyphens inside the topic. Example: `deploy-pipeline_L1-L3.drawio`.
3. Add one row to the table below. The "Why it is good" cell matters most: say what to imitate, in a few concrete words.

Do not put anything confidential here. This folder ships with the plugin.

## Index

| File | What it shows | Levels | Theme | Why it is good |
|---|---|---|---|---|
| _(none yet)_ | | | | |

Example of a filled row:

```text
| deploy-pipeline_L1-L3.drawio | How a commit reaches production | L1–L3 | minimal | L1 fits in five boxes; every L2 box links down to its L3 sheet; edge labels say what moves |
```

## How the skill uses this folder

- It reads only this index first. It opens one example file, and only when that example's subject or level range is close to the request.
- It imitates the qualities named in "Why it is good": how much sits on one sheet, how levels link, how edges are labelled. It never copies an example's boxes, names or facts into a new diagram.
- The skill's own rules in `SKILL.md` and `references/spec_format.md` still decide. Where an example disagrees with them, the rules win, and the skill says so.
- An empty index changes nothing; the skill works as before.
