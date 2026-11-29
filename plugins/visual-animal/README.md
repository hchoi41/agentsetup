# visual-animal

A plugin of skills for understanding things by seeing them.

| Skill | What it does |
|---|---|
| `learn-visual-animal` | Point it at something you want to understand. It explains it in the order people follow best and, when you ask for a visual, draws it as one HTML page. |
| `drawio-drill-updown` | Builds a draw.io (`.drawio`) diagram of how something works as a stack of sheets, one per abstraction level, and adds a more abstract or more detailed sheet on request. |
| `untangle-data` | Traces an Excel or SQL field back to its inputs and forward to everything that reads it. Shows both paths on one offline HTML page. |

## learn-visual-animal

Two stages, combined from two upstream skills:

| Stage | Decides | Came from |
|---|---|---|
| 1. Outline | **What to say, in what order.** One outline per kind of source: PR, repository, design doc, paper, concept, video, X/Threads post, community thread, single file, agent skill, curriculum, or anything else. | [`into`](https://github.com/jha0313/skills_repo/tree/main/into) |
| 2. Draw | **How it looks.** One self-contained HTML file: slide deck, dashboard, infographic, flowchart, timeline, and more. | [`visualize`](https://github.com/careerhackeralex/visualize) |

Point at a source and ask normally.

```text
Visualize this repo <path>
Make an HTML deck from this RFC, detailed <doc>
Explain this PR in ELI5 <link>
Make a quiz from this paper <file>
Create an HTML pitch deck for my AI startup
/visual-animal:learn-visual-animal paper brief <file>
```

| You ask for | You get |
|---|---|
| A visual of a source | Outline, then an HTML file |
| An explanation or summary of a source | Outline, written in the chat. No page is made unless you ask for one |
| A visual with no source (a deck about an idea, a dashboard from numbers) | An HTML file, no outline |

- **Depth** has three levels: `brief` (default), `detailed`, `in-depth`. Each level adds sections to the one before.
- **Output shapes** apply only when asked for: quiz, shorts script (about 55 seconds), longform script (about 10 minutes). These are script tables, not rendered video.
- **Language:** English is the default. The skill answers in the language you write in. For Korean requests it uses the original Korean outlines in `ko/`.
- **Network:** pages load fonts, PNG export and any chart or diagram library from a CDN, so a page that uses them needs a connection.

## drawio-drill-updown

```text
Draw a draw.io diagram of how our deploy pipeline works
This is too detailed, drill up to one overview sheet
Drill down into the "validate" box
```

It needs Python to compile sheet specs, and the draw.io desktop app only if you want image exports. See `skills/drawio-drill-updown/SKILL.md`.

## untangle-data

```text
Where does the revenue chart in forecast.xlsx get its numbers?
What breaks if I rename orders.net_amount in the .sql files under queries/?
```

This version reads definitions from Excel workbooks (`.xlsx`, `.xlsm`) and SQL files (`.sql`). It needs Python 3.10 or later and no other install.

## Install

```bash
claude plugin marketplace add hchoi41/agentsetup
claude plugin install visual-animal@agentsetup
```

Or try it for one session without installing, from a clone of the repo:

```bash
claude --plugin-dir plugins/visual-animal
```

If you already have a standalone `visualize`, `into` or `drawio-drill-updown` skill installed, it will compete with the copy in this plugin for the same requests. Disable one.

## Layout

```text
.claude-plugin/plugin.json                 manifest
skills/learn-visual-animal/SKILL.md        the two stages, English
skills/learn-visual-animal/formats/        stage 1: 12 outlines, one per kind of source
skills/learn-visual-animal/outputs/        stage 1: quiz, shorts, longform
skills/learn-visual-animal/ko/             stage 1: upstream Korean originals
skills/learn-visual-animal/render.md       stage 2: the upstream visualize instructions
skills/learn-visual-animal/references/     stage 2: design system, HTML skeleton, patterns
skills/learn-visual-animal/examples/       your good examples (INDEX.md) + 16 upstream sample pages
skills/drawio-drill-updown/                SKILL.md, references/, scripts/
skills/drawio-drill-updown/examples/       your good diagrams (INDEX.md)
skills/untangle-data/                      SKILL.md, scripts/untangle.py
LICENSE                                    MIT licence for the plugin's own parts
licenses/                                  both upstream MIT licenses
NOTICE.md                                  sources, commits used, and what was changed
```

## What has been tested

- Test sessions of Claude Code with this plugin loaded, scored by scripts and by graders:
  - `learn-visual-animal` is called for a briefing page from a pasted note, a flowchart page, a chat explanation and a Korean quiz page, and is not called for a short question or a PowerPoint request.
  - Textbook pages in Korean and English, a Korean quiz page, `drawio-drill-updown` building a diagram and adding a sheet, and `untangle-data` tracing a workbook chart, a SQL rename and a request with no file.
- Checkers that ship with the skills: `check_textbook.py` checks a textbook outline and its page, `check_quiz.py` checks that a quiz page keeps its locked parts hidden (in print too) and that the model answer needs a response, and `untangle.py` has its own test suite. These test suites are kept outside the plugin and pass.

## Not verified

- On this version, only the trigger cases, one Korean quiz page, one Korean textbook page and one workbook trace were run again. The English quiz and textbook instructions, the briefing page's content, the longer textbook page, the SQL rename case and the draw.io cases were last run on an earlier version.
- In the chat-explanation case a grader judged one run of three as not meeting its expectation.
- The checkers read the HTML and CSS; they do not run the page. Of the narrow-screen layout they check only that the side Contents stays in view.
- A page or answer can still state a rule its source does not give, or drop a condition. Check names, numbers and conditions against the source before relying on them.
- An exploratory-data skill is not included in this version.

## License

MIT. The plugin's own parts are under [LICENSE](LICENSE); the two upstream skills behind `learn-visual-animal` keep their own MIT notices, listed in [NOTICE.md](NOTICE.md).
