# Good examples — learn-visual-animal

Explanations and pages the owner judged good. The skill reads this index before it writes and opens at most one file from it.

Two kinds of example fit here, matching the skill's two stages:

- **Outline examples** (stage 1): a filled outline written in chat, saved as `.md`.
- **Page examples** (stage 2): a finished `.html` page.

## How to add an example

1. Copy the file into this folder: the `.html` page, or the chat answer saved as `.md`.
2. Name it `<format>_<topic>_<depth>.<ext>`, lowercase with hyphens inside the topic. `<format>` is one of the names in `formats/` (`pr`, `codebase`, `design-doc`, `paper`, `concept`, `video`, `social-post`, `community-post`, `local-file`, `skill`, `curriculum`, `general`), or `freeform` for a page drawn with no source. Example: `paper_attention-is-all-you-need_brief.html`.
3. Add one row to the table below. The "Why it is good" cell matters most: say what to imitate, in a few concrete words.

Do not put anything confidential here. This folder ships with the plugin.

## Index

| File | Format | Depth | Kind | Source it explains | Why it is good |
|---|---|---|---|---|---|
| _(none yet)_ | | | | | |

Example of a filled row:

```text
| paper_attention-is-all-you-need_brief.html | paper | brief | page | arXiv 1706.03762 | One result drawn large with its baseline; limits stated in plain words; nothing beyond the five brief sections |
```

## Upstream samples (not the owner's picks)

These 16 pages shipped with the upstream `visualize` plugin. The rating and note are its author's own
self-assessment, not the owner's judgment. They are all `freeform` pages drawn with no source, and they
predate the stage 2 rules in `SKILL.md`. Use one only for a request with no source, to see what a finished
page of that type looks like. A row in the owner's index above always comes first.

| File | Type | Upstream self-rating | Upstream note |
|---|---|---|---|
| upstream-visualize/ai-timeline.html | timeline | 8.5/10 | 15 milestones from 1950–2025, alternating left/right layout |
| upstream-visualize/carousel-infographic.html | carousel | not rated | no note upstream |
| upstream-visualize/carousel-korean.html | carousel | not rated | no note upstream |
| upstream-visualize/carousel-threads.html | carousel | not rated | no note upstream |
| upstream-visualize/cheatsheet-claude-code.html | cheat sheet | not rated | no note upstream |
| upstream-visualize/cheatsheet-git.html | cheat sheet | not rated | no note upstream |
| upstream-visualize/claude-code-poster-1x1.html | poster | not rated | no note upstream |
| upstream-visualize/comparison-infographic.html | infographic | 8.5/10 | Long-scroll format with big stats, pros/cons columns, charts, icon cards |
| upstream-visualize/event-poster.html | poster | not rated | no note upstream |
| upstream-visualize/neuralchef-pitch.html | slide deck | not rated | no note upstream |
| upstream-visualize/process-guide.html | process guide | not rated | no note upstream |
| upstream-visualize/saas-dashboard.html | dashboard | 9/10 | 6 KPIs with color-coded left borders and trend indicators |
| upstream-visualize/slide-deck-demo.html | slide deck | not rated | no note upstream |
| upstream-visualize/startup-pitch-deck.html | slide deck | 9/10 | 10-slide deck with keyboard/swipe navigation, smooth transitions |
| upstream-visualize/status-report.html | report | not rated | no note upstream |
| upstream-visualize/system-architecture.html | diagram | 8/10 | Mermaid.js diagram: Clients → API Gateway → 4 Services → Data Layer → External APIs |

## How the skill uses this folder

- It reads only this index first. It opens one example file, and only when that example has the same format and the same kind as the request: an outline example for a chat answer, a page example for a visual. A `freeform` example is used only for requests with no source. HTML pages are large, so it never opens more than one.
- It imitates the qualities named in "Why it is good": how full a section is, how the one diagram is drawn, how plainly limits are stated. It never copies an example's sentences, numbers or facts; those belong to a different source.
- The skill's own rules in `SKILL.md`, the format file and `render.md` still decide. Where an example disagrees with them, the rules win, and the skill says so.
- An empty index changes nothing; the skill works as before.
