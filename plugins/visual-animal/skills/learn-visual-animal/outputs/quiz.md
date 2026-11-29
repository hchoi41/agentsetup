# Quiz

What the quiz-taker wants to know: what must I know · can I make judgments with it · what should I review

| Depth | Section | What to fill |
|---|---|---|
| brief | Must-knows | 3–7: what + why + place in the source. **Write them before the questions** and hide them until answered |
| | About 6 questions | One per must-know. identification → flow → reason → situational judgment, ending with `In your own words` |
| | Feedback | Right after each answer: right/wrong → reason → when the chosen wrong option would be true → place in the source |
| | Retry | Only the wrong ones and the guessed-right ones. Test the original question's rule in a **different situation** and promise another retry only if the page adds it |
| | One-page summary | All must-knows, wrong ones marked, question numbers to redo tomorrow and in a week |
| detailed | Change one condition | 3 questions. Change only one condition of an earlier situation. Mix in some whose answer stays the same |
| | More in your own words | 2 questions. A model answer and 2–3 points it must include |
| in-depth | Long case | 4–5 judgments in one situation. Feedback gathered at the end |

- Section → question: One-line summary, Background → identification · Sequence, Method → order, who does it · walk-through, Before → after → prediction · Why sections, Key result → options that differ only in the reason · What to remember, Limitations → situational judgment, catching misconceptions
- How to choose: what you would do differently if you did not know it → what is easy to get backward → the reason behind something else. Names and numbers only when they are used in a judgment.
- Questions: a question that states all its premises, three options, `sure/guessed`. Wrong options are true under a neighboring condition, or are common misconceptions. If you cannot write when it is true, discard it.
- Pre-release check: **after writing everything**, reopen each place in the source (`file:line "the text of that line"`) and check: does that line decide the answer · is there a case where another option is also right · can it be solved by picking the longest option (match the lengths, and scatter the correct positions **before writing**) · do earlier explanations or hints give the answer away · **can it be solved by common sense without the source**. If it can, ask about the boundary instead (when it does not hold, a choice unique to this source). Recompute every number in each explanation using the condition it names.
- Handing off: the screen belongs to the draw stage (stage 2 in SKILL.md). Have it shuffle the options and to hide the answer until the quiz-taker answers. In chat, ask one question and wait. Mark everything hidden until an answer with `data-locked` and set `data-unlocked` when it opens. No print rule may show locked content. Mark the model answer `data-locked="model"`. Give its button `data-unlocks="<id>"` for the model answer and `data-needs="<id of the answer box>"`, and open the model answer only when that box contains non-blank text. If you can run commands, run `python "${CLAUDE_SKILL_DIR}/scripts/check_quiz.py" <page.html>` and fix the page until it prints `RESULT: pass`. Otherwise, say in the reply that the check was not run.
- Mistakes: calling a score from right after reading "knowing it". 6 questions, tomorrow and a week, and `sure/guessed` are design choices, not measured values.
- Structure borrowed from: [Rust book quizzes](https://arxiv.org/abs/2401.01257) — why over whether it works, wrong options as misconceptions · [Quantum Country](https://quantum.country/qcvc) — come back later
