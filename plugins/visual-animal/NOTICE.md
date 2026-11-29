# Notice

This plugin holds three skills.

- `learn-visual-animal` combines two independently authored, MIT-licensed skills. Neither upstream author is affiliated with this plugin.
- `drawio-drill-updown` is the plugin owner's own skill. It has no upstream.
- `untangle-data` is the plugin owner's own skill. It has no upstream.

The plugin's own parts (the new `SKILL.md` and output files, the examples indexes, the checkers, `drawio-drill-updown` and `untangle-data`) are under the MIT licence in [LICENSE](LICENSE).

## Upstream sources of learn-visual-animal

| Upstream skill | Upstream | Commit used | Copyright | License text |
|---|---|---|---|---|
| `visualize` | https://github.com/careerhackeralex/visualize | `301077038e988088f720e8f6452c8c8e8cbea6f1` (2026-03-06) | © 2025 SangHyeon (Alex) Ahn | [licenses/LICENSE-visualize](licenses/LICENSE-visualize) |
| `into` | https://github.com/jha0313/skills_repo/tree/main/into | `635c845a45788e11ed9c78ef1e9d18d850bceeaa` (2026-11-25) | © 2026 jha0313 | [licenses/LICENSE-into](licenses/LICENSE-into) |

## Where each part went

All paths are under `skills/learn-visual-animal/`.

| File | From | Changes |
|---|---|---|
| `SKILL.md` | new | Written for this plugin. Stage 1 is an English translation of the `into` skill body; the "Which stages run", "Language" and "Stage 2" sections and the description are new. |
| `formats/`, `outputs/` | `into` | English translation of the Korean originals. `outputs/shorts.md` and `outputs/longform.md` add an English speech rate (words per second) next to the Korean syllable rate. `outputs/quiz.md` hands off to stage 2 instead of to a separate skill. |
| `ko/formats/`, `ko/outputs/` | `into` | The Korean originals, except `ko/outputs/textbook.md` (new, below). `ko/outputs/quiz.md` adds three lines on locked content, retries and the numbers in explanations. |
| `ko/UPSTREAM-SKILL.md` | `into` | The original Korean `SKILL.md`, renamed so it is not loaded as a skill. Kept for reference. |
| `render.md` | `visualize` | The body of the upstream `SKILL.md` with its frontmatter removed and a two-line header added. One fix: the "Chart.js Integration Safety Pattern" example had leftover lines after `onThemeChange` that left a `catch` with no `try`; those lines are removed so the example parses. The print checklist line excepts locked content. |
| `references/` | `visualize` | Unchanged, except: one line in `eval.md` that pointed at a file not included here; the number counter in `skeleton.md` and `animations.md` now keeps the decimals written in `data-count` instead of rounding to an integer; `skeleton.md` now opens with the `visualize` MIT notice as an HTML comment; its print block keeps content marked `data-locked` hidden until it is unlocked; `design-system.md` links `animations.md` by its own folder; `anthropic-skill-guide-notes.md` keeps the general rules and leaves out the upstream author's own to-do list. |
| `outputs/textbook.md`, `ko/outputs/textbook.md`, `scripts/check_textbook.py` | new | Written for this plugin: the textbook output shape, its Korean counterpart and the checker the shape runs. They have no upstream. |
| `scripts/check_quiz.py` | new | Written for this plugin: checks that a quiz page keeps its locked content hidden in print and that its model answer needs a response. It has no upstream. |

Also from `visualize`:

- `skills/learn-visual-animal/examples/upstream-visualize/`: 16 of the 17 sample pages from the upstream `examples/` folder (`quote-card.html` is left out because it attributes a quotation to the wrong person). `examples/INDEX.md` lists them with the upstream author's own self-ratings, separately from the owner's picks. One change: in four of them a made-up contact address is written as `name [at] domain` so the page carries no email-shaped string.

Pages the skill generates start from the `visualize` HTML skeleton, so the skeleton opens with the full `visualize` MIT notice as an HTML comment, and `SKILL.md` tells the agent to keep it in every generated file.

## drawio-drill-updown

Also published as a standalone skill. This copy holds its `SKILL.md`, `references/` and `scripts/`, with one change: the `description` in the `SKILL.md` header is now a YAML block scalar (`>-`). The original put it on one unquoted line containing `: `, which fails to parse, so the skill loaded with no name or description. The text of the description is unchanged. Two additions to the body: one paragraph in the Overview saying that script and reference paths resolve from the skill folder, and a "Good examples" section at the end pointing at the new `examples/INDEX.md`. Left out: `scripts/test_drawio_spec.py` and `scripts/baseline_fixture/`. The test suite stays with the standalone skill at `skills/drawio-drill-updown` in this repository, so it is collected once.

## Not included

- `visualize`: the upstream `eval/` and `docs/` folders, together about 45 MB, mostly screenshots from its evaluation rounds. Its automated check pipeline (`eval/pipeline/`, Node and Playwright) is not included yet: it writes its output next to its own script and needs a dependency install, so it needs a small change before it can ship inside a plugin.
- `into`: the upstream `README.md`. Its trigger-rate measurements were taken with the Korean description of a standalone skill and do not carry over to this combined one.
