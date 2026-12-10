---
name: theme
description: "Invoked by the user only as /rule-of-thumb-model:theme <workbook> [--style NAME] [--use NAME] [--total-fill row|col|both|off | --no-total-fill] [--total-fill-color PRESET]. Rule-of-thumb-model command: apply the style dictionary to an existing workbook without changing any formula or value, except the two cover texts that name the style; also sets, keeps or removes the total fill of a built model."
disable-model-invocation: true
argument-hint: "<workbook> [--style NAME] [--use NAME] [--total-fill row|col|both|off | --no-total-fill] [--total-fill-color PRESET]"
---

# theme: apply the style dictionary to an existing workbook (P6)

## Names

- `SKILL_DIR`: two folders above this skill's base directory, then `skills/rule-of-thumb-model` (Claude Code prints
  "Base directory for this skill: ..." when it loads a skill; write the path with forward slashes under Git Bash).
- `ROTM`: `python -P -X utf8 -B "<SKILL_DIR>/scripts/rotm.py"` (never `-I`: openpyxl may live in the user
  site-packages, which `-I` hides).
- `MODEL`: the model folder (it holds `rotm_model.json`).

## Read first

The main skill `<SKILL_DIR>/SKILL.md`: the procedure P1 to P7, the hooks and the common mistakes apply to this
command too. Then `<SKILL_DIR>/references/style-dictionary.md` (sections 5 to 7: how a foreign workbook is read and what theme never changes).

## Steps

1. A workbook built by `rotm.py build` is restyled to another look with `--style`: `ROTM theme <workbook>
   --in-place --style NAME` (or change the specification's style and rebuild). Without `--style`, theme applies
   the look the manifest records (none: the default look), so a plain `ROTM theme <workbook> --in-place` brings a
   model built before 0.12.0 to the 0.12.0 look (grey italic check cells) and keeps its style; it is also the
   command for workbooks the plugin did not build.
2. See what would change: `ROTM theme <workbook> --style NAME --dry-run` (without `--style`, theme uses the
   style the manifest records).
3. Apply: `ROTM theme <workbook> --style NAME --strict`. It writes `<stem>_theme.xlsx` next to the workbook; the original is not
   changed (`--in-place` replaces it after keeping `<stem>.bak_<time>.xlsx`).
   - Default: font name, size, colour, bold, italic and fill. Also `--number-formats`, `--borders`, `--views`
     (gridlines and zoom), `--align`.
   - `--number-formats` on a workbook with a manifest gives each raw cell the number format recorded for its
     column in the raw sheet's manifest entry (`formats`, written by build), or the column type's default when
     none is recorded; the audit's `S-NUMFMT` expects the same. Without a manifest, raw cells keep their format.
   - A style, a whole look by one name (v11): `--style bw` (or `maximus`, the default look; `candy`; `cfi`; `mckinsey`;
     `365career`; the other names `suit-and-tie`, `barebone`, `black-and-white`, `BW`, `365careers` work too). An unknown name is refused
     with the nearest name when one is close enough (difflib ratio 0.6 or more; the refusal also lists every style) and nothing is written. Without `--style`, theme uses the style the workbook's
     manifest records, else none. A style also writes every border and number format that any style may set
     (for `bw`: the box around inputs, the rule under column headers and the check formats without `[Red]`),
     with its own values or the base values it keeps, without `--borders` or `--number-formats`; so restyling a
     `bw` build as `maximus` removes the boxes. On a built workbook theme with a style also restyles the cells build styled but left empty (the cover legend's blank header and unit cells), with the cell type the manifest records. When it cannot write them all (a check cell that holds a number
     other than 0 or 1, or, in a workbook the plugin did not build, a check formula with no saved value that does
     not have the form of a 0/1 flag) theme refuses, says which, and writes nothing. A formula with no saved value
     that starts with IF, AND, OR, NOT, N or -- and holds no text is taken as a 0/1 flag without its value being
     seen (as in 0.10.2), so it gets the check format. theme also gives the plugin's named styles ("rotm input", ...)
     the definition a fresh build with the style gives them, and sets the two cover texts that name the style
     (the legend heading and the Dictionary line), the only values it changes. After writing it reads the
     result again, empty typed cells and named styles included; when anything still differs it refuses
     (`T-STYLE-INCOMPLETE`) and writes nothing. The manifest names the style, also when no cell needed a
     change. With no style named and none recorded in the manifest, theme keeps the rules of 0.10.2, with two exceptions of 0.12.0: it leaves the plugin's named styles as they are (a definition that differs from the dictionary is the warning `T-NAMED-STYLES-DIFFER`; name the style to rewrite them), except 'rotm check' and 'rotm alert' as 0.11.0 shipped them, which it migrates; it writes nothing in place when no cell needs a change (`-o` gets a copy of the original), and writes the manifest only with a restyled workbook, except when a total-fill flag is given, which is always recorded. A style is a whole look chosen by one name; a named override (`--use NAME`) changes one thing on top of it, for example `rotm.py theme <workbook> --style bw --use links_green` (theme and audit take `--use`; build has no `--use` and takes named overrides from the model's `style_overrides.json`). `candy` is the look of the owner's reference workbook, read from his photos (four of its five colours are the project manager's estimates from the photos; the white of the section titles is as the photos show), with section titles in white bold text on a navy band across the sheet; any style that gives the cell type `heading` a fill draws every heading row as a band from column B to the band end of its sheet (the end of the widest column-header run, or further where a heading text that is not merged reaches further; today only `candy` does); `cfi` is measured from CFI's own workbooks and read in CFI's modelling guide, with two values the plugin chose between two measured candidates (the header rule and the title fill); `mckinsey` follows the colour words of McKinsey's own model guide and the text and rule colours of McKinsey's public report exhibits (no McKinsey workbook was measured; the shades of its yellow input fill and blue link fill and its thin grey 808080 header rule are the plugin's); `365career` is measured from the workbooks of one 365careers course, and its blue input mark comes from one model of that course. The plugin is not affiliated with CFI, McKinsey or 365careers. (`<SKILL_DIR>/references/style-dictionary.md`, section 3a). To a look with a heading fill, theme adds the band cells a fresh build has and records them in the manifest (`T-BAND`); on a workbook without a manifest it gives headings no fill and dark text instead and warns `T-BAND-NONE`. After writing, theme checks the band with the function audit's `S-BAND` uses (a band it could not complete is `T-RESIDUAL` and, with a style, `T-STYLE-INCOMPLETE`), and its follow-up audit command includes `S-BAND`. Limit: openpyxl drops the format of the covered cells of a merged range, so a merged heading that is unmerged by hand shows its covered cells without the fill, and neither theme's check nor `S-BAND` sees it (both read the merged range the manifest records).
   - Check cells (v12): on every workbook it styles, theme gives the check and alert cells (the Result cells of
     checks and alerts) the light grey italic of 0.12.0, in every style; the master check keeps its look (bold, not grey; FAIL in red, in `bw` bold black). With no
     style named and none recorded in the manifest, the named styles 'rotm check' and 'rotm alert' as 0.11.0
     shipped them (black, not italic) get the 0.12.0 definition too (`T-NAMED-STYLES`); a definition changed in any
     other way (another colour, an underline, a strike, a superscript or subscript) is kept with
     `T-NAMED-STYLES-DIFFER`. With a style named or recorded, theme rewrites every plugin named style that differs
     from a fresh build, as in 0.11.0.
   - Total fill (v12, a layout option of built models): `--total-fill row|col|both|off`, `--no-total-fill` (the
     same as `--total-fill off`) and `--total-fill-color grey|blue|green|sand|rose`. row: the total row at the
     bottom of each block; col: the total column at the right; both: both. The colour applies only when the mode is row, col or both; named alone, with the mode off, it fills nothing and is only recorded, and a later mode uses it. Only the total row and total column of
     grid and measures blocks are filled. With none of these flags theme keeps what the manifest records, in the
     colour of the look applied (the recorded preset, else that look's built-in colour). With one of them theme
     sets the fill and, when the workbook has a manifest, records it there, also when no cell changes. It reports
     the result as the info line `T-TOTAL-FILL` (mode, colour, cells). A request for row, col or both on a workbook
     without a manifest gives `T-TOTAL-FILL-NONE` (a warning, so exit 1 under `--strict`), fills nothing and
     records nothing; off or a preset alone on such a workbook gives no total-fill line. On a workbook that must go
     through Excel (`T-FRAGILE`), theme without Excel writes and records nothing, a total-fill option included
     (exit 3); run it on a machine with Excel. theme keeps a recorded preset until another is named; to return to the
     style's built-in colour, rebuild without a preset (`ROTM build MODEL --force --total-fill <mode>`, with
     `layout.total_fill_color` removed from the specification if it is set there). A total fill set with theme
     lasts until the next rebuild, which reads only the specification and its flags; to keep it, put
     `layout.total_fill` (and `total_fill_color`) in the specification. Examples:
     `ROTM theme <workbook> --total-fill both --total-fill-color sand` and `ROTM theme <workbook> --no-total-fill`.
   - Without Excel: theme writes the restyled workbook through openpyxl, which keeps no saved formula values; they
     come back when Excel opens and saves the file (in place, a `.bak` copy of the original is kept). Where saved
     values matter, restyle on a machine with Excel, or rebuild and run check there.
   - A named override: `--use input_blue_font` (or `input_blue_on_fill`, `links_green`, `fast_import_export`,
     `unit_unfilled`, `total_grey_rule`); a project file: `--dictionary style_overrides.json`.
   - Raw sheets the classifier misses: `--raw-sheets S1,S2`.
   - Merged cells, also on a build with merged headings: theme never merges or unmerges, and no option
     (`--align` included) changes the alignment of a merged range. It may restyle the first cell of a merged
     range (font, fill, border, number format) like any other cell.
4. theme compares before and after by code and keeps queries, tables, charts, names and conditional formats. A
   workbook with parts openpyxl would drop is edited through Excel; without Excel it is refused (exit 3,
   `T-FRAGILE`) and nothing is written. Formatted text inside a cell (rich text, in shared or inline strings) is
   such a part; theme gives each such cell one font (`T-RICHTEXT`), an intended change. The comparison rule is the same in theme, compat and split:
   - formulas and typed values: exactly;
   - calculated values (after both files are recalculated in Excel, when Excel is available): within a relative
     tolerance, `--calc-tolerance` (default 1e-9; `--calc-tolerance 0` compares them exactly);
   - a cell that holds RAND, RANDBETWEEN, RANDARRAY, NOW, TODAY, OFFSET, INDIRECT, CELL or INFO, or depends on such
     a cell: its formula is compared, its value is left out;
   - the report states the result in one sentence, for example `compared 2,734 cells: formulas and typed values
     exactly, calculated values within a relative tolerance of 1e-09; 12 cells left out of the value comparison
     because they hold a volatile function or depend on one (first: DA-DATA!B10)`.
5. Run the follow-up audit that theme prints as the last note of its report (`follow-up audit: ...`):
   `ROTM audit <stem>_theme.xlsx --strict --rules S-FONT,S-SIZE,S-FILL,S-FONTCOLOR,S-BOLD` with the same `--use` and `--dictionary` as step 3
   (and the same `--style`, v11; for a style that sets number formats the command also runs `S-NUMFMT`) (and `--raw-sheets` when step 3 gave it), for example
   `ROTM audit <stem>_theme.xlsx --strict --rules S-FONT,S-SIZE,S-FILL,S-FONTCOLOR,S-BOLD --use input_blue_font`.
   It should report nothing. Without the named override the audit compares the cells with the plugin dictionary and
   reports, for example, a blue input font as `S-FONTCOLOR`.

## Exit codes

| Code | Meaning | What to do |
| --- | --- | --- |
| 0 | done; with `--strict`, no warning either | continue |
| 1 | findings: an error, or with `--strict` any warning | fix each finding: every line names the sheet, the cell and the fix |
| 2 | refused: bad input, nothing written | change what the message names |
| 3 | not available or not verified (for example Excel is missing) | say "not recalculated" (or "not rendered") in the report |
| 4 | internal error: one line; the traceback is in the state folder's `last_error.txt` | report it to the user; do not work around it by editing files |
| 5 | Excel busy: another job holds the Excel lock | wait and run again |

## What to tell the user

- The output path, and how many cells changed per attribute (`T-STYLE`).
- Whether values and formulas were compared after recalculation in Excel (`verified.recalculated`) or without it,
  and the comparison sentence (cells compared, the tolerance, the cells left out as volatile and the first one).
- What theme leaves alone and says so: conditional formats (`T-CF`), table styles (`T-TABLESTYLE`).
- With `T-FRAGILE`: nothing was written; Excel is needed.
