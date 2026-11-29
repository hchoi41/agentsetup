---
name: untangle-data
description: "Trace a field from its sources to its uses in Excel workbooks and SQL files. Use for 'what is this built from', 'where does this number come from', 'trace this field', 'lineage', 'precedents and dependents', 'what breaks if I rename or remove it', 'which columns are unused', '이 숫자 어디서 와', '무엇으로 만들어졌어', '출처 추적', '이름 바꾸면 뭐가 깨져'. Not for charting the data itself, explaining a document, Google Sheets, Power BI files, running queries or reading rows."
---

# Trace a field from either end

A spreadsheet's precedents and dependents arrows show one step on one sheet at a time. This skill follows the chain from a figure back to its inputs, or from an input forward to the fields and outputs that read it.

## What it reads

| Source | Definitions the script reads |
|---|---|
| Excel (`.xlsx`, `.xlsm`) | The workbook's own XML for formulas, defined names, table columns, chart series and categories, and pivot sources. It looks at cell values only to find header labels and tell constants from formulas. |
| SQL (`.sql`) | Query text for source tables and columns, expressions, common table expressions, subqueries, views and final query columns. SQL files in one scan form a set. A view defined in one file can be traced to its use in another. |

The script reads definitions only. It never starts Excel, connects to a database, runs a query or reads data rows. It needs Python 3.10 or later and uses only the standard library. It works offline.

If asked about Google Sheets or Power BI files, say this version reads only Excel workbooks and SQL files. For a request to explain a document, use `learn-visual-animal`. Charting the data itself is outside this skill's scope. It makes no fixes or renames. Run only the bundled script.

## Start with the file

If the request names no file, ask in one line, “Which Excel workbook or saved `.sql` files should I trace?” Wait for a file before scanning or tracing.

If the request names a file but no field, scan it first. List the outputs by name and ask which to trace. Outputs are charts, pivot tables and columns of a final `SELECT` whose result is not stored. If the request plainly identifies one, say which you picked and continue. If there are no outputs, offer the field names from the scan.

## 1. Scan the definitions

Put the results in `untangle_<YYYYMMDD>/`, using today's date. For a file, put the folder beside it. For a scanned folder, put the results inside it. Replace angle-bracket placeholders with actual paths or names. Pass each as one literal argument, quoting it as needed. Run each command in its own call, with the full script path shown.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/untangle.py" scan <file or folder> --out <folder>
```

A folder scan includes supported files in its subfolders and skips `~$` lock files. The script writes `lineage.json` in the output folder, replacing an existing copy. Each link points from the field being read to the item that reads it.

Read the files, outputs, unused lists and gaps printed above the last line. The last line gives the counts and the full path to use in the next command.

```text
UNTANGLE scan: nodes=<n> links=<m> unused=<u> gaps=<g> out=<full path of lineage.json>
```

Exit 0 means the graph was written, even if it has gaps. Exit 2 means nothing could be read. The last line is `UNTANGLE scan: error <reason>`. Give that reason and stop.

## 2. Trace the field

```bash
python "${CLAUDE_SKILL_DIR}/scripts/untangle.py" trace <lineage.json> --field <name> --direction both
```

An exact node id works, as does a case-insensitive label. A workbook cell such as `'Sales Data'!B7` selects the block containing it. For SQL, use `table.column` or `view.column`. A bare column name works when it has one match.

`both` is the default. Read the upstream tree back to the inputs and the downstream tree forward to every reader. Each entry gives its kind and location. `(see above)` points to an entry already shown in that tree.

| Exit | Last line | What to do |
|---|---|---|
| 0 | `UNTANGLE trace: field=<id> up=<u> down=<d> gaps=<g>` | Use the resolved id for the page. The two direction counts exclude the field itself. The gap count covers only gaps that touch this trace. Read the separate count of gaps elsewhere. |
| 3 | `UNTANGLE trace: not found field=<name>` | Offer the closest names printed by the script, up to five. Wait for the choice. |
| 4 | `UNTANGLE trace: ambiguous field=<name> candidates=<k>` | Show the candidate ids and ask which one the user means. Trace the chosen id. |

## 3. Write the page

```bash
python "${CLAUDE_SKILL_DIR}/scripts/untangle.py" page <lineage.json> --out <page.html> --focus <id>
```

Use `lineage.html` in the same output folder. On exit 0, take the full page path from the last line.

```text
UNTANGLE page: nodes=<n> links=<m> focus=<id or none> out=<full path of page.html>
```

Exit 3 means the focus was not found. Resolve it with `trace` and use the returned id.

The self-contained page shows sources on the left and outputs on the right. Search for a box or select it to highlight its upstream and downstream paths and fade the rest. The same path appears as a text tree. Give the user the full page path and leave opening it to them.

## How workbook cells become nodes

Cells inside a table's data range belong to their table column. Elsewhere, adjacent formulas form a block down a column when their references match relative to each formula's own cell (R1C1 form). If there is no vertical match, the same rule applies across the row. Shared formulas count as one block.

A run of constants in a column forms an input block if it contains a number or if a formula, defined name, table formula, chart or pivot reads any cell in the run. A run of text that nothing reads is a label. A range reference links to every block, table column or defined name it overlaps.

## Answer in chat

Start with the field's name and location. Keep the reply short and use the names from the file.

1. Under “Built from”, give a short list of paths back to the sources and inputs. Keep intermediate names in order so the reader can follow each step.
2. Under “Used by”, list the downstream fields and outputs. These are the known places a rename or removal could break. If the tree is empty, say “No reader found in the scanned files.” Say only what the scan shows, never “breaks nothing”, and for `CREATE TABLE ... AS` say the table keeps its stored rows and only its rebuild fails.
3. Include unused nodes that matter to the question. The script marks an item `unused` when it is not an output and nothing in the scanned set reads it. A view or table may have readers outside that set. Keep unread sources and inputs separate from unread formulas. A formula nothing reads is often the figure someone looks at directly.
4. Give the page's full path.
5. End every lineage answer with the gaps. Name each gap that touches the trace, where it occurs and what could not be followed. Identify gaps elsewhere in the scan separately, using the scan summary. When there are gaps, describe only the paths the script could establish. When the scan found none, end with the exact line `No gaps found in what was read`.
