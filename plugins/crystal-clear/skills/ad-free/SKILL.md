---
name: ad-free
description: "Removes the adjectives and adverbs a report does not need, in English or Korean business prose (reports, memos, e-mails, decks, status reports). Use when the user says \"ad-free\", \"remove adjectives and adverbs\", \"cut the adjectives\", \"too many adjectives\", \"no adverbs\", \"strip the modifiers\", \"수식어 빼\", \"형용사 부사 빼\", \"형용사·부사 없이\", \"수식어가 너무 많다\", or invokes `/crystal-clear:ad-free` (`/ad-free` where the hub copy is installed). To rewrite claims into numbers with their source locations (feedback, reviews, findings, \"형용사 말고 숫자\"), use write-analytical-style; to audit metaphors, use de-mannerism; to decide what stays in the body, use keep-it-simple-stupid."
---

# ad-free

A modifier stays only if deleting it changes what the sentence claims. Everything else goes. A claim that stood on a deleted word gets a fact from the text, a question to the author, or a visible cut.

## Inputs

- `target`: the report or business text, English or Korean. Default: the text just produced or under way.
- `sources`: files the author supplied with it (data, attachments, earlier reports). Default: none.

## Procedure

1. **Open every supplied file** before step 4. A fact found there counts as text; name the file in the report. If a file cannot be opened, say so in the report.
2. **Build the protect list** and skip its items: numbers, quotations, names, titles, defined terms, column and variable names, status values with a key (On track, Amber, 정상), code, legal and audit terms of art (material weakness, qualified opinion, 한정의견, 중요한 취약점).
3. **Test each adjective and adverb.** Read the sentence without it. If the claim changes (see the test below), keep the word and record its reason in one word. Otherwise remove it. Remove phrases that announce emphasis ("It is worth noting that", 주목할 만한 점은) the same way.
4. **Repair a claim whose only support is a removed word or a predicate adjective** (it rated, sized or timed something):
   a. The text or a supplied file holds the fact: put it in place, unchanged.
   b. It does not: ask the author for the figure, date or observation. A removed word: keep the bare claim; where the sentence needs a value to stand (a timing such as "soon", 곧), put a visible placeholder: `[date?]`, `[일자 확인 필요]`. A predicate adjective: leave it as written and add `[figure?]` or `[수치 확인 필요]`; for a timing, `[date?]` or `[일자 확인 필요]`.
   c. The bare claim states nothing (praise was the whole claim): cut the sentence and list it in the report.
5. **Repair grammar next to each deletion only**: particle, ending, article, comma. Keep the source register (보고서 endings such as -함, -임, -습니다). Every sentence must stay grammatical.
6. **Run the check below**, then write the new version beside the original, never over it: `<name>_ad-free.<ext>`, or the next version number where the name carries one. In chat, give the cleaned text in full, then the report.

## Necessity test

| keep the word when it | reason | English | Korean |
|---|---|---|---|
| picks out which thing is meant | referent | net, unaudited, quarterly, new, domestic | 연결, 별도, 누적, 신규, 잠정 |
| sets truth, scope or time | truth, scope, time | not, only, all, most, some, at least, approximately, already, still, yet, partially | 안, 못, 않다, 아직, 이미, 여전히, 더 이상, 약, 일부만, 대부분, 모두 |
| is part of a term, name, title, status value or quotation | term | free cash flow, high-yield bond | 당기순이익, 영업이익률 |
| states a comparison that a number in the sentence supports | number | higher, at 12% against 9% | 전년 9%보다 높은 12% |
| guards a forecast, estimate or stated doubt | uncertainty | expected, estimated, may, likely, arguably | -ㄹ 것으로 예상, 추정, -로 보인다, -인 것 같다 |

Remove: intensifiers (very, highly, 매우, 상당히), evaluation (robust, excellent, 탁월한, 획기적인), stance (clearly, obviously, 분명히, 당연히), redundant pairs (completely eliminated, future plans), superlatives with no comparison set and period, and vague degree or timing with no number or date (significantly, sharply, soon, 크게, 곧): repair under step 4. A word on the Remove list is not kept under the time or scope row. The words named in that row are never vague degree or timing: yet, still, 아직, 이미, 여전히 and 더 이상 state what holds now, not a date.

| source | cleaned | calls |
|---|---|---|
| The highly experienced team has not yet delivered the new, extremely robust unaudited Q3 forecast. | The team has not yet delivered the new unaudited Q3 forecast. | kept: not yet (time), new, unaudited, Q3 (referent); removed: highly experienced, extremely robust |
| 탁월한 신규 채널의 매출은 크게 늘었으나, 관련 비용은 아직 반영되지 않았음. | 신규 채널의 매출은 3.1억 원에서 3.9억 원으로 늘었으나, 관련 비용은 아직 반영되지 않았음. | 크게 → both values from the text's table; kept: 신규 (referent), 아직 (time: pending, not excluded); removed: 탁월한 |

## Rules

- **Change only modifiers.** Do not reorder sentences, switch passive and active, rewrite the opening, merge or split sentences, or add comparisons. "It reads better" is not a reason; offer such edits in one closing line.
- **Delete the word, not the sentence.** When an evaluative word sits beside a classifier or a claim, remove only the evaluative word. Cut a sentence only under step 4c.
- **Keep a stated belief and its holder.** "The board strongly believes X" becomes "The board believes X", never nothing.
- **Numbers in the cleaned text come from the source**: a source value, or the plain difference of two source values with the same unit, scope and period length (two quarters, two years). A share, growth rate, ratio or back-calculated prior value goes into the question, not the text, even when the arithmetic is simple and you plan to ask the author to confirm it.
- **Never invent a number or date.**
- **Korean truth words stay.** 아직, 이미 or 더 이상 with a negation is a different claim from the bare negation: pending is not the same as excluded. "It is only an adverb" is the excuse this rule answers: the test is the claim, not the part of speech.
- **A predicate adjective is the claim** (매출이 높다, demand is strong). Do not delete it. One that rates or sizes with no number is repaired under step 4: a, b, or c only when praise is the whole claim (The team did excellent work). One that states a status or category (unavailable, 미감사) stays as written, with no placeholder. Adnominal forms (관형형) and adverbs (부사) follow the test.
- **Questions go to the author one at a time**, most decisive first, with options: (a) give the figure or date, (b) keep the bare claim, (c) cut the sentence. Under another agent, send the question to that agent.

## Report

At most six lines, then one question. No tables, no per-word change log, no appendix, no closing paragraph.

1. The file written.
2. Counts: removed, replaced with a fact, kept (by reason), sentences cut.
3. Kept words that look evaluative: word, then a reason of five words or fewer.
4. Sentences cut, by their first words.
5. Placeholders and open claims: count and locations.
6. One line offering edits outside this pass, if any.

## Check

- Does every source sentence still exist, unless the report lists it as cut?
- Does every negation keep its time or scope word (yet, still, 아직, 이미)?
- Did every classifier survive (new, net, 신규, 연결)?
- Is every number in the cleaned text in the source, or a plain difference of two source values?
- Is every claim no more certain than in the source?
- Are protected items unchanged, and is the report six lines or fewer?

If any answer is no, fix it and run the check again.

## Common mistakes

- Stripping every -ly or -게 word: yet, only and approximately carry the claim.
- Keeping "yet" in English but deleting 아직 in Korean.
- Putting a computed share or prior-period value in the text for the reader's convenience.
- Softening instead of supporting: "significant" becomes "notable".
- Dropping a claim, a classifier or a forecast hedge together with the intensifier beside it.

## Sources

- William Strunk Jr. and E. B. White, *The Elements of Style*, 4th ed.
- William Zinsser, *On Writing Well*.
- Stephen King, *On Writing*.
- ProWritingAid, *20 Editing Tips from Professional Writers* (e-book).
