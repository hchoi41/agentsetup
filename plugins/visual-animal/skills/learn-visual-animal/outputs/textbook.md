# Textbook

What the reader wants to know: what are the parts · what sits inside what · where do I find a thing again

| Depth | Section | What to fill |
|---|---|---|
| brief | Title | `# <Subject>`, then one sentence saying what the whole is |
| | Contents | Every chapter, section and subsection by number and title, nested, then `Glossary` and `Index` |
| | Chapters `## 1` | The whole cut into its largest parts. Chapter 1 names the whole and the smallest pieces everything else is built from |
| | Sections `### 1.1` | Each chapter cut into its parts |
| | Glossary | Table `Term · Meaning · Defined at`, alphabetical. One plain line per term, and the address where the text defines it. When the name itself explains the idea, end the line with what the name says, in parentheses: `(Mutually Exclusive, Collectively Exhaustive)` |
| | Index | `- entry — address, address`, alphabetical. Every glossary term and every idea a reader would look up |
| detailed | Subsections `#### 1.1.1` and items `(a)` | The next two levels down |
| | Example | An example the source gives, inside the part it shows, as a paragraph that begins `Example:`. It is not a child unit |
| in-depth | Items `(1)` · `(A)` · `(i)` | As deep as the source goes |
| | Cross table | Where two independent ways of cutting apply, a table under that unit: rows one way, columns the other |

- Levels and labels: chapter `1` · section `1.1` · subsection `1.1.1`, as headings · then nested list items `(a)` · `(1)` · `(A)` · `(i)`. Below a subsection go to `(a)`, never `1.1.1.1`. The address of a unit is its path: `2.1.3(b)(2)`. Use a level only where the content has one.
- Inside: a child is a part, a kind or a case of its parent. If it is not inside its parent, it is in the wrong place.
- One cut per parent: the children of one unit are divided one way. Name that way in the parent's own text: `Split by: <what>`. Children do not overlap, and together they cover the parent as far as the source goes.
- No only child: a unit with one child is one unit. Merge them.
- Two ways to cut: do not force one tree. Build the tree on the main one and cross the other in a table.
- Idea before name: a unit's first sentence says the idea in plain words. Name the term after it, in bold, once, where it is defined, spelled exactly as the Glossary lists it. A heading names the idea, not the jargon. Every bold term goes in the Glossary.
- Bare: two sentences per unit at most, not counting `Split by:` or the source place. No introductions, no recaps, no transitions.
- Source place: from `detailed` on, end each unit with where it came from, in square brackets: `[L12]` · `[p.4]` · `[03:10]`.
- Section → place: the source format's sections are not the chapters. One-line summary → the sentence under the title · walk-through, example → an `Example:` paragraph in the part it shows · insights, watch-outs, limitations → units in the part they apply to · the read / not-read line → the last line, after the Index.
- Check: **after writing everything**, save the outline to a file and run `python "${CLAUDE_SKILL_DIR}/scripts/check_textbook.py" <file>`. Fix until it prints `RESULT: pass`. It checks the parts, the numbering, only children, the Contents, `Split by:`, the Glossary and the Index. It cannot check that a child is truly inside its parent: reread each parent with its children for that.
- Handing off: the screen belongs to the draw stage (stage 2 in SKILL.md). One page. The page's side Contents stays visible and links to every unit. At every width, including 900 px and narrower, keep `position: sticky` or `fixed` in every screen media query and use `max-height` with `overflow-y: auto` or a compact bar so the Contents never covers the text. It lists chapters, sections and subsections as the outline's Contents does, and also lists each lettered or numbered item under its nearest enclosing subsection, section or chapter. Put those item links in a `<details>` element that starts closed so they stay folded until the reader opens it. The side Contents links to the Glossary and the Index themselves; their entries do not count as units. Every unit shows its full address and uses that address unchanged as its id. A subsection shows `2.1.3`; an item shows `2.1.3(b)(2)` and uses `id="2.1.3(b)(2)"`. Glossary and Index entries link to their addresses. Render Glossary and Index entries as the outline writes them, parentheses included. After drawing, save the outline beside the page and run `python "${CLAUDE_SKILL_DIR}/scripts/check_textbook.py" <outline.md> --html <page.html>`; fix the page until it prints `RESULT: pass`. No cards, charts or decoration beyond the one diagram. In chat, write the Markdown as it is; the one diagram goes in chapter 1, under the whole.
- Mistakes: making the source format's sections the chapters · numbering four deep · splitting one parent two ways at once · a Glossary term the text never uses · opening a unit with the term.
- Structure borrowed from: the U.S. Code's levels (subsection `(a)` · paragraph `(1)` · subparagraph `(A)` · clause `(i)`) · MECE and issue trees · Ranganathan's faceted classification, for the cross table
