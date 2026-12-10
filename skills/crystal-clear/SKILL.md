---
name: crystal-clear
description: "Runs every applicable skill of the crystal-clear plugin on one target and delivers one new version, one report and one list of questions. Use when the user says \"crystal-clear\", \"run all crystal-clear skills\", \"run the whole plugin\", \"apply every clarity skill\", \"make this crystal clear\", \"전부 돌려\", \"crystal-clear 전체 적용\", \"클리어 스킬 다 적용\", or invokes `/crystal-clear:crystal-clear` (`/crystal-clear` where the hub copy is installed). When the user names one skill of the plugin, use that skill alone."
---

# crystal-clear

Run the skills of the plugin on one target, coarse to fine: purpose, structure, evidence, words, punctuation.

## Inputs

- `target`: the file or text to clear.
- `purpose`: what the reader must be able to do afterwards (step 1).
- `passes`, one line: `all` (default), `only: <names>` or `skip: <names>`. `only:` with one name is the same as naming that skill: run it alone under its own rules and report.

## Passes, in order

| # | skill | runs when the target is | skip reason |
|---|---|---|---|
| 1 | keep-it-simple-stupid | any output | - |
| 2 | declutter-nested-list-flowy | a nested outline | not a nested outline |
| 3 | minto-pass | business or application writing that must lead with its conclusion | no conclusion to lead with |
| 4 | datahead | an explanation of data with numbers | no data claims |
| 5 | write-analytical-style | feedback, reviews, coaching pages or findings | not feedback or findings |
| 6 | ad-free | a report or other business prose | not business prose |
| 7 | tidy-lists | text with delimiters or inline enumerations | no lists or delimiters |

The table column is the test. A skill's own "When to use" section or description may narrow it by the kinds of target it names or hands to another skill; its trigger phrases are not required. A pass whose test fails gets the table's skip reason. A pass the user skips gets "skipped at request".

## Procedure

1. **Purpose.** Write "After this, <reader> can <decide / do / know> ___." If the request and its files do not let you, ask the author now, once, with two or three concrete options.
2. **Run** the passes in table order on one working copy, body and appendix, each read from `../<name>/SKILL.md` (no folder: skipped, "not installed"). The purpose sentence governs every pass: a later pass moves an item from the appendix to the body only when it finds the item changes what the reader does, and names the move in its line. For a nested outline, pass 2 takes its inventory and node keys from the original, before pass 1 changes anything, and reconciles its move map and counts against it. In every pass:
   - Target and purpose are fixed: skip its own scope or purpose question.
   - Outside a document editor, its editor tools (`read_doc_section`, `propose_doc_edits`, `ask_user_question`) mean the environment's equivalent.
   - Its questions go to the list, not to the author.
3. **Apply, then list.** The original stays untouched, so the new version is the proposal. Apply every change a pass makes or stages and name it in that pass's report line. Do not ask about a change you applied. One exception: a change made under keep-it-simple-stupid's rule "A change to what the target specifies is made, then confirmed", by pass 1 or by pass 7 for delimiters, is applied and named in its line, and its confirm-or-revert question joins the list, one question per change. A filler opener or closer has no substance, so pass 1 cuts it and its line names it. A sentence ad-free cuts under its step 4c is cut and listed. Keep the original wording and ask only when the change (a) alters a fact: a number, name, date, negation, scope word, or who did what; (b) picks one reading of a sentence whose two readings lead the reader to different actions (an ambiguous sentence); (c) drops a claim or list item that has substance.
4. **Fixed defaults.**
   - Modifiers: pass 6 removes them, by ad-free's own protect list, necessity test and step 4. No other pass removes one on ad-free's behalf, also when pass 6 is skipped; a rewrite that a pass's own rules call for (write-analytical-style rule 3) still applies. A word pass 6 removes is not kept "until the author answers". A predicate adjective (매출이 높다, demand is strong) follows ad-free's predicate rule: it is not deleted.
   - Delimiters: pass 1 leaves them to pass 7, which applies keep-it-simple-stupid step 6's delimiter line with its own work (when pass 7 is skipped, pass 1 applies it). Inside this skill the following replaces tidy-lists step 2's question and decides where the two skills disagree. A mark the author uses consistently with one meaning stays, even against convention, with no question; a mark used with two meanings counts as mixed. Where one role has mixed marks, apply the majority mark (tie, or a mark another role keeps: the convention mark) and list it. Ask only when the marks could mean "and" or "or" and the reading changes what the reader does.
   - Derived numbers: in the body only when every input comes from the source, with the calculation in the appendix (in a short chat message, offered in its closing line); a figure that needs an assumed input goes in a question. For every pass, "the source" is the original target and its files plus what earlier passes derived from them, so pass 6 keeps the labelled figures pass 4 added.
5. **Write** the new version beside the original as the next version (`<name>_v2.<ext>`); with no file, in the reply. No intermediate versions.
6. **Questions.** A question exists only for cases (a) to (c) of step 3, that confirm-or-revert question, a missing figure or date, or a fact only the author has. Each appears once, in the report's list; nothing is asked above the new version. Most decisive first, with two or three concrete options. Under another agent, send the list to that agent.
7. **Report** with the recipe below, then run the check.

## Report recipe

```
Purpose: After this, <reader> can <...>.
Passes in order, coarse to fine:
1. keep-it-simple-stupid: ran. <what changed>
2. declutter-nested-list-flowy: skipped. <reason>
...
7. tidy-lists: ran. <what changed>
Ran: <N> of 7. kiss is the alias of pass 1, not a pass.
New version: <path>
Questions for the author:
1. <question> Options: (a) ... (b) ...
```

These lines and nothing else: no change log, no second copy of the questions. Check before you deliver:

- Is N the count of lines that say "ran"?
- Is every change a line names present in the new version, with the same words and counts?
- Is every original fact in the body, the appendix or a question?
- If pass 6 ran, is every evaluative word left in the new version protected, kept or marked with a placeholder under ad-free?
- Is every ambiguous sentence left as the author wrote it?
- If pass 7 ran, re-read: does each delimiter role use one mark, and each mark serve one role, except where a question asks about it?
- Is each question listed once and about a fact, a reading, a dropped claim or a change to confirm?

If any answer is no, fix it and run the check again.

## Rules

- Never invent a number. Rewrites stay in the target's language.

## Common mistakes

- Keeping an adjective ad-free removes "until the author answers": its step 4 settles the claim now.
- Rewriting an ambiguous sentence under the likelier reading and asking to confirm.
- Counting `kiss` as a pass, or an opening count that disagrees with the pass lines.
