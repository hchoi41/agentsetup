---
name: keep-it-simple-stupid
description: "Make an output do one thing for one reader. Fix its single purpose, keep in the body only what that purpose needs, move what accuracy requires to an appendix, cut the rest, and remove the notes scattered through the body. Works on any output: prose, code, spreadsheet, HTML, diagram, design. Applies the Zen of Python (PEP 20). Use when the user says \"apply KISS rule\", \"kiss\", \"keep it simple\", \"한 번에 하나씩\", \"too many things at once\", \"too many notes\", \"주석이 너무 많다\", \"simplify this\", \"zen of python\", \"파이썬의 선\", \"PEP 20\", \"import this\", \"flat is better than nested\", \"explicit is better than implicit\", \"errors should never pass silently\", or invokes `/crystal-clear:keep-it-simple-stupid` or `/crystal-clear:kiss` (`/keep-it-simple-stupid` or `/kiss` where the hub copy is installed). Alias: kiss."
---

# keep-it-simple-stupid

One output, one purpose, one reader. Putting in more is the author's convenience; the output exists for the reader's understanding.

## Inputs

- `target`: the output to simplify, or the task about to be done. Default: the output just produced or under way.
- `reader`: who will use it. Default: read it from the request.
- `purpose`: what the reader must be able to do afterwards. Default: read it from the request; if it cannot be read, ask (step 1).

## Procedure

### Fix the purpose

1. **Write the purpose in one sentence**: "After this, <reader> can <decide / do / know> ___." When the request and its files do not let you write it, ask the author, the person who first gave the task. Ask one question at a time, the most decisive first, with two or three concrete options. Keep asking until the sentence can be written. Never cover the doubt by producing an output that serves several purposes.
2. **One purpose per output.** If the sentence needs "and", there are two outputs: make the one asked for, and name the other in one line at the end.

### Sort and build

3. **Sort every element** (sentence, comment, cell, box, line, colour) into four piles:

   | pile | test | where it goes |
   |---|---|---|
   | body | the reader needs it to do what the purpose sentence says | the one page |
   | appendix | the detail matters (accuracy or the record needs it: history, derivation, full data, options not taken, a caveat that changes nothing the reader does) | an appendix at the end of the output |
   | cut | a duplicate, or a mark or detail that carries no meaning | removed |
   | ask | it has substance, the body does not need it, and you would rather drop it than append it | the author decides: ask whether it may be left out; until they answer it stays in the appendix |

4. **Build the body as one page** in the order the reader needs it (see the table below for what one page means per form). The body must work with the appendix removed. When the output is a procedure or plan of more than seven steps, its shape is: two to five phases in order, each headed by what it achieves, with the steps numbered in one sequence across the phases. One level of phases only.
5. **Empty the body of notes.** Each parenthesis, caveat, callout, comment or footnote is one of three things: content (it changes what the reader does: state it once, in its place, as body), appendix, or cut. The body may carry one pointer per appendix ("Details: Appendix A").
6. **Give every mark one meaning.** Position, line, colour, weight, symbol and punctuation form a grammar the reader decodes. A mark whose meaning you cannot state is removed; the same mark means the same thing everywhere. Delimiters: `/` is or; `,` is and (`&` as fallback); a middle dot that could be either is replaced.

### Check and report

7. **Check.** Read the body alone: can the reader do what the purpose sentence says? Are the parts MECE and in a logical order? Does a procedure of more than seven steps have named phases? Is every special case (Rules) asked about? Is every change to what the target specifies made and named in the report? Does a short chat message have no appendix? Does every term the report says the output uses appear in the output exactly so, and does every count match what was moved, cut or asked? If not, the thinking is unfinished; return to step 3, do not add notes.
8. **Report in at most five lines**: the purpose sentence, what moved to the appendix, what was cut, what the author is asked to decide. Name any rule bent for a stated requirement (Rules).

## What one page means

| output | one page is | scattered notes look like | the appendix is |
|---|---|---|---|
| document, email, longer chat reply | one page or one screen; one message, one ask | parentheses, "note that", hedges, footnotes, asides | a closing appendix |
| short chat message | one screen; one message, one ask | pleasantries, hedges, asides | none (Rules) |
| code | one change, one purpose; one function, one job | comments that narrate the code, TODOs, commented-out code, branches for cases nobody asked for | the commit or PR description, a design note |
| spreadsheet | a first sheet that answers the one question | cell comments, colours with no key, "notes" columns | separate sheets for data, assumptions, log |
| HTML page, dashboard | one screen with one message or one action | tooltips, badges, banners, fine print | a details page, or one collapsed section at the end |
| diagram | one sheet, one level, one question | callouts, note boxes, a label on every edge | the sheet one level down, or a notes sheet |
| design file | one frame per state or flow | sticky notes on the canvas | a separate annotations page or spec |

## Rules

- **Nothing of substance is dropped without the author.** A detail that matters goes to the appendix at the end of the output, or the author agrees it may be left out. Only duplicates and meaningless detail are cut without asking.
- **The appendix is part of the output**, at its end. Use a separate file only when the form has no end to append to, or the author asks for one.
- **An existing file is never overwritten.** Write the simplified version beside it as a new version.
- **Do one thing per turn as well.** Deliver what was asked. Extra options, variants and unrequested sections are offered in one closing line, not built.
- **The appendix follows the same rules**: one topic per appendix, ordered, no notes on notes.
- **When working under another agent**, send the question to that agent to pass to the author; do not answer it yourself.
- **A short chat message has no appendix.** A chat message is short when its body (step 4) is at most 100 words. Every element in it is body, cut or ask. A greeting or pleasantry you are unsure about is left out, and the question asks whether to put it back. An element of substance is never left out this way. It stays in the message when the reader needs it. Otherwise one closing line names and offers it, and the report lists it as offered. This rule is standing; it is not reported as bent.
- **A change to what the target specifies is made, then confirmed.** When a rule here fixes the direction of a change to what the target specifies (a failure with no visible signal, a mark with two meanings, a first screen with several messages), write the conforming version in the new file, name each such change in the report, and ask the author to confirm or revert. When the outcome depends on something only the author knows (a special case, a figure, a unit, a term), keep the original and ask. In code, keep behaviour, report a silent failure and ask.
- **A special case is a question for the author.** When an element treats one named case differently from the general rule (a branch, constant, row or formula that exists for one customer, file, person or date), and the request does not already settle it, ask whether it stays in place, moves to data or configuration, or is confirmed with its owner. Naming it as a constant, moving it or commenting it does not settle that. Keep its behaviour until answered.
- **A stated requirement beats a rule of this skill.** When a requirement of the reader, the channel or the form (a regulation, a mandated template) conflicts with a rule here, follow the requirement and name the bent rule in the report. Your preference is not a requirement.

## Common mistakes

- A "balanced" output that serves two readers because the purpose was never asked.
- Moving every note to the appendix unsorted. A note with no substance is cut; one with substance is appended, or the author is asked whether it may go.
- A caveat that changes the reader's action left in the appendix; it is body.
- Shortening by compressing words (dropped articles, symbols, private labels); the reader then has to decode. Cut content, not grammar.
- Decorating: a colour, an icon or bold that carries no meaning.

## The Zen of Python, applied

| line | where applied | what it means for any output |
|---|---|---|
| `Beautiful is better than ugly.` | Step 6; last common mistake | Order and consistent marks, not ornament. |
| `Explicit is better than implicit.` | Steps 1, 5 | Purpose and any note that changes what the reader does are stated in the body. |
| `Simple is better than complex.` | Steps 1, 2 | One purpose, one reader. |
| `Complex is better than complicated.` | Steps 3, 7 | Many parts in order are fine; overlapping or looping parts are complicated: re-sort, do not annotate. |
| `Flat is better than nested.` | Step 4; appendix rule | One level of grouping; no notes on notes. |
| `Sparse is better than dense.` | Steps 3, 5; compressing mistake | Fewer elements, each in full words. |
| `Readability counts.` | Step 7 | Test by reading the body alone. |
| `Special cases aren't special enough to break the rules.` | Special-case rule; step 7 | A one-off case is a question, not a constant. |
| `Although practicality beats purity.` | Requirement rule; step 8 | A stated requirement wins; the report names the bent rule. |
| `Errors should never pass silently.` | Change rule; step 5 | An error, failed check or missing value is content: state or show it; never footnote or blank it; in code, report a silent one and ask. |
| `Unless explicitly silenced.` | Change rule | An error stays silent only where the author says so. |
| `In the face of ambiguity, refuse the temptation to guess.` | Step 1; ask pile | Ask with options about a purpose, figure, unit or term the source leaves open; keep the original. |
| `There should be one-- and preferably only one --obvious way to do it.` | Change rule; steps 2, 6, 7 | One purpose, one meaning per mark, one word per thing in body and report. |
| `Although that way may not be obvious at first unless you're Dutch.` | None | A joke about Python's Dutch creator; no rule. |
| `Now is better than never.` | Step 8 | Deliver now, questions attached. |
| `Although never is often better than *right* now.` | Step 2; one-thing rule | Offer extras in one line; do not build them. |
| `If the implementation is hard to explain, it's a bad idea.` | Step 7 | Fails the check: re-sort, do not add notes. |
| `If the implementation is easy to explain, it may be a good idea.` | Step 8 | A short report is necessary, not sufficient. |
| `Namespaces are one honking great idea -- let's do more of those!` | Step 4; per-form table | Name each group: phase, section, sheet, appendix. |

## Sources

- The Zen of Python, by Tim Peters (PEP 20, public domain).
