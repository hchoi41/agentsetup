# Style dictionary

- The file: `references/style_dictionary.json`. The scripts read it; this page explains it.
- Every cell of a model gets its look from one entry of this file, chosen by the cell's type (spec 2.2 P6). No cell is styled by hand.
- `rotm.py build` writes the look into every cell it makes. `rotm.py theme` writes it into a workbook made some other way. `rotm.py audit` compares the font name, size, font colour, bold, fill and number format of each cell with it; borders and alignment are not audited (section 5).
- Every value in the file carries a `source`. Section 10 lists every value with its source; it is generated from the JSON file, so the two cannot differ (a test checks this).
- A project changes the look with its own file `<model>/style_overrides.json` (section 4). Nobody edits `style_dictionary.json` for one project.
- A style is a whole look chosen by one name (section 3a): `maximus` (the default look), `bw`, `candy`, `cfi`, `mckinsey` or `365career`. Arial and the sizes 8 and 9 are the same in every style.
- v12 (0.12.0): the check cells are light grey italics in every style, and the layout option total fill colours the cells of totals in a mild fill (section 3b).

## 1. Max's fixed points

Max's words (spec Part 1, section 1.2), quoted:

> i usually prefer using Arial 8 or Arial 9 (fontsize)
> - 8 is for wheen there's lots of data (lots of data meaning a brick wall of data then 8)
> - there are some white spaces then 9
>
> i like minimal color usages, and i usually use light shade gray for the column headers and slightly less shade gray for row headers.

What the dictionary takes from them:

- Font: Arial in every cell type.
- Size: 8 on sheets that are a brick wall of data (raw, helpers, calc); 9 on sheets with white space (cover, inputs, output, checks, notes). A specification can set 8 or 9 for one sheet; any other size is refused.
- Sheet titles are 9 on every sheet, also on a size-8 sheet.
- Column headers: fill D9D9D9 (light grey).
- Row headers: fill F2F2F2, a lighter grey than the column headers.
- Minimal colour: the default palette has 8 colours: 000000 text, D9D9D9 and F2F2F2 header greys, FFF2CC input fill, 595959 note text, 808080 header rule, 767676 check and alert text (since 0.12.0), FF0000 for a failing check (FAIL) or a raised alert (ALERT) only.
- The two hex values of the greys are the plugin's choice within Max's description (research synthesis v2, decision D18). Max named no hex value.

These are fixed points. They are not claims to check against the research.

## 2. How to read the sources

- A `source` starts with a key of the `sources` table (section 10): `MAX`, `SYNTHESIS`, `SURVEY`, `R2`, `FAST`, `ICAEW`, `BOOKS`, `GUIDES`, `PLATFORMS`, `PLUGIN`.
- `SYNTHESIS D8` names a decision of the research synthesis v2. D8 is the style dictionary, D9 number formats, D13 sheet view, D16 input marking, D17 link colour, D18 greys, density and the unit band.
- `check #11`, `check C2.2`, `check L-50`, `check B-17` name one item of the item-by-item claim checks in `research/verify/*_check_v1.json`. Those items were read again in the primary source and confirmed.
- `partly` after a check id: the check confirmed the figures but not the whole claim.
- `not re-checked`: the claim is in a research report but is not among the checked items. It is not confirmed. It is used only where no confirmed claim says otherwise, and the value is a default that can be overridden.
- `PLUGIN`: the plugin's own choice. Where it matters to Max it is listed in section 3.
- FAST Standard 02c rule numbers are cited from the platforms research (FAST Standard Organisation, licensed CC BY 4.0).
- The ICAEW Financial Modelling Code is cited in the plugin's own words, not quoted.

## 3. Choices for Max

Where the research shows two conventions, the dictionary uses one by default and keeps the other as a named override. Neither is described as wrong. Max picks.

| Question | Default (and its source) | Alternative, one switch (and its source) |
| --- | --- | --- |
| How inputs are marked | black text on fill FFF2CC: the plugin author's own files mark inputs on a light yellow or amber fill ("Blue font on amber fill", a surveyed variance-report template, sheet Cover, cell B7; "파란 숫자와 옅은 노란색 셀", GUIDES C-4); ICAEW asks for a fill or border, not font colour alone (check C2.2); design D7 | `input_blue_font`: blue 0000FF text, no fill. This is the synthesis's recommended default (SYNTHESIS D16 option A: one colour, fewest colours); Kaplan 0000FF on 86.4% of 2,374 typed numbers (check #7); CFI 3271D2 or 0000FF on 87.2% of 9,063 (check #8); CFI p.83 (check L-50) |
| How inputs are marked (second alternative) | as above | `input_blue_on_fill`: blue 0000FF text that keeps the input fill of the style in use (FFF2CC in the default look, so blue on yellow there; with `cfi` or `365career`, which have no input fill, blue with no fill), the look Max's own legend describes (GUIDES C-1, C-4); IFM p209 and FMD p51 (check SecB rows); Wall Street Prep (check C3.2) |
| Colour of references to other sheets | black, as calculations: 75.8% of 86,899 pure links are black (check #11); SYNTHESIS D17 | `links_green`: green 008000, as in Max's own legend ("Green font" = cross-sheet link, GUIDES C-1) and his prior work (38.9% of 522 links, check #12); CFI (check L-50) |
| FAST colours for imports and exports | not used: blue would collide with `input_blue_font`, red marks failing checks (SYNTHESIS D17) | `fast_import_export`: importing cells blue 0000FF (FAST 1.01-06, check C1.9). In a built model it colours the importing cells only: build gives no cell the export type, so the cells they read stay black. Exports turn red FF0000 only when theme styles a workbook with no manifest (section 6, formulas) |
| Grey on the unit column | F2F2F2, the row-header grey, so the row band is continuous (design 10.2) | `unit_unfilled`: no fill; Max named grey for column and row headers only (SYNTHESIS D18) |
| Colour of the top rule on totals | black 000000 (design 10.2); top border preferred so rows can be inserted above (GUIDES L-68, not re-checked) | `total_grey_rule`: grey 808080 (SYNTHESIS D8) |
| The two grey hex values | D9D9D9 and F2F2F2 (SYNTHESIS D18: both the survey and researcher 2 propose D9D9D9; F2F2F2 is the lighter of the survey's F2F2F2 and researcher 2's EEEEEE) | any other greys, through `style_overrides.json` (section 4) |
| When a sheet the plugin did not build counts as dense | its used block holds at least 500 cells, filled or empty, and at least 60% of them are filled (SYNTHESIS D18, builder default) | `rules.dense_fill_ratio`, `rules.dense_min_cells` in `style_overrides.json` |

Related rule values in the same file (they are explained in the main SKILL.md): `depth_limit` 2 (Max, spec 1.2); `length_limit` 100 characters (the plugin's own number); `allowed_literals` 0 and 1; `check_tolerance` 0.001 in the unit of the checked values; `helper_spare_rows` 0 rows; `formula_key_check_max_rows` 5,000 rows; `sparse_sheet_cells` 100 populated cells (build's information note I-SPARSE-SHEET for a calculation sheet that takes size 8 from its role; build does not change the size).

## 3a. Styles: a whole look by one name (v11)

The owner's note of 2026-12-05 (not shipped with the plugin) names five looks and their other names; his instruction of 2026-12-06 adds a sixth, `365career`, and asks for `cfi` and `mckinsey` to be reworked from what can be found on the web and on his PC. A style is a whole look chosen by one name; a named override (`--use NAME`) changes one thing on top of it, for example `rotm.py theme <workbook> --style bw --use links_green` (theme and audit take `--use`; build has no `--use` and takes named overrides from the model's `style_overrides.json`). Each is a style in the dictionary's `styles` part; section 10 lists every value each style changes, with its source.

| Style | Also called | What it looks like |
| --- | --- | --- |
| `maximus` | `suit-and-tie` | The default look, unchanged (sections 1 to 3). Naming it changes no cell format; the cover's legend heading, its Dictionary line and the manifest name it. |
| `bw` | `barebone`, `black-and-white`, `BW` | No fill, except the total fill when that option is on (section 3b), and every font colour black except the check and alert cells, which are grey 767676 italic since 0.12.0. Column headers bold with a thin black rule under them. Inputs in a thin black box. Notes in italic black. A failing check shows FAIL or ALERT in bold black, with no `[Red]` in the number format. The check cells are bold also when they show OK: a conditional format that makes only FAIL bold would be a rule the audit reports (S-CF). |
| `candy` | none | The look of the owner's reference workbook, read from his eight photos of 2026-12-06 (not shipped with the plugin): typed values (inputs) in blue 4472C4 on a pale yellow fill FFFFCC, each in a thin box; references to other sheets (cells of type import) in green 008000; column headers plain (not bold, no fill) with a thin rule above and below; no fill on row labels and units; totals as the base look; section titles (cells of type heading) in white bold text FFFFFF on a navy band 1F3864 across the sheet (the band rule below). Four of the five colours are the project manager's estimates from the photos (source `PM`; the white of the section titles is as the photos show), and all five sit in one block, `colors.candy_*`, for the owner to replace. |
| `cfi` | none | Measured from 253 workbooks of CFI's template library and 21 CFI course workbook families on the owner's PC, and read in CFI's Financial Modeling Guidelines and three CFI web pages: typed numbers in blue 3271D2 with no fill; titles in that blue on a light-blue fill D9E5F7; column headers with no fill and a medium blue rule under them; row labels and units with no fill; totals not bold, with a hairline above; notes in black. Formulas, links (also to other sheets) and headings keep the base look, which already has the measured value. Checks keep the base look because their measurement was weak (italic in 71.6% of check cells, found by a weak detector), not because the base is the measured value. The plugin's choices where the evidence gives two candidates (source `PM`): the medium blue header rule (the other: the base thin grey rule) and the title fill D9E5F7 (the other: BDD1F1). Green links to other sheets stay available as `--use links_green`. |
| `mckinsey` | none | Follows the colour words of McKinsey's own model guide (the user guide of the DCF model sold with the book Valuation: "yellow for inputs, blue for links, and white for calculations") and the text and rule colours measured in the exhibits of 14 McKinsey report PDFs. No McKinsey workbook was found or measured. Inputs on the base pale yellow fill FFF2CC; links (cells of type link or import: references on the same sheet and to other sheets) on a light-blue fill DDEBF7; black text with footnotes in grey 656565; no fill on column headers, row labels and units; the base thin grey rule under column headers. The shades of yellow and blue are the plugin's, not McKinsey's; the blue link fill is for Max to confirm (source `PM`). |
| `365career` | `365careers` | Measured from the course workbooks of one Udemy course by 365careers ("Beginner to Pro in Excel: Financial Modeling and Valuation"; six finished models and 187 lecture workbook families) and the course's own PDFs: titles, headings and column headers in navy 002060, a medium navy rule under column headers, no fill on inputs, column headers, row labels and units, notes in black. Inputs in blue 0000FF: most of the course's models do not mark inputs, and the style takes the course's one explicit input mark (the LBO model's cell style "Hard input"); a PM decision, for Max to confirm. |

- `candy` is the look of the owner's reference workbook, read from his photos (four of its five colours are the project manager's estimates from the photos; the white of the section titles is as the photos show); `cfi` is measured from CFI's own workbooks and read in CFI's modelling guide, with two values the plugin chose between two measured candidates (the header rule and the title fill); `mckinsey` follows the colour words of McKinsey's own model guide and the text and rule colours of McKinsey's public report exhibits (no McKinsey workbook was measured; the shades of its yellow input fill and blue link fill and its thin grey 808080 header rule are the plugin's); `365career` is measured from the workbooks of one 365careers course, and its blue input mark comes from one model of that course. The plugin is not affiliated with CFI, McKinsey or 365careers. None of them made or approved these styles.
- What each real look has and a style cannot hold (a style changes colours, fills, borders, bold and italic only): `cfi`: the font Open Sans at size 10; a navy band row above the title; the title in B3 on a light-blue band across the row; number formats with brackets for negatives and an en dash for zero. `mckinsey`: McKinsey's own fonts; emphasis by Medium weight; the model's column layout; chart colours. `365career`: titles at size 12; a white fill on every cell with gridlines shown; column A at width 1.25; forecast columns shaded by period; white text on navy for key rows.
- The values of `bw` are drafts by the project manager (source key `PM`), not Max's own values. Max decides them. `candy` follows the owner's photos of his reference workbook; four of its five colour values are the project manager's estimates from the photos (source key `PM`), for the owner to replace. In `cfi`, `mckinsey` and `365career` each value's source gives its grade (measured, published, inferred or PM decision) and the counts it rests on; section 10 lists them.
- What theme writes for a style: besides font, size, colour, bold, italic and fill, theme writes every border and number format that any style may set (for `bw`: the box around inputs, the rule under column headers and the check formats without `[Red]`), with the applied style's own values or the base values it keeps, without `--borders` or `--number-formats`; the result does not depend on the look the workbook had before (a `bw` build restyled as `maximus` loses its boxes). On a built workbook (one with a manifest) theme with a style also restyles the cells build styled but left empty (the cover legend's blank header and unit cells), with the cell type the manifest records, so nothing of the earlier style stays on them (v11b). When it cannot write them all (a check cell that holds a number other than 0 or 1, or, in a workbook the plugin did not build, a check formula with no saved value) it refuses, says which, and writes nothing. After writing, the result is read again, empty typed cells and the plugin's named styles included; when anything still differs from the style, theme refuses (`T-STYLE-INCOMPLETE`) and writes nothing. theme also gives the plugin's named cell styles ("rotm input", ...) the definition a fresh build with the style gives them, so a named style applied by hand to a new cell gives the new look (v11b fix pass).
- A heading with a fill is a band (v11c). The rule is general: when the look in force gives the cell type `heading` a fill (the merged value `cell_types.heading.fill`; there is no other key), every heading row is filled from column B to the band end, so that the heading text, which runs over the empty cells to its right, always sits on the fill (white text on one filled cell would be white on white beyond it). The band end, one per sheet, is the later of the end of the widest column-header run of the sheet (the run of column headers that starts in column B; the columns a merged sheet title spans) and the column that the longest heading text that is not merged reaches, by an upper bound of the text's width, not an estimate: each character counts at the widest glyph of its class, 1.52 em for a narrow character (Arial Bold's widest glyph is 1.513 em) and 1.1 em for an East Asian wide or full-width one such as Hangul (the widest in the fallback fonts Windows draws them in is 1.023 em), at 7 pixels a column unit, plus one unit of margin (`styles.band_text_bound`; no other width of build uses it). A band longer than its text does no harm; a shorter one would leave white text on white cells. So all bands of a sheet end in one column and no heading text runs past its band. A sheet with no header run ends its bands where its longest heading text ends. Build, theme and audit compute the band with one function, on the coordinates the manifest records. Limit of the merged layout, in every look: a merged heading's text stays inside its merged range, and a heading longer than its range is cut off there. The band cells are blank cells of type `heading` after the last column the heading occupies (its own cell, or its merged range with `merge_headings`); a band stops before a cell of another type, so it never covers a cell build wrote. Raw and helper sheets get no band. The manifest records the band cells as typed cells. The base value is null, so the default look and every style that leaves it null write no band cell (their builds are unchanged byte for byte). theme to a look with a heading fill adds the band cells a fresh build in that look has, from the manifest's cell types and merged ranges, records them in the manifest and reads them again in its confirming check (`T-BAND`, info); theme to a look without a heading fill restyles them as blank heading cells with no fill, also without a style (the default look). Not checked: a fill a user puts by hand on a cell that is not typed, and a pattern fill in the band colour (audit reads it as the fill). On a workbook without a manifest no band can be placed: theme gives headings no fill and the base heading font colour instead and warns `T-BAND-NONE`. With a look that has a heading fill, audit reports a heading row whose band cells are missing or not filled (`S-BAND`, a warning, one per row).
- How a style is chosen: `"style"` in the specification, or `--style NAME` on build, theme and audit. The command line wins over the specification. Names and the other names are read without regard to case. A style name is lower-case letters, digits and `_`, and may start with a digit (`365career`). An unknown name is refused with the nearest name when one is close enough (difflib ratio 0.6 or more; the refusal also lists every style) ("did you mean 'candy'?"), and nothing is written.
- What a style may change: colours, fills, borders, bold and italic of the cell types, and the check and alert number formats. It may not change the font, the sizes, the sheet types or any other number format; the dictionary is refused if one tries.
- The manifest records the style's canonical name (`"style": "bw"`), and the cover's legend names it ("Cell types (style bw)", and the Dictionary line of the Build record). theme with a style sets these two cover texts to the style it applies; they are the only values theme changes. When it does not find them once each, it leaves the cover as it is and warns (`T-COVER-STYLE`). audit, check and theme read the style from the manifest, so a styled build audits without `--style`. For a styled build only, the audit also compares the manifest's `dictionary_sha256` with the style's hash in the current dictionary and warns `W-STYLE-HASH` when they differ (the dictionary the workbook was built with differs from the current one for that style: the style's own values or the base values it keeps); a workbook with no style in its manifest is not compared, as before 0.11.0.
- Without a style the build is the 0.10.2 build apart from the version text (the cover's Built with line, the document properties, the manifest's `plugin_version`) and, since 0.12.0, the grey italic check and alert cells (section 3b): the manifest has no `style` key and the legend says "Cell types". With `--style maximus` the cell formats are the same; the cover's legend, its Dictionary line and the manifest name the style.

## 3b. Check cells and the total fill (v12)

The owner's instruction of 2026-12-10 (source key `MAXV12`, not shipped with the plugin) asks for two things in every style. The hex values come from web research of the same day (source key `WEB`, with a tag per claim) and from the v12 build's own choices (source key `PMV12`), for the owner to confirm.

Check cells in light grey italics:

- The cell types `check` (the Result cell, column I, of a check of severity error on the checks sheet) and `alert` (the Result cell of an alert row) have the font colour `check_text` 767676 and are italic, in every style; so do the two sample cells of the cover's legend. The owner calls these cells "AUDIT". The other cells of a check row (actual, expected, difference) are calculations and keep the calc look. A block sheet holds no check row: its only check cell is the link to the master check in C2, of type `master_check`.
- 767676 is the lightest grey that meets WCAG AA for text of normal size on white (4.54 to 1); Arial 8 and 9 are text of normal size. It is close to the grey of Excel's built-in Explanatory Text style (7F7F7F, 4.00 to 1, below AA). It is darker than `rule_line` 808080 and lighter than `note_text` 595959, so checks and notes stay apart.
- A failing check stays visible. In every style but `bw` the number format `check` shows FAIL in red (`[Red]`), and `alert` shows ALERT in red; a passing check shows OK in the grey. In `bw` the check cells stay bold (the bw rule), and the bw formats carry `[Black]`, so FAIL and ALERT show in bold black italic, not in the grey.
- The master check (cell type `master_check`) is not changed: black, bold, not italic, and its stored number format is the 0.11.0 one in every style (it has a number-format key of its own, `master_check`, so `bw`'s `[Black]` check formats do not reach it). It is the one status every sheet except the raw and helper sheets shows; it keeps the strongest contrast, so a FAIL there stands out in every style (red bold, or black bold in `bw`).
- An error value (such as #REF!) in a check Result cell shows in the grey italic of the cell, because a number format colours numbers, not error values; the master check shows it in bold black, so the failure stays visible there.
- A layer that changes the check format and not the master check's (a style, a named override or a project's override file that sets `number_formats.check` only) changes the master check's format too, as in 0.11.0, where the master check took its format from the key `check`; `bw` sets both keys, so its master check keeps the format without `[Black]`.
- Not checked by audit: italic (as before). The font colour is checked (S-FONTCOLOR).

The total fill (a layout option, like merged headings):

- `--total-fill row|col|both|off` on build and theme, or `"layout": {"total_fill": "both"}` in the specification; `--no-total-fill` is the same as `--total-fill off`. The command line wins over the specification. The default is off: totals get no fill, and the build is as in 0.11.0 apart from the check cells.
- row: the total row at the bottom of each block; col: the total column at the right. Only the total row and total column of grid and measures blocks are filled; an item of an items block is never filled, whatever its name; a mode that matches no cell fills nothing and says so in a note.
- `row` fills the cells of type `total` on each block's total row (the totals across the value columns, the grand total included). `col` fills the cells of each block's total column (the row totals at the right, cells of type `calc`) and the grand total where the total row crosses it. `both` fills both. Only cells build wrote are filled: the "Total" label, the unit, the "Total" column header and an empty cell of a measure without a total keep their own look. Raw, helper, inputs and checks sheets have no totals. The cover holds one total-typed cell, the legend's sample, and it is never filled: the option fills only the total row and total column of blocks.
- The colour: a preset named with `--total-fill-color grey|blue|green|sand|rose` (or `layout.total_fill_color`), else the built-in colour of the look in force, `colors.total_fill`, which every style sets: maximus D9E1F2 (blue), bw EDEDED (grey), candy EDEDED, cfi EDEDED, mckinsey EDEDED, 365career D9E1F2. The presets are the "Lighter 80%" tints of the Office theme accents, the fills of Excel's "20% - AccentN" cell styles (rose from the Office 2007-2010 theme). The table "Total fill presets" in section 10 lists them with their sources. The colour applies only when the mode is row, col or both; named alone, with the mode off, it fills nothing and is only recorded. A later `theme --total-fill MODE` on that workbook uses the recorded preset; a later build uses it only when the specification's `layout.total_fill_color` or the `--total-fill-color` flag names it.
- Why each built-in: a preset that sits close to a fill the style already has is not its built-in. maximus has grey headers (D9D9D9, F2F2F2), so its built-in is blue; cfi's title fill D9E5F7 and mckinsey's link fill DDEBF7 are light blues, so theirs is grey; candy's input font is blue and its links green, so its built-in is grey; bw stays without a hue (grey); 365career's navy suits the pale blue.
- A preset is the user's choice and may sit close to a fill of the style. The pairs within about 5 dE (CIE76, computed by script over the five presets and six styles): grey EDEDED on `maximus`, 1.7 dE from the row-header and unit fill F2F2F2; blue D9E1F2 on `cfi`, 1.8 dE from the title fill D9E5F7; blue D9E1F2 on `mckinsey`, 4.5 dE from the link and import fill DDEBF7. No other pair is closer than 6 dE.
- In `bw` the total fill is the one exception to "no fill", and only when the option is on.
- The fill replaces the cell type's own fill on the filled cells only. Font, bold, border and number format stay the cell type's.
- The manifest records the option and the preset when either is given (`"layout": {"total_fill": "both", "total_fill_color": null}`). build, theme and audit find the filled cells with one function (`styles.total_fill_cells`) from the manifest's blocks and cell types. audit S-FILL expects the total-fill colour on exactly those cells and the cell type's own fill on every other cell that holds a value; this placement check applies to typed cells that hold a value. Not checked (as for the band, and as in 0.11.0 for every fill): a fill put by hand on an empty cell, and a pattern fill in the total-fill colour (audit reads it as the fill). Without a manifest (none, or one the reader refuses) the accepted fills are the cell types' fills, as in 0.11.0: a workbook with a total fill audited apart from its manifest gets S-FILL on each filled total (the message says the fill is a total-fill colour and that the audit cannot tell whether it belongs there); audit it with its manifest. A recorded preset the dictionary does not know is a warning (S-FILL) that names the nearest preset. A recorded mode outside off, row, col and both makes the manifest not valid: the audit then runs without it (note "manifest not used"), as for any key of a manifest that is not valid.
- theme: without `--total-fill` or `--total-fill-color` a workbook keeps the total fill its manifest records, in the colour of the look theme applies (the recorded preset, else that look's built-in colour). With one of them theme sets the fill and, when the workbook has a manifest, records it, also when no cell changes. A request for row, col or both on a workbook without a manifest gives `T-TOTAL-FILL-NONE` (a warning: exit 1 under `--strict`), fills nothing and records nothing; off or a preset alone on such a workbook gives no total-fill line. theme keeps a recorded preset until another is named; to return to the style's built-in colour, rebuild without a preset (`build --force --total-fill <mode>`, with `layout.total_fill_color` removed from the specification if it is set there).
- A total fill set with theme lasts until the next rebuild: build reads only the specification and its flags, as for the style and merged headings. To keep it, put `layout.total_fill` (and `total_fill_color`) in the specification.

Upgrading a model built before 0.12.0:

- Every model built before 0.12.0 gives S-FONTCOLOR on its check and alert cells (`bw` also S-NUMFMT on them, and a styled build W-STYLE-HASH) until it is rebuilt or restyled; the audit-on-write hook stops on such a workbook once it audits it again. While a clean strict audit of the unchanged file, made before the upgrade, is on record, the hook reuses it and does not stop; after upgrading, run `rotm.py audit <model> --strict` once on each model (checked on 2026-12-11 on the published 0.11.0 example: the hook reused the old clean record; after `audit --strict`, which exits 1, the hook audits again and stops). The master-check cells are not flagged. Checked on 2026-12-11 on a 0.11.0 unstyled build and a 0.11.0 `bw` build of the example: `audit --strict` exits 1 (unstyled: 4 warnings, S-FONTCOLOR; `bw`: 9 warnings, S-FONTCOLOR, S-NUMFMT and W-STYLE-HASH).
- Remedies (each then gives `audit --strict` exit 0 on both builds): `rotm.py build <model> --force` rebuilds from the specification and records 0.12.0 in the manifest; `rotm.py theme <workbook> --in-place` (no `--style` needed) restyles the check and alert cells and the named styles 'rotm check' and 'rotm alert', keeps the recorded style, keeps a `.bak` copy and records the current dictionary in the manifest.
- On a machine without Excel, theme writes the restyled workbook without saved formula values until Excel opens and saves it (in place, a `.bak` copy of the original is kept). Where saved values matter, restyle on a machine with Excel, or rebuild and run check there.

## 4. A project's own override

- File: `<model>/style_overrides.json`, or the file the specification names in `"dictionary"` (a path relative to the model folder).
- Order of layers: the plugin dictionary; then the style (section 3a); then named overrides given on the command line (`--use NAME`); then the override file's own `use` list; then its `set` part, merged key by key.
- A leaf in `set` replaces the old leaf whole. A border given in `set` replaces the whole border.
- Every leaf in `set` needs its own `source`. A leaf without one is refused, with its path.
- A colour key, number-format key or named override that does not exist is refused, with the nearest name when one is close enough (difflib ratio 0.6 or more; "did you mean ...").
- The applied layers are listed in the manifest (`dictionary_applied`) and on the cover's legend.

Example: inputs in blue font without fill, and the column-header grey of a client's house style.

```json
{
 "rotm_dictionary_override": 1,
 "use": ["input_blue_font"],
 "set": {
  "colors": {"col_header_fill": {"value": "D0CECE", "source": "project: client house style, email of 2026-11-20"}}
 }
}
```

## 5. How the commands use it

- build: every cell gets `styles.apply(cell, dictionary, cell_type, size=..., format_key=...)`. One named style per cell type is registered (`rotm input`, `rotm calc`, ...); size and number format are then set on each cell. The manifest records each range's cell type.
- build, checks sheet: the Result cell of a check of severity error has the cell type `check` (number format `check`: 0 shows OK, 1 shows FAIL in red). The Result cell of an alert row has the cell type `alert` (number format `alert`: 0 shows OK, 1 shows ALERT in red), so a raised alert never shows FAIL. The two cell types differ only in the number format. The audit's S-NUMFMT rule reads the cell type from the manifest and expects the matching format.
- build, raw columns: the number format is the contract column's `format`; without one, `contract_type_formats` gives it by type, except that a `number` column whose landed values hold a fraction gets `amount2` (two decimals, BOOKS B-44), or `general` when a value has more than two decimals, so landed values are not shown rounded (7.25 as 7, live test 1 on 2026-11-25; the plugin's rule). The manifest records each raw column's format in `formats`, and the audit's S-NUMFMT rule compares with it.
- build, helper fetch columns: a fetch column gets the format of its raw column, except that the fetch of a `date` or `datetime` column that the contract allows to be empty (null rule `allowed`, or agreed known nulls) gets `date_or_empty` or `datetime_or_empty`. Their zero section is empty, so the 0 that the fetch returns for an empty raw cell shows nothing instead of 1900-01-00. The fetched value is still 0; a calculation that must tell an empty date from a date reads the null flag column `<column>_null`. The manifest records the key as the helper column's `format`, and `rotm.py extend` writes it into new rows.
- theme: classifies every non-empty cell (section 6), then sets the font name, size, colour, bold, italic and fill. `--number-formats`, `--borders`, `--align` and `--views` add number formats, borders, alignment and wrap, and gridlines and zoom (section 7).
- audit: the S-* rules compare six attributes of each non-empty cell with the dictionary: font name (S-FONT), size (S-SIZE), font colour (S-FONTCOLOR), bold (S-BOLD), fill (S-FILL) and number format (S-NUMFMT).
  - With a manifest, each cell is compared with the look of its cell type: font name, size, font colour and fill on every cell the manifest types; bold on column headers, titles, headings, totals, outputs and the master check.
  - S-NUMFMT compares the number format of these cells with the dictionary: the cells whose cell type fixes a format (not `item`), the raw columns (the format key build recorded for the column in the manifest, `formats`, else the column type's default), the scalar inputs (their format key), the header cells that show an item of an input list, and the header cells of a block whose rows or columns are given as `same_as` another block (the format of the label cell each links to, followed to the end of a chain of `same_as`; a format given on the `same_as` node wins). It does not compare the format of block cells or helper cells: the manifest records no format key for a block cell, and a helper cell has the cell type `calc`, whose format is the item's.
  - A header cell that shows an item of an input list is compared with the format build gives it (the block's rows or columns format, else the list's format, else date for row headers or month for column headers when the item is an ISO date, else General); a header of a list whose format is text may hold the text format or General.
  - The total fill (v12, with a manifest whose layout records `total_fill` row, col or both): on the cells the total fill colours, S-FILL expects the total-fill colour (section 3b); on every other cell, the cell type's own fill.
  - S-BAND (v11c, with a manifest): with a look whose heading has a fill, each band cell (section 3a, the band rule), empty ones included, must carry the heading fill; one finding per heading row.
  - Without a manifest, the cell types are not known: the font must be the dictionary's font, the size 8 or 9, and the fill and the font colour must be colours of the dictionary's palette. Bold and number formats are not compared.
- borders and alignment: not audited. build writes them into every cell it makes, and theme writes them with `--borders` and `--align`; a border or an alignment changed by hand afterwards gives no finding. Italic, wrap and locking are not audited either.
- merged headings (v11): with the layout option `merge_headings` (specification `"layout": {"merge_headings": true}`, or build `--merge-headings`), build merges the sheet title and each block heading across the columns of its block and centres the text. Raw and helper sheets are never merged. The manifest lists every merged range build wrote (`layout.merged`). The audit accepts a listed range only if it is one row, starts at a title or heading cell build wrote and covers no formula or typed value beyond its first cell; any other merged range still gives S-MERGED (or R-MERGED on a raw sheet). `--no-merge-headings` merges nothing, also when the specification turns the option on, and is recorded in the manifest. The default is no merge, and the default build is as in 0.10.2.
- conditional formats (v7): the audit compares the fills stored on cells; it does not read conditional-format rules. theme reports them with T-CF. With a manifest, audit reports S-CF (a warning, one per sheet) for any conditional-format rule, because build writes none. A colour such a rule draws is seen in the renders.
- Equivalences used in every comparison (`lib/styles.py`):
  - An automatic font colour counts as 000000. Excel draws automatic text in black.
  - Font names compare without regard to case.
  - Sizes compare within 0.01 point.
  - General alignment counts as right for numbers, dates and booleans and as left for text, because that is what Excel shows.
  - Centre across selection counts as centre.
  - A white fill FFFFFF is a fill. It is not "no fill".
  - Number formats (`lib/styles.py` `number_formats_equal`, used by audit S-NUMFMT and by theme when it plans, when it reads its result again (T-RESIDUAL) and with `--number-formats`): letter case does not count, and a literal character is the same whether it is written bare, after a backslash or in quotes (Excel saves `yyyy-mm-dd` as `yyyy\-mm\-dd`). A character that has a meaning of its own when bare (the percent sign, which multiplies by 100; the digit placeholders `0`, `#` and `?`; a comma that scales; the date and time letters) is not the same as that character in quotes or after a backslash: `0.0%` and `0.0"%"` differ.

## 6. How a workbook the plugin did not build is read

`lib/classify.py` gives each non-empty cell a cell type. It reads values, formulas and positions only, never styles. theme changes styles only, so the audit afterwards infers the same types and sizes that theme used. A test changes every font and fill of a workbook at random and checks that the types do not change.

Sheets:

- A sheet is raw when the manifest says so, when its name matches `^(raw|data|src|landed)` or ends in `_raw` (case ignored), when a table on it is loaded by a query, or when `--raw-sheets` names it. On a raw sheet the first non-empty row is `col_header`; every other cell is `raw`. Raw sheets are size 8.
- A sheet named `h_...` or `helper...` is a helper sheet, size 8.
- Any other sheet is dense, size 8, when its used block holds at least 500 cells, filled or empty, and at least 60% of them are filled (Max: "a brick wall of data then 8"; SYNTHESIS D18: "at least 60% of the body's cells are filled and the body holds at least 500 cells"). Example: 300 filled cells in a block of 500 cells (60%) is dense; 299 filled cells in it is not; 300 filled cells in a block of 499 cells is not.
- The used block runs from the first to the last used row and column. D18 measures the body from row 6 and column B; the plugin measures the whole used block, so title and header rows count.
- theme prints the measure for each sheet, for example `dense: 300 filled cells in a block of 500 cells (60.0%), at least 60% filled and a block of at least 500 cells` or `not dense: 299 filled cells in a block of 500 cells (59.8%)`.
- Otherwise it is size 9, and its type comes from its name: check, cover or contents, input or assumption, notes, output or summary; else output.
- With a manifest, the manifest's sheet type and size win.

Cells on other sheets, in this order:

1. `col_header`: text, a date or a year (1990 to 2100) found above the first cell of a run of numbers or formulas in the same column, at most 6 rows up, when the run has 2 or more cells or the row has 2 or more such headers. A header row is extended to header-like cells beside it, across gaps of at most 2 empty columns. Formulas that show text or dates count (a timeline row of `=EOMONTH(...)`).
2. `check` and `master_check`: formulas right of a label containing check, chk, control, error, diff, reconcil, 검증, 체크, 차이 or 오류 (not "balance sheet"); the first formula right of "master", "overall", "global", "model" or "total" check is `master_check`. Also a formula with an OK, ERROR, FAIL or PASS text result, and a comparison on a sheet named check.
3. `row_header`: text left of the first value of a row (also a formula that shows text there, such as a link to a list label). `unit` instead when the column's header says unit, units, uom or 단위.
4. `note`: typed text right of the last value of a row, text of 40 or more characters, and text starting with note, source, 출처, 참고 or ※.
5. `title`: the first typed text in rows 1 to 3. `heading`: short typed text alone in its row with values or headers within 2 rows below. `label`: other typed text.
6. Formulas: `link` (one reference to the same sheet and nothing else), `import` (one reference to another sheet or workbook), `total` (in a row labelled total or in a column headed total), `export` (read by a formula on another sheet), else `calc`.
7. `input`: typed numbers, dates and booleans.
8. `output` is never inferred: which results are key is not visible in the cells. Build marks them from the specification.

## 7. theme: what it changes and what it never changes

- Changes: the look of non-empty cells (font name, size, colour, bold, italic, fill; with flags, number format, borders, alignment and wrap, gridlines and zoom). On a built workbook: the definition of the plugin's named styles ("rotm input", ...), as a fresh build gives them. With a style on a built workbook, also the cells build styled but left empty, with the cell type the manifest records, and the two cover texts that name the style (section 3a).
- Never changes: values (apart from those two cover texts), formulas, sheets, sheet order, column widths, row heights, merged cells, frozen panes, conditional formats, data validations, defined names, tables, table styles, charts, Power Query queries, pivot tables.
- A check cell gets the check number format only when it holds 0 or 1 (finding `T-NUMFMT-SKIPPED` lists the others).
- Writer: openpyxl only for an `.xlsx` with no part openpyxl would drop. A workbook with such a part (Power Query, charts, drawings, pivot tables, form controls, rich text, macros, x14 extensions) is edited through Excel. Without Excel such a workbook is refused (exit 3, `T-FRAGILE`) and nothing is written.
- Comparison by code, before anything is written: every formula and typed value, and the counts of sheets, tables, defined names, charts, conditional formats, data validations, merged ranges, pivot tables and queries. With Excel (default when Excel is available) copies of both files are recalculated first and every value is compared too. Any difference is an error (`T-UNINTENDED`) and nothing is written.
- Excel merges duplicate conditional-format rules when it opens a file. On a copy of a foreign workbook openpyxl counted 23 rules in the original, Excel 19, and a plain Excel re-save also held 19 (2026-11-25). theme therefore settles a count difference of conditional formats or validations with Excel's own count of both files.
- After writing, the result is read again and compared with the dictionary, empty typed cells and the plugin's named styles included; a cell that still differs is a warning (`T-RESIDUAL`). With a style it is an error (`T-STYLE-INCOMPLETE`) and nothing is written: the result is not placed and the workbook and its manifest stay as they were.
- Output: `<stem>_theme.xlsx` next to the workbook, or `-o FILE`. `--in-place` replaces the workbook after keeping `<stem>.bak_<YYYYMMDD_HHMMSS>.xlsx`.
- Style (v11): `--style NAME` applies a whole look (section 3a) before `--use` and the override file. Without it, theme uses the style the workbook's manifest records, else none. In a model folder the manifest's `style` is set to the style theme applied, also when no cell needed a change (in place and beside a copy). The follow-up audit command theme prints carries the same `--style`.
- Merged cells: theme never merges, unmerges or moves a merged range, also on a build with merged headings, and no option (`--align` included) changes the alignment of a merged range's first cell.
- In a model folder: the manifest's dictionary fields and `reports/status.json` are updated.
- Exit codes: 0 done; 1 an unintended change, or with `--strict` any warning; 2 bad input; 3 Excel needed and not available; 5 the Excel lock was busy.

## 8. Verified and not verified

Verified on this PC (2026-11-25, Windows 11, Excel 16.0, openpyxl 3.1.5):

- The dictionary loads, and every source names a key of `sources` (`dictionary.source_problems` returns nothing).
- A cell styled by `styles.apply` and read back from the saved file matches the dictionary in every attribute, for every cell type at size 8 and 9.
- theme on an openpyxl-made workbook: every formula and typed value, the defined names, tables, conditional formats, data validations, merged cells, frozen panes and column widths are equal before and after (read by openpyxl, independently of theme's own comparison).
- theme followed by the style check: no cell differs in font, size, colour, bold or fill.
- theme in strict mode through Excel on copies of the 9 readable workbooks in `build/foreign` (Power Query with a pivot and a Data Model, charts, form controls, rich text, x14 extensions; 40,244 non-empty cells): exit 0 for all 9; every formula and value equal after recalculation in Excel; every formula and typed value equal again when read by openpyxl; no cell left off the dictionary in font, size, colour, bold or fill; none of the 34 Excel processes the jobs recorded was still running afterwards.
- The other 2 copies were refused with a fix (exit 2): an old binary `.xls` and a password-protected `.xlsm`.

Verified on this PC for the styles and merged headings (2026-12-05, and 2026-12-06 for the six styles of v11b; 0.11.0, without Excel unless stated; the plugin's tests `test_v11_styles.py` and `test_v11_excel.py`):

- Each of the six styles, with merged headings on and off, builds the worked example `sales_vs_target` and passes `audit --strict` (tests/test_v11_styles.py). The twelve builds also pass `check --strict` after Excel 16.0 recalculates them, and `audit --strict` again (the build's samples, not shipped).
- Restyle: theme with style X on a workbook built with style Y, for all 30 ordered pairs of the six styles without merged headings and 3 pairs with them: theme and `audit --strict` exit 0, and every cell has the same font, fill, border and number format as a fresh build with X (`test_theme_restyles_every_ordered_pair_and_leaves_nothing_of_the_first`, `test_theme_restyles_a_merged_build_and_leaves_nothing_of_the_first`; the build's own run did all 30 pairs with merged headings as well).
- `365career`, `365careers` and `365Career` resolve to `365career`; `365carer` is refused with "did you mean '365career'?" by build, theme and the specification, and nothing is written.
- The default build is the 0.10.2 build apart from the version text: the six shipped models, built with the version text set to 0.10.2 for the comparison, give the same 110 workbook parts (over the six models; the creation and modification times in the document properties blanked) and the same 6 manifests (without `built_at`) as 0.10.2. The look hash of the default and of `maximus` is `f25cfe3c...`, as in 0.10.2. With `--style maximus` the cell formats are the same as the default build's; the cover and the manifest name the style.
- `bw` (a 0.11.0 record; since 0.12.0 the check and alert cells are grey 767676 italic, and the total fill, when on, adds a fill): no cell of the built workbook has a fill, a font colour other than 000000 or `[Red]` in its number format.
- `--style maximus` gives the same format in every cell as the default build; only the cover's legend line, the Dictionary line of the Build record and the manifest's `style` key differ.
- theme with each style on a workbook made by openpyxl, and the follow-up audit it prints, exit 0.

Not verified:

- How Google Sheets shows the styles and the merged headings after an `.xlsx` is converted (no Google account for the workers).
- Whether Max agrees with the draft values of `bw` (source keys `PM`, `SURVEY`, `GUIDES`) and with the four colour values of `candy` estimated from his photos (source key `PM`), and with the values of `cfi`, `mckinsey` and `365career` that the evidence does not decide (source key `PM` in each; section 10).
- That the looks match the organisations' current material: `cfi` and `365career` are measured from course workbooks on the owner's PC, `mckinsey` from a guide's colour words and public report exhibits; no McKinsey workbook was measured.
- How Google Sheets shows the dictionary after an `.xlsx` is converted: Arial, the fills, the `[Red]` part of the check format, the `_)` padding of the amount format (no Google account for the workers; platforms E5).
- How Korean text in an Arial cell looks: Arial has no Hangul glyphs, so Excel and Google Sheets draw it in a fallback font (SYNTHESIS D8; general product behaviour, not checked here).
- Gridlines and zoom through Excel: the Excel bridge has no view operation, so `--views` sets them only on the openpyxl path (`T-VIEWS` warning otherwise).
- The density thresholds (60%, 500 cells) are a builder default, not calibrated against Max's own judgment of which sheets are a brick wall.

## 9. Common mistakes

- Styling a cell by hand in Excel. The next audit reports it; run `rotm.py theme` or rebuild.
- Editing `style_dictionary.json` for one project. Use `<model>/style_overrides.json`.
- An override leaf without a `source`. It is refused.
- Expecting theme to remove conditional formats or table styles. It reports them (`T-CF`, `T-TABLESTYLE`) and leaves them.
- Running theme on a workbook with a Power Query or a chart on a PC without Excel. It refuses and writes nothing; run it where Excel is installed.
- Reading the `_theme.xlsx` of an openpyxl-path run with a data reader before Excel has opened it, on a PC without Excel: openpyxl does not store calculated values, so the reader sees no values. With Excel present, theme delivers a recalculated file.

## 10. Every value and its source

<!-- generated from style_dictionary.json by lib.styles.dictionary_markdown: do not edit by hand -->

### Sources

| Key | What it is |
| --- | --- |
| MAX | The plugin author's stated preferences (spec Part 1, section 1.2): Arial; size 8 for a brick wall of data, 9 where there is white space; minimal colour; light grey column headers; row headers a lighter grey. Fixed points, not claims to check. |
| SYNTHESIS | Research synthesis v2 (kept in the private project), decisions D8 (style dictionary), D9 (number formats), D13 (sheet view), D16 (input marking), D17 (link colour), D18 (greys, density, unit band). |
| SURVEY | Style survey of the template files on the build PC (sections C and F, pass 2); claim checks in research/verify/style_survey_check_v1.json. |
| R2 | Researcher 2 report, section 5 (research/researcher2/research2_report_v1.md); claim checks in research/verify/researcher2_check_v1.json. |
| FAST | FAST Standard 02c, July 2019, FAST Standard Organisation, licensed CC BY 4.0 (via research ..._platforms_standards_v1.md, section C1); claim checks in research/verify/platforms_standards_check_v1.json. |
| ICAEW | ICAEW Financial Modelling Code (2024), summarised in research ..._platforms_standards_v1.md, section C2 (all rights reserved; not quoted); claim checks in research/verify/platforms_standards_check_v1.json. |
| BOOKS | Book research (research ..._research_books_v1.md); claim checks in research/verify/books_check_v1.json. |
| GUIDES | Local guides research (research ..._research_local_guides_v1.md), including Max's own files (its section C); claim checks in research/verify/local_guides_check_v1.json. |
| PLATFORMS | Platform research (research ..._research_platforms_standards_v1.md); claim checks in research/verify/platforms_standards_check_v1.json. |
| PLUGIN | The plugin's own choice (design rotm_design_v1.md, or builder M2); listed for the owner to decide where it matters. |
| MAXV12 | The owner's instruction of 2026-12-10 (not shipped with the plugin): in every style the check cells (cell types check and alert; the owner calls them 'AUDIT') are light grey italics, the master check stays bold and a failing check stays visible; a layout option total fill (off, the default, row, col or both) that fills the cells of totals; five presettable mild, professional fill colours for it; a built-in total-fill colour in every style that does not clash with the style's own fills. It names the looks; it gives no hex values. |
| WEB | Web research of 2026-12-10 for v12 (not shipped with the plugin), cited by tag: WEB/wcag-aa (WCAG 2.x contrast: 4.5 to 1 for text of normal size, which Arial 8 and 9 are; webaim.org/articles/contrast; ratios computed by script with the WCAG relative-luminance formula against white FFFFFF); WEB/excel-explanatory-text (Excel's built-in cell style 'Explanatory Text': italic, font 7F7F7F, read from openpyxl.styles.builtins by script); WEB/office-theme (the Office 2013-2022 theme accents 4472C4, ED7D31, A5A5A5 and 70AD47 and their 'Lighter 80%' tints, the fills of Excel's '20% - AccentN' cell styles; learn.microsoft.com and the Sencha Office.js theme definition); WEB/fast (FAST Standard 02c rule 2.01-05 gives grey shading a meaning of its own, intra-sheet counter-flows); WEB/macabacus (muted fills recede; macabacus.com); WEB/icaew (ICAEW Intro to Financial Modelling part 8: use colour sparingly; yellow is the input-fill norm). Distances between colours are CIE76 dE, computed by script. |
| PMV12 | Decisions by the project manager and builder of the v12 build where the research gives a choice (the builder's brief of 2026-12-10; not shipped with the plugin); not the owner's own values; listed for the owner to confirm. |

### Font and sizes

| Entry | Value | Source |
| --- | --- | --- |
| font | Arial | MAX (Arial in every cell); SYNTHESIS D8 (Arial has no Hangul glyphs, so Korean text is drawn in a fallback font; the stored font stays Arial) |
| sizes.dense | 8 | MAX (8 for a brick wall of data) |
| sizes.spaced | 9 | MAX (9 where there is white space) |

### Sheet types

| Sheet type | Size | Gridlines | Zoom (%) | Freeze at | Sources |
| --- | --- | --- | --- | --- | --- |
| cover | spaced (9) | hidden | 100 | none | size: MAX; SYNTHESIS D18; gridlines: SYNTHESIS D13; SURVEY F (hidden on 762 of 1,008 sheets, 75.6%, check #18); BOOKS B-40 (HE rule 92, check B-40); zoom: SYNTHESIS D13 (PLUGIN default; PwC suggests 85, GUIDES L-75); freeze: PLUGIN |
| inputs | spaced (9) | hidden | 100 | D4 | size: MAX; SYNTHESIS D18; judge plan approval seq 1 advice 5; gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN layout (design 6.3); FAST 2.03-05 (master check in the frozen area) |
| raw | dense (8) | hidden | 100 | A2 | size: MAX; SYNTHESIS D18 (raw sheets are always dense); gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN (header row frozen); SYNTHESIS D13 (raw sheets at A2) |
| helpers | dense (8) | hidden | 100 | C2 | size: MAX (a wide grid of helper columns); gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN (header row, row and in_raw columns frozen) |
| calc | dense (8) | hidden | 100 | D4 | size: MAX (wide grids); judge plan approval seq 1 advice 5; gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN layout (design 6.3); FAST 2.03-05 |
| output | spaced (9) | hidden | 100 | D4 | size: MAX (summaries); judge plan approval seq 1 advice 5; gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN layout (design 6.3); FAST 2.03-05 |
| checks | spaced (9) | hidden | 100 | D5 | size: MAX; gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN layout (design 9.1: header row 4) |
| notes | spaced (9) | hidden | 100 | none | size: MAX (notes); judge plan approval seq 1 advice 5; gridlines: SYNTHESIS D13; SURVEY F (check #18); BOOKS B-40; zoom: SYNTHESIS D13; freeze: PLUGIN |

### Colours

| Key | Hex | Source |
| --- | --- | --- |
| text | 000000 | SYNTHESIS D8; SURVEY C and F (82.0% of 273,804 formula cells black, check #11); R2 section 5 (109,820 of 123,561 calculation cells black or automatic, check #13) |
| col_header_fill | D9D9D9 | MAX (light grey column headers); the hex D9D9D9 is the PLUGIN's pick within Max's description, as in SYNTHESIS D18 (SURVEY F and R2 section 5 both propose D9D9D9); for Max to confirm |
| row_header_fill | F2F2F2 | MAX (row headers a lighter grey than the column headers); hex F2F2F2 from SURVEY F, the lighter of SURVEY F2F2F2 and R2 EEEEEE (SYNTHESIS D18); for Max to confirm |
| input_fill | FFF2CC | GUIDES C-1 and C-4 (Max's own files mark inputs on a fill: 'Blue font on amber fill', '파란 숫자와 옅은 노란색 셀'; C-1 read again by M2 from the copy in build/foreign, Cover B7, and FFF2CC is the fill on its Assumptions C23:E23); SURVEY pass 2 (FFF2CC on 13.4% of 1,516 typed numbers in Max's prior work; the figure is read in check #10); ICAEW (a fill and/or border, not font colour alone; check C2.2); SYNTHESIS D16 option B |
| rule_line | 808080 | SYNTHESIS D8 (thin 808080 rules, builder default); GUIDES L-69 (grey rather than black borders; not re-checked) |
| note_text | 595959 | SYNTHESIS D8 (regular 595959 notes; section 3 row 21); R2 section 5 (dark grey notes, a proposal) |
| check_text | 767676 | MAXV12 (check cells in light grey italics in every style); WEB/wcag-aa: 767676 is 4.54 to 1 on white, the lightest grey that meets WCAG AA (4.5 to 1) for text of normal size such as Arial 8 or 9; WEB/excel-explanatory-text: close to the grey of Excel's built-in Explanatory Text style, 7F7F7F (4.00 to 1, below AA). Darker than rule_line 808080 (3.95 to 1) and lighter than note_text 595959, so checks and notes stay apart. Fallbacks for the owner: 7F7F7F (Excel's exact value) or 595959 (darker) |
| fail_text | FF0000 | PLUGIN: the [Red] colour of the check number format, used only for failing checks (design 9.5); SYNTHESIS D8 (FF0000 for failing checks) |
| input_blue | 0000FF | SYNTHESIS D16 option A; SURVEY F (Kaplan: 0000FF on 86.4% of 2,374 typed numbers, check #7; CFI: 3271D2 on 62.8% and 0000FF on 24.4% of 9,063, check #8); GUIDES L-50 (CFI p.83, check L-50) |
| link_green | 008000 | SYNTHESIS D17 option; SURVEY pass 2 (Max's prior work: 008000 on 38.9% of 522 pure links, check #12); GUIDES L-50 (green for links to other sheets, check L-50); GUIDES C-1 (Max's legend: 'Green font' = cross-sheet link) |
| export_red | FF0000 | FAST 1.01-06 (red font for exports, check C1.9) |
| total_fill | D9E1F2 | MAXV12 (a built-in total-fill colour in every style, used when the total fill is on and no preset is named); PMV12: the value of the plugin dictionary, so the built-in of maximus and of a build with no style: the preset blue (total_fill_blue). maximus already uses greys (col_header_fill D9D9D9, row_header_fill F2F2F2) and a yellow (input_fill FFF2CC); the preset grey EDEDED would merge with the row-header band (1.7 dE from F2F2F2), and WEB/fast gives grey shading another meaning. Blue is at least 9.6 dE from every maximus fill and 29.9 dE from the input fill; black text 16.0 to 1 |
| total_fill_grey | EDEDED | WEB/office-theme: the Office theme Accent3 A5A5A5 at Lighter 80% (the '20% - Accent3' cell-style fill); black text 17.94 to 1; 6.3 dE from white, the faintest preset on screen and in print; WEB/macabacus (muted grey recedes) |
| total_fill_blue | D9E1F2 | WEB/office-theme: the Office theme Accent1 4472C4 at Lighter 80% (the '20% - Accent1' fill, Excel's light table blue); black text 16.0 to 1; at least 10.2 dE from the other presets |
| total_fill_green | E2EFDA | WEB/office-theme: the Office theme Accent6 70AD47 at Lighter 80% (the '20% - Accent6' fill); black text 17.59 to 1; at least 11.8 dE from every other preset and 12.1 dE from every fill of a style |
| total_fill_sand | FCE4D6 | WEB/office-theme: the Office theme Accent2 ED7D31 at Lighter 80% (the '20% - Accent2' fill); black text 17.21 to 1; 13.1 dE from the input fill FFF2CC; WEB/icaew (Excel's own Input style is peach: avoid it where inputs use that style) |
| total_fill_rose | F2DCDB | PMV12: the Office 2007-2010 theme Accent2 C0504D at Lighter 80% (the Excel 2007-2010 '20% - Accent2' fill; from knowledge of the Office 2007 theme, not checked on the web); black text 16.04 to 1; nearest preset sand at 7.2 dE. It replaces lavender E4DFEC, 4.9 dE from blue (too close to tell apart at Arial 8); lavender is the fallback. Caveat: a pink-red may read as 'error' next to a red FAIL |

### Total fill presets

The colours `--total-fill-color` (or the specification's `layout.total_fill_color`) can name. Without a preset the total fill takes `colors.total_fill`, the built-in colour of the look in force (each style sets its own).

| Preset | Colour key | Hex | Source |
| --- | --- | --- | --- |
| grey | total_fill_grey | EDEDED | MAXV12 (five presettable mild, professional fill colours for the total fill); the colour colors.total_fill_grey (its source gives the research) |
| blue | total_fill_blue | D9E1F2 | MAXV12 (five presettable mild, professional fill colours for the total fill); the colour colors.total_fill_blue (its source gives the research) |
| green | total_fill_green | E2EFDA | MAXV12 (five presettable mild, professional fill colours for the total fill); the colour colors.total_fill_green (its source gives the research) |
| sand | total_fill_sand | FCE4D6 | MAXV12 (five presettable mild, professional fill colours for the total fill); the colour colors.total_fill_sand (its source gives the research) |
| rose | total_fill_rose | F2DCDB | MAXV12 (five presettable mild, professional fill colours for the total fill); the colour colors.total_fill_rose (its source gives the research) |

### Number formats

| Key | Format | Source |
| --- | --- | --- |
| amount | `#,##0_);(#,##0);"-"_)` | SYNTHESIS D9; GUIDES L-64 (negatives in brackets, zero as a dash, no red for negatives: PwC p.13, CFI p.81, check L-64); BOOKS B-44 (check B-44); SURVEY F |
| amount1 | `#,##0.0_);(#,##0.0);"-"_)` | SYNTHESIS D9 (amount_1dp: Kaplan's one-decimal format, SURVEY B) |
| amount2 | `#,##0.00_);(#,##0.00);"-"_)` | BOOKS B-44 (HE: two decimals as a general rule, check B-44) |
| rate | `0.0%` | SYNTHESIS D9; SURVEY F; R2 section 5; BOOKS B-44 (percent cells in percent format) |
| rate2 | `0.00%` | PLUGIN |
| factor | `0.0000` | SYNTHESIS D9; FAST 3.01-08 (format numbers to show what they are; not re-checked) |
| count | `#,##0` | SYNTHESIS D9 (builder default); R2 section 5 (a zero stays visible for counts) |
| integer | `0` | PLUGIN |
| date | `yyyy-mm-dd` | SYNTHESIS D9; R2 section 5 |
| datetime | `yyyy-mm-dd hh:mm:ss` | PLUGIN |
| date_or_empty | `yyyy-mm-dd;;` | PLUGIN (r5 verdict J-1: an empty date shows as an empty cell, not 1900-01-00) |
| datetime_or_empty | `yyyy-mm-dd hh:mm:ss;;` | PLUGIN (r5 verdict J-1: an empty date shows as an empty cell, not 1900-01-00) |
| month | `yyyy-mm` | SYNTHESIS D9 (period headers yyyy-mm, builder default) |
| text | `@` | SYNTHESIS D9; R2 section 5 (identifiers with leading zeros stay text) |
| flag | `0` | SYNTHESIS D9 (0/1 flags and exception counts, so a zero stays visible); R2 section 5 |
| check | `[Red]"FAIL";[Red]"FAIL";"OK"` | PLUGIN (design 9.5): 0 shows OK, 1 shows FAIL in red; MAX (minimal colour: no fill, no conditional format) |
| alert | `[Red]"ALERT";[Red]"ALERT";"OK"` | PLUGIN (v4, J-1): the Result cell of an alert row: 0 shows OK, 1 shows ALERT in red; an alert is not a failure and is not part of the master check; MAX (minimal colour: no fill, no conditional format) |
| master_check | `[Red]"FAIL";[Red]"FAIL";"OK"` | PLUGIN (design 9.5): the master check, 0 shows OK, 1 shows FAIL in red; PMV12: a key of its own, equal to the 0.11.0 check format, so that a style's change to the check cells' format (bw's [Black]) leaves the master check as it was (MAXV12: the master check stays as it is) |
| general | `General` | PLUGIN (Excel's default format); SYNTHESIS D9 (labels and notes) |

Contract column types take these formats (design 6.8, land and build):

| Contract type | Format key | Source |
| --- | --- | --- |
| text | text | PLUGIN; SYNTHESIS D9 (IDs as @) |
| integer | count | PLUGIN (integrator, render review: whole-number KRW amounts proposed as integer showed 145754000 under format 0); SYNTHESIS D9 (count #,##0) |
| number | amount | PLUGIN; SYNTHESIS D9 |
| date | date | PLUGIN; SYNTHESIS D9 |
| datetime | datetime | PLUGIN |
| boolean | general | PLUGIN |

### Cell types

#### input

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a typed value a user may change (FAST Appendix B: a cell without cell references) | FAST |
| font_color | `text` (000000) | PLUGIN default (design D7, 10.3); alternatives: input_blue_font (SYNTHESIS D16 option A, its recommended default) and input_blue_on_fill (SYNTHESIS D16 option B); for Max to decide |
| bold | no | R2 section 5 (24 of 26 input specimens regular, check #12); SYNTHESIS D8 |
| italic | no | PLUGIN |
| fill | `input_fill` (FFF2CC) | GUIDES C-1, C-4 (Max's own files mark inputs on a light yellow or amber fill); ICAEW (check C2.2); SYNTHESIS D16 option B; see colors.input_fill |
| border | none | SYNTHESIS D8 (none, builder default); R2 section 5 (15 of 26 input specimens without borders) |
| number_format | `item` | PLUGIN (the item's format); SYNTHESIS D9 (by unit) |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (right-aligned figures; not re-checked) |
| wrap | no | PLUGIN |
| locked | no | GUIDES L-60 (lock everything except inputs; not re-checked); SYNTHESIS D13 (no sheet protection by default) |
| size | the sheet's size (8 or 9) | MAX |

#### calc

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a formula that calculates | FAST |
| font_color | `text` (000000) | SYNTHESIS D8; SURVEY F (82.0% black, check #11) |
| bold | no | SYNTHESIS D8; SURVEY C (88.8% of 273,804 formulas not bold) |
| italic | no | SURVEY C |
| fill | none | SYNTHESIS D8; SURVEY F (79.0% unfilled, check #11) |
| border | none | SYNTHESIS D8; SURVEY C (52.3% no border) |
| number_format | `item` | PLUGIN; SYNTHESIS D9 |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### link

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a pure reference to a cell on the same sheet (FAST Appendix B: a link has no functions or operators) | FAST |
| font_color | `text` (000000) | SYNTHESIS D17; SURVEY F (75.8% of 86,899 pure links black, check #11) |
| bold | no | SURVEY C |
| italic | no | SURVEY C |
| fill | none | SYNTHESIS D8; SURVEY F (82.5% unfilled, check #11) |
| border | none | SURVEY C |
| number_format | `item` | PLUGIN |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### import

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a pure reference to a cell on another sheet (FAST 1.01-06 import) | FAST |
| font_color | `text` (000000) | SYNTHESIS D17 (black by default, as calculations; green is the named override links_green; FAST blue is fast_import_export) |
| bold | no | SURVEY C |
| italic | no | SURVEY C |
| fill | none | SYNTHESIS D8; SURVEY F |
| border | none | SURVEY C |
| number_format | `item` | PLUGIN |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### export

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a calculation read by another sheet (FAST 1.01-06 export) | FAST |
| font_color | `text` (000000) | PLUGIN (looks like calc; FAST red is the named override fast_import_export) |
| bold | no | SURVEY C |
| italic | no | SURVEY C |
| fill | none | SYNTHESIS D8; SURVEY F |
| border | none | SURVEY C |
| number_format | `item` | PLUGIN |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### check

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a check result: 0 when the check passes, 1 when it fails | GUIDES L-38 (check L-38) |
| font_color | `check_text` (767676) | MAXV12 (check cells in light grey italics in every style); WEB/wcag-aa (767676, legible at Arial 8 and 9); PLUGIN (a failing check is red only through the check number format, design 9.5) |
| bold | no | SURVEY E (99.1% of check formulas not bold; not re-checked) |
| italic | yes | MAXV12 (check cells in light grey italics in every style); WEB/excel-explanatory-text (Excel's Explanatory Text style is italic) |
| fill | none | MAX (minimal colour); SYNTHESIS D8 (63.2% of check displays unfilled, SURVEY E) |
| border | none | PLUGIN |
| number_format | `check` (`[Red]"FAIL";[Red]"FAIL";"OK"`) | PLUGIN (design 9.5) |
| align | `center` | SYNTHESIS D8 (builder default) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### alert

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | the Result cell of an alert row: 0 when the alert is not raised, 1 when it is raised | PLUGIN (v4, J-1) |
| font_color | `check_text` (767676) | MAXV12 (check cells in light grey italics in every style); WEB/wcag-aa (767676, legible at Arial 8 and 9); PLUGIN (a failing check is red only through the check number format, design 9.5) |
| bold | no | SURVEY E (99.1% of check formulas not bold; not re-checked) |
| italic | yes | MAXV12 (check cells in light grey italics in every style); WEB/excel-explanatory-text (Excel's Explanatory Text style is italic) |
| fill | none | MAX (minimal colour); SYNTHESIS D8 (63.2% of check displays unfilled, SURVEY E) |
| border | none | PLUGIN |
| number_format | `alert` (`[Red]"ALERT";[Red]"ALERT";"OK"`) | PLUGIN (v4, J-1): shows ALERT or OK, never FAIL |
| align | `center` | SYNTHESIS D8 (builder default) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### master_check

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | the master check on the checks sheet and its links on every block sheet | FAST 2.03-05; BOOKS B-34 (one master check shown on every sheet, check B-34) |
| font_color | `text` (000000) | PLUGIN (red only through the check number format) |
| bold | yes | SYNTHESIS D8 (check status bold, builder default) |
| italic | no | PLUGIN |
| fill | none | MAX (minimal colour) |
| border | none | PLUGIN |
| number_format | `master_check` (`[Red]"FAIL";[Red]"FAIL";"OK"`) | PLUGIN (design 9.5); PMV12: its own format key since 0.12.0, the same format as before |
| align | `center` | SYNTHESIS D8 (builder default) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### note

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | explanation or source text in a visible column (FAST 2.04-02) | FAST |
| font_color | `note_text` (595959) | SYNTHESIS D8 (595959); R2 section 5 |
| bold | no | SYNTHESIS D8; SURVEY C (88.0% of note-like text not bold; not re-checked) |
| italic | no | SYNTHESIS D8 (regular, section 3 row 21); R2 section 5 |
| fill | none | SYNTHESIS D8; SURVEY C (82.8% of 4,240 note-like cells unfilled; not re-checked) |
| border | none | PLUGIN |
| number_format | `general` (`General`) | PLUGIN; SYNTHESIS D8 |
| align | `left` | SYNTHESIS D8 |
| wrap | yes | SYNTHESIS D8 (left, wrap) |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### col_header

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a column header (also the header row of a raw sheet) | MAX |
| font_color | `text` (000000) | SYNTHESIS D8 (000000, builder default) |
| bold | yes | SYNTHESIS D8; SURVEY F (70.0% of 6,573 header cells bold, check #14) |
| italic | no | PLUGIN |
| fill | `col_header_fill` (D9D9D9) | MAX (light grey); SYNTHESIS D8, D18 |
| border | bottom thin 808080 | SYNTHESIS D8 (thin bottom 808080, builder default); R2 section 5 (thin grey bottom rule) |
| number_format | `item` | PLUGIN (General for text; period headers keep the column's date format, SYNTHESIS D9) |
| align | `center` | SYNTHESIS D8 (builder default) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### row_header

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | the label of a row of values | MAX |
| font_color | `text` (000000) | SYNTHESIS D8; SURVEY C (65.0% black) |
| bold | no | SYNTHESIS D8; SURVEY F (81.1% of 26,038 row-header cells not bold, check #15) |
| italic | no | PLUGIN |
| fill | `row_header_fill` (F2F2F2) | MAX (a lighter grey than the column headers); SYNTHESIS D8, D18 |
| border | none | SYNTHESIS D8 (builder default) |
| number_format | `general` (`General`) | PLUGIN; SYNTHESIS D8 |
| align | `left` | SYNTHESIS D8 |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### unit

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | the unit of a row (FAST 3.05 units designator) | FAST |
| font_color | `text` (000000) | PLUGIN |
| bold | no | SYNTHESIS D8 |
| italic | no | PLUGIN |
| fill | `row_header_fill` (F2F2F2) | PLUGIN (design 10.2: keeps the row-header band continuous); SYNTHESIS D18 leaves the unit column unfilled, kept as the named override unit_unfilled; for Max to decide |
| border | none | PLUGIN |
| number_format | `general` (`General`) | PLUGIN |
| align | `center` | SYNTHESIS D8 (builder default) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### raw

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a landed raw value (never typed or edited) | MAX (spec 1.2: data loaded on sheets as raw files; spec 2.2 P2) |
| font_color | `text` (000000) | SYNTHESIS D8; SURVEY C (raw-sheet cells automatic 59.4% or 000000 40.4%, check #20) |
| bold | no | SYNTHESIS D8 |
| italic | no | PLUGIN |
| fill | none | SYNTHESIS D8; SURVEY C (87.5% of 26,344 raw-sheet cells unfilled, check #20); BOOKS B-50 (PFM: no input colouring for databases; not re-checked) |
| border | none | SYNTHESIS D8; ICAEW (minimise formatting in data tables; not re-checked) |
| number_format | `item` | PLUGIN (from the contract type); SYNTHESIS D9 (contract format) |
| align | `type` | SYNTHESIS D8 (numbers right, text left) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX (8 on raw sheets) |

#### title

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | the sheet title in B1 | BOOKS B-41 (IFM: sheet title in A1, check B-41 partly confirmed) |
| font_color | `text` (000000) | SYNTHESIS D8; SURVEY C (52.1% black; not re-checked) |
| bold | yes | SYNTHESIS D8; SURVEY C (68.0% of 997 title cells bold; not re-checked) |
| italic | no | PLUGIN |
| fill | none | SYNTHESIS D8; SURVEY C (66.1% unfilled; not re-checked); MAX (minimal colour) |
| border | none | SYNTHESIS D8; SURVEY C (75.0% no border; not re-checked) |
| number_format | `general` (`General`) | PLUGIN |
| align | `left` | SYNTHESIS D8 |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | 9 | MAX (8 or 9 only); SYNTHESIS D8 (the title is 9 on every sheet; section 3 row 20) |

#### heading

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a block title (a section label inside a sheet) | PLUGIN |
| font_color | `text` (000000) | SYNTHESIS D8 |
| bold | yes | SYNTHESIS D8 (section labels bold, builder default; R2 section 5) |
| italic | no | PLUGIN |
| fill | none | MAX (minimal colour) |
| border | none | PLUGIN |
| number_format | `general` (`General`) | PLUGIN |
| align | `left` | SYNTHESIS D8 |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### total

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a block's display total (FAST 3.01-04); checks, and links from other blocks, may read it | FAST; PLUGIN (v4, A-aera-18: references/fast-standard-rules.md row 3.01-04) |
| font_color | `text` (000000) | SYNTHESIS D8; SURVEY C (72.0% black; not re-checked) |
| bold | yes | SYNTHESIS D8; SURVEY C (53.0% of 8,758 total-row formulas bold; not re-checked); GUIDES L-68 (not re-checked) |
| italic | no | PLUGIN |
| fill | none | SYNTHESIS D8; SURVEY C (95.6% unfilled; not re-checked) |
| border | top thin 000000 | GUIDES L-68 (top border, so rows can be inserted above; not re-checked); PLUGIN (black rule, design 10.2); SYNTHESIS D8 draws it in 808080, kept as the named override total_grey_rule |
| number_format | `item` | PLUGIN; SYNTHESIS D9 |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### output

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | a key result (a block item or measure marked key: true) | PLUGIN |
| font_color | `text` (000000) | SYNTHESIS D8; R2 section 5 |
| bold | yes | SYNTHESIS D8 (key outputs bold, builder default); R2 section 5 (bold decision outputs) |
| italic | no | PLUGIN |
| fill | none | MAX (minimal colour); SYNTHESIS D8 |
| border | none | PLUGIN |
| number_format | `item` | PLUGIN |
| align | `right` | SYNTHESIS D8; GUIDES L-67 (not re-checked) |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

#### label

| Attribute | Value | Source |
| --- | --- | --- |
| meaning | free text outside a grid (captions on the cover, the 'Master check' label) | PLUGIN |
| font_color | `text` (000000) | PLUGIN |
| bold | no | PLUGIN |
| italic | no | PLUGIN |
| fill | none | MAX (minimal colour) |
| border | none | PLUGIN |
| number_format | `general` (`General`) | PLUGIN |
| align | `left` | PLUGIN |
| wrap | no | PLUGIN |
| locked | yes | GUIDES L-60 (not re-checked) |
| size | the sheet's size (8 or 9) | MAX |

### Rules

| Rule | Value | Source |
| --- | --- | --- |
| depth_limit | 2 | MAX (spec 1.2: 'less than 3 nested functions at most'); BOOKS B-17 (Rees PFM p113: two embedded logical steps, check B-17); FAST 3.03-01 gives no number (check C1.4) |
| length_limit | 100 | PLUGIN's own number (design D6): FAST 3.03-01 gives no character count (check C1.4); R2 section 1 sample P95 59 and P99 92 characters (check r2 #8); SMART: half the formula bar (check r2 #3) |
| allowed_literals | [0, 1] | PLUGIN (stricter than FAST 3.04-01 and PwC p.16, which allow 1, 0, -1 and occasionally 12 and 4, check L-14; IFM p163 accepts 0 and 1, check B-11) |
| check_tolerance | 0.001 | PLUGIN: R2 section 2 finds no universal tolerance; Fairhurst's 1-dollar tolerance is an example (check B-32) |
| helper_spare_rows | 0 | PLUGIN (design 7.2; v2 A-aera-6): a value above 0 is refused by build, because a helper row below the last raw row reads empty raw cells as 0 |
| formula_key_check_max_rows | 5000 | PLUGIN: the per-row key check SUMPRODUCT(--EXACT(K$2:Kr,Kr)) grows with the square of the row count |
| dense_fill_ratio | 0.6 | SYNTHESIS D18 (builder default): a sheet the plugin did not build is dense, so size 8, when at least this share of its used block holds a value (MAX: 'a brick wall of data then 8') |
| dense_min_cells | 500 | SYNTHESIS D18 (builder default; D18: 'the body holds at least 500 cells'): and its used block holds at least this many cells, filled or empty; otherwise size 9 (MAX: 'some white spaces then 9') |
| sparse_sheet_cells | 100 | PLUGIN's own number (r4 verdict A-aera-15, reduced scope): build notes a calculation sheet that takes size 8 from its role and holds fewer populated cells than this (I-SPARSE-SHEET, information); choosing the size from measured density stays a decision for Max (SYNTHESIS D18). Measured on the v4 shipped models: calculation sheets hold 40 (starter, font_size 9 set), 98, 165, 223, 259 and 289 populated cells |

### Named overrides

| Name | What it changes | Source |
| --- | --- | --- |
| input_blue_font | inputs in blue font without a fill (the research synthesis's recommended default, SYNTHESIS D16 option A): input.font_color = `input_blue` (0000FF); input.fill = none | SYNTHESIS D16 option A (fewest colours, MAX); SURVEY F (Kaplan 0000FF on 86.4%, check #7; CFI 3271D2 or 0000FF on 87.2%, check #8); GUIDES L-50 (CFI p.83, check L-50) |
| input_blue_on_fill | inputs in blue font on the light yellow fill (the look of Max's own files): input.font_color = `input_blue` (0000FF) | SYNTHESIS D16 option B; GUIDES C-1 and C-4 (Max's own files: blue numbers on amber or light yellow cells); BOOKS section B (IFM p209 blue on yellow, FMD p51 blue on beige, check SecB rows); PLATFORMS C3.2 (Wall Street Prep: blue text on a yellow background, check C3.2) |
| links_green | references to other sheets in green font: import.font_color = `link_green` (008000) | SYNTHESIS D17 option; SURVEY pass 2 (Max's prior work, check #12); GUIDES L-50 (CFI p.83, check L-50); GUIDES C-1 (Max's legend: green font = cross-sheet link) |
| fast_import_export | FAST 1.01-06 in part: importing cells in blue font; exports in red font only in a workbook with no manifest, where theme gives a calculation that another sheet reads the export type (section 6); build gives no cell the export type, so in a built model the override colours the importing cells only and the cells they read stay black: import.font_color = `input_blue` (0000FF); export.font_color = `export_red` (FF0000) | FAST 1.01-06 (check C1.9); SYNTHESIS D17 does not use it by default, because blue marks inputs in input_blue_font and red marks failing checks |
| unit_unfilled | the unit column without the row-header grey (grey on row labels only): unit.fill = none | SYNTHESIS D18 (Max named grey for column and row headers only; unit and key columns unfilled adds the least grey, MAX minimal colour) |
| total_grey_rule | the top rule of total rows in grey 808080 instead of black: total.border = top thin 808080 | SYNTHESIS D8 (total: thin top 808080); GUIDES L-69 (grey rather than black borders; not re-checked) |

### Styles

Each style is applied on top of the plugin dictionary, before `--use` and the project override file. A value the style does not list is the value in the tables above.

#### maximus

- Aliases: `suit-and-tie`
- What it is: the plugin's default look, unchanged: grey column and row headers, a pale yellow input fill, black text, a failing check in red
- Source: MAXV11 (the name Maximus/Suit-and-tie); PM (exactly the present default look, the default when no style is named)
- Note: v12: the values it keeps include the check cells in light grey italics (cell types check and alert, font check_text 767676) and the built-in total-fill colour colors.total_fill D9E1F2 (the preset blue), both values of the plugin dictionary.
- Source key MAXV11: The owner's note of 2026-12-05 (not shipped with the plugin): the five style names with their aliases (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI, McKinsey) and the setting With merge / Without merge. It names the styles; it gives no values.
- Source key PM: Drafts by the project manager of the v11 build (the builder's brief, section 3.1; not shipped with the plugin); not the owner's own values; listed for Max to decide.

It changes no value: it is the look of the tables above.

#### bw

- Aliases: `barebone`, `black-and-white`, `BW`
- What it is: black and white: no fill anywhere (except the total fill when that layout option is on), every font colour 000000 except the check cells, which are light grey italics in every style (v12); column headers bold with a thin black bottom rule; inputs marked by a thin black box; notes in italic black; a failing check shows FAIL or ALERT in bold black ([Black] in the number format), with no [Red]
- Source: MAXV11 (the name Barebone/black-and-white/bw/BW); PM (the draft values)
- Note: Reduced: the check cells are bold whether they show OK or FAIL, because a conditional format (bold only on FAIL) would be a hidden rule the audit reports (S-CF). v12: the check cells are grey italic (767676), so a passing check shows OK in grey bold italic, and the number formats carry [Black] so that FAIL and ALERT show in black (bold italic), not in the grey of the cell.
- Source key MAXV11: The owner's note of 2026-12-05 (not shipped with the plugin): the five style names with their aliases (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI, McKinsey) and the setting With merge / Without merge. It names the styles; it gives no values.
- Source key PM: Drafts by the project manager of the v11 build (the builder's brief, section 3.1; not shipped with the plugin); not the owner's own values; listed for Max to decide.

| Value | Set to | Source |
| --- | --- | --- |
| colors.fail_text | 000000 | PM (bw: no red; a failing check is black) |
| colors.total_fill | EDEDED | MAXV12 (a built-in total-fill colour in every style); PMV12: the preset grey (total_fill_grey), a grey with no hue, so the sheet still reads as black and white. An exception to 'no fill' that applies only when the total fill option is on (it is off by default). EDEDED is faint on some laser printers; D9D9D9 (black text 14.88 to 1) is the clearer alternative for print, for the owner to decide |
| number_formats.check | `[Black]"FAIL";[Black]"FAIL";"OK"` | PM (bw: the check format without [Red]); PMV12: [Black] so that FAIL shows in black, not in the grey of the check cell (MAXV12: a failing check stays visible, in bold black in bw) |
| number_formats.alert | `[Black]"ALERT";[Black]"ALERT";"OK"` | PM (bw: the alert format without [Red]); PMV12: [Black] so that ALERT shows in black, not in the grey of the check cell (MAXV12) |
| number_formats.master_check | `"FAIL";"FAIL";"OK"` | PM (bw: the master check format without [Red], as in 0.11.0); PMV12: kept apart from the check cells' [Black] format so that the master check's stored format is unchanged |
| input.fill | none | PM (bw: no fill) |
| input.border | left thin 000000, right thin 000000, top thin 000000, bottom thin 000000 | PM (bw: inputs marked by a thin black box border) |
| col_header.fill | none | PM (bw: no fill) |
| col_header.border | bottom thin 000000 | PM (bw: headers bold with a thin black bottom rule) |
| row_header.fill | none | PM (bw: no fill) |
| unit.fill | none | PM (bw: no fill) |
| note.font_color | `text` (000000) | PM (bw: notes in black) |
| note.italic | yes | PM (bw: notes in italic) |
| check.bold | yes | PM (bw: a failing check in bold black; see the style's note) |
| alert.bold | yes | PM (bw: a failing check in bold black; see the style's note) |

#### candy

- Aliases: none
- What it is: the look of the owner's reference workbook: typed values (inputs) in blue on a pale yellow fill, each in a thin box; links to another sheet in green (cells of type import; a row label or column header that is itself a reference keeps its own look); plain column headers, not bold and with no fill, with a thin rule above and below; no fill on row labels and units; section titles (cells of type heading) in white bold text on a navy band across the sheet
- Source: MAXV11 (the name Candy); MAXPHOTO (what the look is); PM (four of the five colour values: estimates from the photos, for the owner to replace; the white of the band text is as the photos show)
- Note: The five colours sit in one block (colors.candy_blue, colors.candy_input_fill, colors.candy_green, colors.candy_navy, colors.candy_band_text) for the owner to edit; the cell types only point at them. The navy band follows the general rule "a heading with a fill is a band" (style-dictionary.md): every heading row is filled from column B to the band end of its sheet (the end of the widest column-header run, or further where a heading text reaches further).
- Source key MAXV11: The owner's note of 2026-12-05 (not shipped with the plugin): the five style names with their aliases (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI, McKinsey) and the setting With merge / Without merge. It names the styles; it gives no values.
- Source key MAXPHOTO: The owner's eight photos of 2026-12-06 of his reference workbook (not shipped with the plugin): the look of each kind of cell (only the look is taken).
- Source key PM: Estimates by the project manager of v11c from the owner's photos (not shipped with the plugin): colour values read from a few samples of the photos, for the owner to replace with the exact values.

| Value | Set to | Source |
| --- | --- | --- |
| colors.candy_blue | 4472C4 | MAXPHOTO; PM: an estimate from three samples of thin text |
| colors.candy_input_fill | FFFFCC | MAXPHOTO; PM: an estimate from two samples of the fill |
| colors.candy_green | 008000 | MAXPHOTO; PM: an estimate from two samples of thin text; changed from 00B050 to 008000 because 00B050 has a contrast of 2.87 to 1 on white, too low for small text, and the lightness of the photo samples fits a darker green |
| colors.candy_navy | 1F3864 | MAXPHOTO; PM: an estimate from six samples of the band in five photos |
| colors.candy_band_text | FFFFFF | MAXPHOTO: white text on the band |
| colors.total_fill | EDEDED | MAXV12 (a built-in total-fill colour in every style); PMV12: the preset grey (total_fill_grey). candy uses blue 4472C4 (input font), yellow FFFFCC (input fill), green 008000 (links) and navy 1F3864 (bands): blue would echo the input font, green the link font, sand or rose would sit near the warm input yellow. Grey is 26.3 dE from candy_input_fill and at least 66 dE from the blue and the navy; candy headers have no fill, so a grey total merges with nothing |
| input.font_color | `candy_blue` (4472C4) | MAXPHOTO: the workbook's legend, "Assumption" |
| input.fill | `candy_input_fill` (FFFFCC) | MAXPHOTO: the workbook's legend, "Assumption" |
| input.border | left thin 808080, right thin 808080, top thin 808080, bottom thin 808080 | MAXPHOTO: each assumption cell is boxed (a thin box, the same shape as the boxed input of bw) |
| import.font_color | `candy_green` (008000) | MAXPHOTO: the workbook's legend, "Formula / Link (another tab)" |
| col_header.fill | none | MAXPHOTO: the time header has no fill |
| col_header.bold | no | MAXPHOTO: the time header is not bold |
| col_header.border | top thin 808080, bottom thin 808080 | MAXPHOTO: the photos show a thin rule above and below the column headers; PM: the colour is the PM's choice, rule_line, the same as the input box, because two colours cannot share one edge |
| row_header.fill | none | MAXPHOTO: row labels have no fill |
| unit.fill | none | MAXPHOTO: the unit column has no fill |
| heading.fill | `candy_navy` (1F3864) | MAXPHOTO: section titles sit on a navy band across the sheet |
| heading.font_color | `candy_band_text` (FFFFFF) | MAXPHOTO: section titles sit on a navy band across the sheet, in white text |

#### cfi

- Aliases: none
- What it is: CFI's look, measured from CFI's own workbooks and read in CFI's modelling guide (the plugin is not affiliated with CFI): typed numbers in blue 3271D2 with no fill; titles in that blue on a light-blue fill D9E5F7; column headers with no fill and a medium blue rule under them; row labels and units with no fill; totals not bold, with a hairline above; notes in black. Formulas, links and headings keep the plugin's base look, which already has the measured value (black, no fill). Checks keep the base look too, but because their measurement was weak (italic in 71.6% of check cells, found by a weak detector), not because the base is the measured value.
- Source: MAXV11 (the name CFI); MAXV11B (rework from evidence); CFIWB (measured); CFIGUIDE and CFIWEB (published); PM (the choices where the evidence gives two candidates)
- Note: The plugin's own choices (PM): the medium blue header rule over the base thin grey rule (the workbooks show a medium rule in 83 of 183 and none in 70); the title fill D9E5F7 over BDD1F1 (the second candidate). Links to other sheets stay black (black in 20 of the 31 workbooks that have at least three such links (34 have any), green in 9); CFI's guide (p. 83) recommends black and calls green 'starting to become more common': --use links_green gives the green variant. What CFI's look has and a style cannot hold: the font Open Sans at size 10 (the plugin keeps Arial 8 or 9); a navy band row above the title; the title in B3 on a light-blue band across the row (the plugin writes the title in B1 and fills the title cell; with merge_headings the title cell is merged, so the fill shows across the merged range); number formats with brackets for negatives and an en dash for zero.
- Source key MAXV11: The owner's note of 2026-12-05 (not shipped with the plugin): the five style names with their aliases (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI, McKinsey) and the setting With merge / Without merge. It names the styles; it gives no values.
- Source key MAXV11B: The owner's instruction of 2026-12-06 (not shipped with the plugin): rework the CFI and McKinsey looks from what can be found on the web and on the owner's PC, and add a style for 365careers ('365career', as the owner writes it). It names the work; it gives no values.
- Source key CFIWB: A count of CFI's own workbooks on the owner's PC, 2026-12-06 (not shipped with the plugin): 253 workbooks of the owner's CFI template library and 21 CFI course workbook families, read cell by cell by a script that sorts cells into roles (typed numbers, formulas, column headers, row labels, titles, totals, notes, checks). A count 'in N of M workbooks' is the number of workbooks in which the value is the most common one for that role. The roles are found by rules of thumb, not marked by CFI.
- Source key CFIGUIDE: CFI's Financial Modeling Guidelines (PDF, 97 pages; the copy in the owner's CFI library, also published on corporatefinanceinstitute.com), pages 28 to 86 quoted, and its figures on pages 58, 76 and 85 (Fig 48, 61, 69) judged by eye, not measured.
- Source key CFIWEB: Three pages of corporatefinanceinstitute.com read on 2026-12-06 (cool Excel spreadsheets; 3-statement model; monthly cash flow forecast model): blue for hard-coded numbers and historical figures, black for formulas, green for references to other worksheets.
- Source key PM: Decisions by the project manager of the v11 build where the evidence does not decide (the builder's brief of 2026-12-06, section 3; not shipped with the plugin); not the owner's own values; listed for Max to decide.

| Value | Set to | Source |
| --- | --- | --- |
| colors.cfi_input_blue | 3271D2 | CFIWB, measured: 3271D2 is the font colour of 69.4% of 26,946 typed numeric constants in the library and the most common in 186 of 244 workbooks (course: 90.8%, 17 of 21 workbooks). |
| colors.cfi_title_fill | D9E5F7 | CFIWB, measured: D9E5F7 fills 44.9% of title cells (the most common in 97 workbooks); BDD1F1 fills 24.4% (the most common in 100 workbooks). PM decision for D9E5F7 by the share of cells; BDD1F1 is the other candidate. |
| colors.total_fill | EDEDED | MAXV12 (a built-in total-fill colour in every style); PMV12: the preset grey (total_fill_grey). The preset blue D9E1F2 is only 1.8 dE from cfi_title_fill D9E5F7 (a clash); grey is 10.6 dE from it and neutral next to the blue input font 3271D2. Alternative: green E2EFDA (20.4 dE), but not with --use links_green |
| input.font_color | `cfi_input_blue` (3271D2) | CFIWB, measured: 69.4% of 26,946 typed numeric constants, the most common in 186 of 244 workbooks; CFIGUIDE p. 83, published: 'we recommend blue font for inputs and black font for formulas or links'. |
| input.fill | none | CFIWB, measured: no fill on 97.4% of typed numeric constants; no fill is the most common in 231 of 244 workbooks. |
| col_header.fill | none | CFIWB, measured: no fill on 93.4% of 6,653 column-header cells; no fill is the most common in 164 of 183 workbooks; the base grey D9D9D9 was not found. |
| col_header.border | bottom medium 3271D2 | CFIWB, measured plurality: a medium bottom rule is the most common in 83 of 183 workbooks (61 of them in 3271D2), no rule in 70; CFIGUIDE's figures show a thick blue rule under the header row. PM decision between this and the base thin grey rule, the second candidate. |
| row_header.fill | none | CFIWB, measured: no fill on 97.4% of 8,555 row-label cells; no fill is the most common in 228 of 229 workbooks. |
| unit.fill | none | CFIWB, inferred: the units columns seen have no fill and follow the row labels; units were not counted as a role of their own. |
| title.font_color | `cfi_input_blue` (3271D2) | CFIWB, measured: 3271D2 on 84.1% of title cells, the most common in 222 of 253 workbooks. |
| title.fill | `cfi_title_fill` (D9E5F7) | CFIWB, measured: 93.5% of title cells are filled, mostly with three light blues; the shade is cfi_title_fill. |
| total.border | top hair 000000 | CFIWB, measured: a rule above the total in 89 of 102 workbooks; a hair rule in 49, a thin rule in 39; course: a hair rule in 12 of 13 workbooks; the colour black or automatic in every case of 0.5% or more. CFIGUIDE's figures show a dotted hairline above subtotals. |
| total.bold | no | CFIWB, measured: total values not bold in 70 of 102 workbooks. CFIGUIDE's figures are split: Fig 61 shows bold subtotals, Fig 69 does not. |
| note.font_color | `text` (000000) | CFIWB, measured: 000000 on 90.6% of note cells outside the cover copyright block (1,590 of 1,755). |

#### mckinsey

- Aliases: none
- What it is: a look that follows the colour words of McKinsey's own model guide and the text and rule colours of McKinsey's public report exhibits (the plugin is not affiliated with McKinsey; no McKinsey workbook was measured): inputs on a yellow fill, links on a light-blue fill (cells of type link or import; a row label or column header that is itself a reference keeps its own look), calculations white; black text with footnotes in grey 656565; no fill on column headers, row labels and units; the base thin grey rule under column headers. The shades of yellow (the plugin's base input fill FFF2CC) and blue (DDEBF7) are the plugin's, not measured McKinsey values.
- Source: MAXV11 (the name McKinsey); MAXV11B (rework from evidence); MCKGUIDE (published, colour words); MCKEXH (measured, report exhibits); PM (the shades and the fill reading)
- Note: Not set, so the base look holds: the input fill (the guide says 'highlighted in yellow' and gives no shade, so the plugin's base pale yellow FFF2CC stands for it); the input font (the guide marks inputs by the highlight only); title, heading and column-header text in black (000000 on 87.9% of the characters on the 226 pages that hold an exhibit, body text on those pages included, the most common text colour in 14 of 14 reports; emphasis is by weight); the column-header rule (the base 808080 lies inside the measured grey hairlines 656565 to B3B3B3); totals, checks and alerts (no McKinsey source formats them). The link fill DDEBF7 is for Max to confirm; a measured McKinsey workbook would replace it. What McKinsey's look has and a style cannot hold: McKinsey's own fonts; emphasis by Medium weight; the model's column layout; chart colours.
- Source key MAXV11: The owner's note of 2026-12-05 (not shipped with the plugin): the five style names with their aliases (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI, McKinsey) and the setting With merge / Without merge. It names the styles; it gives no values.
- Source key MAXV11B: The owner's instruction of 2026-12-06 (not shipped with the plugin): rework the CFI and McKinsey looks from what can be found on the web and on the owner's PC, and add a style for 365careers ('365career', as the owner writes it). It names the work; it gives no values.
- Source key MCKGUIDE: McKinsey & Company's user guide to the DCF valuation model sold with the book Valuation (Koller, Goedhart, Wessels), read on 2026-12-06 in third-party uploads of its 2005, 2010 and 2015 versions (the colour sentences in the 2010 version only), not obtained from McKinsey or the publisher. It names colours in words only, with no hex values: 'All input cells are highlighted in yellow.' and 'yellow for inputs, blue for links, and white for calculations'. The model itself was not obtained.
- Source key MCKEXH: The exhibits of 14 McKinsey report PDFs (2023 to 2025) on the owner's PC, measured on 2026-12-06 by a script as text colours and rules (469,064 characters on 226 exhibit pages). They are charts and tables in reports, not a model: no McKinsey workbook was found or measured.
- Source key PM: Decisions by the project manager of the v11 build where the evidence does not decide (the builder's brief of 2026-12-06, section 3; not shipped with the plugin); not the owner's own values; listed for Max to decide.

| Value | Set to | Source |
| --- | --- | --- |
| colors.mck_link_fill | DDEBF7 | PM decision, for Max to confirm; a measured McKinsey workbook would replace it. MCKGUIDE, published: 'yellow for inputs, blue for links, and white for calculations'; no shade is given and the guide does not say fill or font. Read as a fill by the parallel with 'highlighted in yellow'; the shade is the plugin's choice. |
| colors.note_text | 656565 | MCKEXH, measured: footnotes in grey 656565, 7.7% of the characters on the 226 pages that hold an exhibit, body text on those pages included, the second text colour in 7 of 14 reports. |
| colors.total_fill | EDEDED | MAXV12 (a built-in total-fill colour in every style); PMV12: the preset grey (total_fill_grey). mckinsey already uses yellow (input FFF2CC) and light blue (link fill DDEBF7): blue would be 4.5 dE from the link fill and read as 'link'. Grey is 7.9 dE from the link fill and 20.1 dE from the input fill, and suits the grey-and-black text (notes 656565). Alternative: green E2EFDA (17.1 dE from the link fill) |
| link.fill | `mck_link_fill` (DDEBF7) | MCKGUIDE, published: 'blue for links' (the guide's links cover links on the same sheet and to other sheets); PM decision: a fill in mck_link_fill, for Max to confirm. |
| import.fill | `mck_link_fill` (DDEBF7) | MCKGUIDE, published: 'blue for links' (the guide's links cover links on the same sheet and to other sheets); PM decision: a fill in mck_link_fill, for Max to confirm. |
| col_header.fill | none | MCKEXH, measured in one table exhibit only (weak): no header fill drawn. PM decision between no fill and the base grey. |
| row_header.fill | none | MCKEXH, measured in one table exhibit (weak): row labels drawn with no fill. |
| unit.fill | none | MCKEXH, measured in one table exhibit (weak): no fill. |

#### 365career

- Aliases: `365careers`
- What it is: the look of the course workbooks of 365careers, measured (the plugin is not affiliated with 365careers): titles, headings and column headers in navy 002060; a medium navy rule under column headers; no fill on inputs, column headers, row labels and units; notes in black; inputs in blue 0000FF, taken from the course's one explicit input mark (a PM decision). Formulas, links, totals, outputs and checks keep the plugin's base look.
- Source: MAXV11B (the name 365career); C365WB (measured); C365PUB (published: 'dark blue' titles); PM (the input mark)
- Note: Not set, so the base look holds: totals, calculations, links, imports, outputs and checks (the base already has the measured value, or the evidence does not decide: white on navy key rows; yellow check cells). The input font 0000FF is for Max to confirm: most models of the course do not mark inputs. Column-header colour and rule: the six models are split 2 to 2 and do not decide; the lecture families do. What the course's look has and a style cannot hold: titles at size 12; a white fill on every cell with gridlines shown; column A at width 1.25; forecast columns shaded by period; white text on navy for key rows.
- Source key MAXV11B: The owner's instruction of 2026-12-06 (not shipped with the plugin): rework the CFI and McKinsey looks from what can be found on the web and on the owner's PC, and add a style for 365careers ('365career', as the owner writes it). It names the work; it gives no values.
- Source key C365WB: The course workbooks of one Udemy course by the publisher 365careers, 'Beginner to Pro in Excel: Financial Modeling and Valuation', on the owner's PC, read on 2026-12-06 by a script that sorts cells into roles (not shipped with the plugin): six finished models profiled in full (group a: P&L, FMCG, DCF, Tesla valuation, LBO, capital budgeting) and one workbook of each of 187 lecture families as a cross-check (group b). A count 'in N of M models' or 'N of M families' is the number in which the value is the most common one for that role; 'appears in N of M models' is the number in which it is present.
- Source key C365PUB: What the publisher states: the course PDF 'Course Notes - Beginner to Pro in Excel', pages 39 to 45 ('Assign a font size 12 and a dark blue color to the text'), and one page of the publisher's website (365financialanalyst.com, 'Formatting an Excel worksheet professionally', read on 2026-12-06: 'picking dark blue'). Neither names a colour for inputs, formulas, links, headers or totals.
- Source key PM: Decisions by the project manager of the v11 build where the evidence does not decide (the builder's brief of 2026-12-06, section 3; not shipped with the plugin); not the owner's own values; listed for Max to decide.

| Value | Set to | Source |
| --- | --- | --- |
| colors.c365_navy | 002060 | C365WB, measured: 002060, the navy of titles, headers, rules or bands, appears in 5 of the 6 models (a count of the models in which it is present, not of those in which it is the most common colour). |
| colors.total_fill | D9E1F2 | MAXV12 (a built-in total-fill colour in every style); PMV12: the preset blue (total_fill_blue), a light tint of the navy family of the titles, headings and header rules (c365_navy 002060, 82.9 dE away). 365career has no other fill; its blue input font 0000FF is on unfilled cells, so a black total on pale blue reads differently from an input |
| title.font_color | `c365_navy` (002060) | C365WB, measured: 002060 on 78.7% of title cells, the most common in 4 of 5 models; group b: 51 of 54 families. C365PUB, published: 'dark blue' (002060 is Excel's standard Dark Blue). |
| input.fill | none | C365WB, measured: typed numbers with a white fill or none, the most common in 4 of 5 models; group b: 125 of 133 families. |
| input.font_color | `input_blue` (0000FF) | PM decision, for Max to confirm. C365WB: most models do not mark inputs (black in 4 of 5; in group b, 0000FF appears in 0 cells, and the only other blue is 2E75B6, 2 cells in 1 family). Only the LBO model does, through its named cell style 'Hard input' (font 0000FF). The plugin needs inputs to be visible, so the style takes the course's one explicit input mark. |
| col_header.fill | none | C365WB, measured: white in 4 of 6 models; group b: white or none in 129 of 146 families. |
| col_header.font_color | `c365_navy` (002060) | C365WB, measured: the models do not decide (002060 the most common in 2 of 6, 000000 in 2, automatic black in 1); group b decides: navy in 76 of 146 families, black in 49. |
| col_header.border | bottom medium 002060 | C365WB, measured: the models are split 2 to 2 (a medium navy rule and a thin black rule) and do not decide; group b decides: a medium navy rule in 63 of 146 families, a thin rule in 30, none in 37. |
| row_header.fill | none | C365WB, measured: row labels white (no fill shown) in 6 of 6 models; group b: white or none in 128 of 131 families. |
| unit.fill | none | C365WB, inferred: the unit sits in the header row's label cell and has no fill in the models. |
| heading.font_color | `c365_navy` (002060) | C365WB, measured, weak: 002060 the most common in 3 of 5 models; group b: 12 of 23 families. |
| note.font_color | `text` (000000) | C365WB, measured in group b only: 000000 the most common in 17 of 17 families (the models hold 2 note cells). |

<!-- end of generated tables -->
