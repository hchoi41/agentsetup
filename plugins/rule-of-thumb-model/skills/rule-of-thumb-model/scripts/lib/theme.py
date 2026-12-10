"""`theme`: apply the style dictionary to an existing workbook without changing any value or formula
(design sections 10.5, 11; F08, F08a).

Owner: M2. Writes through openpyxl only when the package has no fragile part (and the file is .xlsx), otherwise
through lib.excel.apply_edits, otherwise refuses (exit 3). Compares before and after by code (workbook.compare).

Steps (design 11):
1. Read the workbook (never written), load the dictionary (the model folder's style_overrides.json when the
   workbook sits in a model folder), plan each sheet's type and size and classify every non-empty cell
   (lib.classify: content only, so the audit afterwards infers the same types and sizes).
2. List the cells whose look differs from the dictionary, attribute by attribute (lib.styles.mismatches). With
   --number-formats, a raw cell of a workbook with a manifest gets the number format of its column's key in the
   raw sheet's manifest entry ("formats", written by build), or the column type's default when no key is
   recorded (v2, J-1; the same expectation as the audit's S-NUMFMT). Without a manifest raw cells keep theirs.
3. Write them into a working copy: openpyxl when no fragile part exists, else Excel; else refuse, nothing written.
4. Compare the working copy with the original: every formula and typed value (exactly), the sheets, tables,
   defined names, charts, conditional formats, data validations, merged ranges, pivot tables and Power Query
   queries must be equal. With Excel (default when it is available) both are recalculated on copies first and
   compared under the one preservation rule of theme, compat and split (v2, A-aera-16): cached values of formula
   cells within --calc-tolerance (relative), except cells that hold a volatile function or depend on one, whose
   values are left out and counted; the report states it in one sentence (workbook.preservation_statement).
   Any difference: error finding, nothing written.
5. Read the copy again and compare each cell with the dictionary: what still differs is a warning (T-RESIDUAL).
6. Deliver: a new file <stem>_theme<suffix> (or -o), or with --in-place the original after a backup
   <stem>.bak_<YYYYMMDD_HHMMSS><suffix>. A model folder's manifest and reports/status.json are updated.
7. The last note of the report is the follow-up audit command with the look options theme was given (each
   --use, --dictionary, --raw-sheets), so that the audit loads the same dictionary (v5, C-sol-11).
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

# Finding ids of this command (they appear in theme reports only).
RULES: dict[str, tuple[str, str]] = {
    "T-STYLE": ("info", "cells of one sheet restyled (or to be restyled with --dry-run), counted by attribute"),
    "T-UNCHANGED": ("info", "no cell needed a change"),
    "T-UNINTENDED": ("error", "a formula, value or workbook part differed after theme; nothing was written"),
    "T-RESIDUAL": ("warning", "after theme a cell still differs from the dictionary"),
    "T-RECLASSIFIED": ("warning", "after theme the classifier gave a cell another type"),
    "T-NOT-VERIFIED": ("warning", "values could not be compared after recalculation in Excel"),
    "T-NOT-RECALC": ("info", "Excel is not available: formulas and typed values were compared, cached values not"),
    "T-VIEWS": ("warning", "--views was given but gridlines and zoom could not be set through Excel"),
    "T-NUMFMT-SKIPPED": ("info", "--number-formats: a check cell that does not hold 0 or 1 kept its format"),
    "T-CF": ("info", "conditional formats can draw colours the dictionary does not define; theme leaves them"),
    "T-TABLESTYLE": ("info", "an Excel table style draws banded colours the dictionary does not define"),
    "T-RICHTEXT": ("info", "rich text inside cells: theme sets one font for the whole cell"),
    "T-FRAGILE": ("error", "the workbook holds parts openpyxl would drop and Excel is not available"),
    "T-TOTAL-FILL": ("info", "the total fill (layout option) theme applies: mode, colour and cells"),
    "T-TOTAL-FILL-NONE": ("warning", "a total fill was asked for a workbook without a manifest, so no total is filled"),
}
_FLAG_FORMULA_RE = re.compile(r"^=\s*(--|N\(|IF\(|AND\(|OR\(|NOT\()", re.I)
_OPENPYXL_SUFFIXES = (".xlsx",)


@dataclass
class _Target:
    sheet: str
    coord: str
    row: int
    col: int
    cell_type: str
    expected: dict[str, Any]
    attributes: tuple[str, ...]
    changed: tuple[str, ...]              # attributes that differ now
    value: Any
    format_key: str | None = None         # number-format key of a raw cell (v2, J-1), else None


# ----------------------------------------------------------------------------- helpers

def compress_ranges(cells: Sequence[tuple[int, int]]) -> list[str]:
    """(row, col) pairs -> rectangle addresses ("A1", "B2:D9"): runs along each row, then runs of equal runs
    down the rows. Row-major order of the rectangles' top-left corners."""
    from . import common
    by_row: dict[int, list[int]] = {}
    for r, c in set(cells):
        by_row.setdefault(r, []).append(c)
    open_rects: dict[tuple[int, int], tuple[int, int]] = {}      # (c1, c2) -> (r1, r_last)
    rects: list[tuple[int, int, int, int]] = []
    for r in sorted(by_row):
        cols = sorted(by_row[r])
        runs: list[tuple[int, int]] = []
        start = prev = cols[0]
        for c in cols[1:]:
            if c == prev + 1:
                prev = c
                continue
            runs.append((start, prev))
            start = prev = c
        runs.append((start, prev))
        current = set(runs)
        for key in list(open_rects):
            r1, last = open_rects[key]
            if key not in current or last != r - 1:
                rects.append((r1, last, key[0], key[1]))
                del open_rects[key]
        for key in runs:
            if key in open_rects:
                open_rects[key] = (open_rects[key][0], r)
            else:
                open_rects[key] = (r, r)
    for (c1, c2), (r1, r2) in open_rects.items():
        rects.append((r1, r2, c1, c2))
    out = []
    for r1, r2, c1, c2 in sorted(rects, key=lambda x: (x[0], x[2])):
        a = f"{common.col_letter(c1)}{r1}"
        b = f"{common.col_letter(c2)}{r2}"
        out.append(a if a == b else f"{a}:{b}")
    return out


def _load_dictionary(src: Path, dictionary: Any, use: Sequence[str], style: str | None = None) -> Any:
    """v11: `style` is applied first (theme_workbook passes --style, else the style the workbook's manifest
    records)."""
    from . import common
    from . import dictionary as dict_mod
    from . import modelfolder
    if dictionary is not None and not isinstance(dictionary, (str, os.PathLike)):
        if use or style:
            raise common.Refusal("give named overrides and the style through the dictionary object or through "
                                 "--use and --style, not both", key="use")
        return dictionary
    if dictionary is not None:
        return dict_mod.load_dictionary(dictionary, use=use, style=style)
    root = modelfolder.find_model_root(src)
    if root is None:
        return dict_mod.load_dictionary(use=use, style=style)
    spec_override = None
    try:
        marker = modelfolder.read_marker(root)
        spec_path = Path(root) / str(marker.get("spec") or "model.spec.json")
        if spec_path.is_file():
            spec_override = (common.read_json(spec_path) or {}).get("dictionary")
    except (common.RotmError, OSError, ValueError, AttributeError):
        spec_override = None
    return dict_mod.load_for_model(root, spec_override=spec_override, use=use, style=style)


def _default_out(src: Path) -> Path:
    return src.with_name(f"{src.stem}_theme{src.suffix}")


def _check_out(src: Path, out: Path) -> Path:
    from . import common
    if out.suffix.lower() not in (".xlsx", ".xlsm", ".xltx", ".xltm"):
        raise common.Refusal(f"{out.name}: the output must be a workbook (.xlsx or .xlsm)", key="out",
                             fix=f"give a file name ending in {src.suffix}")
    if out.suffix.lower() != src.suffix.lower():
        raise common.Refusal(f"{out.name}: the output has another extension than {src.name}", key="out",
                             fix=f"give a file name ending in {src.suffix} (a change of format can drop parts)")
    if os.path.normcase(str(out.resolve())) == os.path.normcase(str(src.resolve())):
        raise common.Refusal(f"{out.name} is the workbook itself", key="out",
                             fix="use --in-place to replace the original (a .bak copy is kept), or give another -o")
    return out


def _flag_value(cell: Any) -> bool:
    """A check cell that can take the check format: it holds 0 or 1 (or TRUE/FALSE), or, without a cached value,
    its formula is a flag (=--(...), =N(...), =IF(...), AND, OR, NOT) with no text literal (a formula that can
    show "OK" or "ERROR" is not a 0/1 flag)."""
    v = cell.cached if cell.formula is not None else cell.value
    if isinstance(v, bool):
        return True
    if isinstance(v, (int, float)):
        return float(v) in (0.0, 1.0)
    if v is None and cell.formula is not None:
        return bool(_FLAG_FORMULA_RE.match(cell.formula)) and '"' not in cell.formula
    return False


def _attributes(number_formats: bool, borders: bool, align: bool) -> tuple[str, ...]:
    from . import styles
    attrs = list(styles.THEME_ATTRIBUTES)
    if number_formats:
        attrs.append("number_format")
    if borders:
        attrs.append("border")
    if align:
        attrs.append("align")
    return tuple(attrs)


def style_attributes(d: Any) -> dict[str, set[str]]:
    """v11 round 1 (W1), round 2 (R1): cell type -> the attributes beyond THEME_ATTRIBUTES that ANY style of the
    dictionary may set: "border" for a cell type whose border some style sets, "number_format" for a cell type whose
    number-format key some style sets (bw: check, alert). theme writes these, with the applied style's resolved
    values (its own or the base values it keeps), whenever a style is applied, without --borders or
    --number-formats, so the result does not depend on the look the workbook had before (bw boxes are removed by
    maximus). {} without a style."""
    if not getattr(d, "style_name", None):
        return {}
    out: dict[str, set[str]] = {}
    keys: set[str] = set()
    for st in (d.data.get("styles") or {}).values():
        st_set = (st or {}).get("set") or {}
        for ct, attrs in (st_set.get("cell_types") or {}).items():
            if isinstance(attrs, dict) and "border" in attrs:
                out.setdefault(ct, set()).add("border")
        keys |= set(st_set.get("number_formats") or {})
    if keys:
        for ct, spec in (d.data.get("cell_types") or {}).items():
            nf = (spec.get("number_format") or {}).get("value") if isinstance(spec, dict) else None
            if nf in keys:
                out.setdefault(ct, set()).add("number_format")
    return out


def merged_top_left(info: Any) -> set[tuple[str, str]]:
    """v11 round 1 (W2): (sheet, cell) of the first cell of every merged range; theme never changes their
    alignment, so a merged heading stays centred."""
    from . import common
    out: set[tuple[str, str]] = set()
    for s in info.sheets:
        for rng in getattr(s, "merged", None) or []:
            try:
                c1, r1, _c2, _r2 = common.range_bounds(str(rng))
            except (common.RotmError, ValueError, TypeError):
                continue
            out.add((s.name, f"{common.col_letter(c1)}{r1}"))
    return out


def raw_format_keys(manifest: dict[str, Any] | None, d: Any) -> dict[tuple[str, int], str]:
    """(raw sheet, column number) -> number-format key of its raw cells (v2, J-1): the key the raw sheet's
    manifest entry records for the column ("formats", written by build), else the column type's default
    (dictionary.format_for_column_type). The same expectation as audit's S-NUMFMT. {} without a manifest."""
    from . import common
    out: dict[tuple[str, int], str] = {}
    for entry in (manifest or {}).get("sheets", []) or []:
        if not isinstance(entry, dict) or entry.get("type") != "raw" or not entry.get("types"):
            continue
        built = entry.get("formats") if isinstance(entry.get("formats"), list) else []
        for i, col_type in enumerate(entry["types"]):
            key = built[i] if i < len(built) and isinstance(built[i], str) and built[i] else None
            try:
                key = key or d.format_for_column_type(col_type)
                d.number_format(key)
            except common.RotmError:
                continue
            out[(str(entry.get("name")), i + 1)] = key
    return out


def _targets(info: Any, d: Any, plan: dict[str, Any], types: dict[tuple[str, str], str],
             attributes: tuple[str, ...], report: Any,
             band: dict[str, list[tuple[int, int]]] | None = None,
             total_fill: dict[str, dict[tuple[int, int], str]] | None = None) -> list[_Target]:
    """Every typed cell with the look it gets. v12: on the cells the total fill colours (`total_fill`, sheet ->
    {(row, col): hex}, styles.manifest_total_fill) the expected fill is the total-fill colour; on every other cell
    the cell type's own, so a total fill theme turns off is removed."""
    from . import styles
    out: list[_Target] = []
    skipped: dict[str, list[str]] = {}
    extra = style_attributes(d)                  # v11 round 1 (W1)
    keep_align = merged_top_left(info)           # v11 round 1 (W2)
    raw_keys = raw_format_keys(info.manifest, d) if "number_format" in attributes else {}
    for s in info.sheets:
        sp = plan.get(s.name)
        if sp is None:
            continue
        for cell in s.iter_cells():
            t = types.get((s.name, cell.coord))
            if t is None:
                continue
            attrs = attributes + tuple(a for a in ("number_format", "border")
                                       if a in extra.get(t, ()) and a not in attributes)
            if (s.name, cell.coord) in keep_align:
                attrs = tuple(a for a in attrs if a != "align")
            # v11 round 1 (W1), only for the number format a style requires (not --number-formats, which keeps its
            # 0.10.2 rule): in a built workbook (manifest) a formula with no cached value is one of build's 0/1 flags
            # or a link to one, and a text constant (the cover legend's "Sample") shows the same under any
            # three-section check format; a number other than 0 or 1 still keeps its format
            # round 2 (R3): also when --number-formats is given with a style; without a style the 0.10.2 rule holds
            trusted = (info.manifest is not None and "number_format" in extra.get(t, ())
                       and ((cell.formula is not None and cell.cached is None)
                            or (cell.formula is None and isinstance(cell.value, str))))
            if "number_format" in attrs and t in ("check", "master_check") and not trusted \
                    and not _flag_value(cell):
                attrs = tuple(a for a in attrs if a != "number_format")
                skipped.setdefault(s.name, []).append(cell.coord)
            key = raw_keys.get((s.name, cell.col)) if t == "raw" and cell.row >= 2 else None
            exp = styles.expected_style(d, t, sheet_size=sp.size, format_key=key)
            tf = (total_fill or {}).get(s.name, {}).get((cell.row, cell.col))
            if tf is not None:
                exp = styles.with_fill(exp, tf)               # v12: the total fill
            changed = tuple(m.attribute for m in styles.mismatches(cell, exp, attributes=attrs))
            out.append(_Target(s.name, cell.coord, cell.row, cell.col, t, exp, attrs, tuple(dict.fromkeys(changed)),
                               cell.value, key))
    out += _empty_typed_targets(info, d, plan, attributes, extra, band, total_fill)   # v11b; v11c band cells
    for sheet, coords in skipped.items():
        report.info("T-NUMFMT-SKIPPED", f"{len(coords)} check cells hold a value other than 0 or 1, so they keep "
                    "their number format", "convert the check to a 0/1 flag (checks.md), then run theme again",
                    sheet=sheet, cell=coords[0], count=len(coords), cells=coords[:20])
    return out


def _band_additions(info: Any, d: Any, plan: dict[str, Any]) -> dict[str, list[tuple[int, int]]]:
    """v11c (slice 2): with a look whose heading has a fill (styles.has_band), the band cells a fresh build in that
    look writes and the manifest does not yet record (a workbook built in another look), per sheet, by the rule
    build uses (styles.band_cells) on the manifest's cell types and merged ranges. A coordinate that holds a value
    is left alone (build never writes a band cell over a cell). Sheets of type raw and helpers get no band.
    Without a manifest: {} (theme_workbook then applies the look without the band, styles.without_band)."""
    from . import styles
    from . import manifest as mmod
    if not styles.has_band(d) or not info.manifest:
        return {}
    import warnings

    import openpyxl
    sheet_types = {str(e.get("name")): e.get("type") for e in info.manifest.get("sheets", []) or []
                   if isinstance(e, dict)}
    merged_all = (info.manifest.get("layout") or {}).get("merged") or {}
    out: dict[str, list[tuple[int, int]]] = {}
    wb = None
    for s in info.sheets:
        if s.name not in plan or sheet_types.get(s.name) in styles.BAND_SKIP_SHEET_TYPES:
            continue
        ranges = mmod.cell_type_ranges(info.manifest, s.name)
        if not ranges:
            continue
        if wb is None:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                wb = openpyxl.load_workbook(info.path)
        types = styles.expand_type_ranges(ranges)
        # v11c T3-5: the one function build uses, on the same coordinates (the manifest's), so they cannot differ
        band = styles.sheet_band_cells(wb[s.name], types, merged_all.get(s.name) or [], d, plan[s.name].size)
        new = [(r, c) for (r, c) in band if (r, c) not in types and (r, c) not in s.cells]
        if new:
            out[s.name] = new
    return out


def _empty_typed_targets(info: Any, d: Any, plan: dict[str, Any], attributes: tuple[str, ...],
                         extra: dict[str, set[str]],
                         band: dict[str, list[tuple[int, int]]] | None = None,
                         total_fill: dict[str, dict[tuple[int, int], str]] | None = None) -> list[_Target]:
    """v11b: with a style applied to a built workbook, the cells build styled but left empty (the cover legend's
    blank header and unit cells, a blank header cell of a notes table) are restyled too, with the cell type the
    manifest records for them, so that nothing of the earlier style stays on them. Typed cells are classified from
    their content (classify); an empty cell has no content, so its type comes from the manifest only. Without a
    style or without a manifest: [] (the 0.10.2 behaviour, empty cells are not touched)."""
    if not info.manifest:
        return []
    from . import common, styles
    from . import manifest as mmod
    wanted: dict[str, list[tuple[int, int, str]]] = {}
    band_keys: set[tuple[str, int, int]] = set()      # v11c T3-4: band cells keep the heading's alignment
    for s in info.sheets:
        if s.name not in plan:
            continue
        all_types = styles.expand_type_ranges(mmod.cell_type_ranges(info.manifest, s.name))
        cells: dict[tuple[int, int], str] = {}
        for (r, c), ctype in all_types.items():
            if (r, c) in s.cells:
                continue
            band_cell = ctype == "heading" and c > styles.BAND_LABEL_COL                 and all_types.get((r, styles.BAND_LABEL_COL)) == "heading"
            if band_cell:
                band_keys.add((s.name, r, c))
            # v11b: with a style, every empty typed cell; v11c T3-6: without one, the band cells still, so that a
            # restyle away from a band look leaves no band fill
            if getattr(d, "style_name", None) or band_cell:
                cells[(r, c)] = ctype
        for r, c in (band or {}).get(s.name, []):     # v11c (slice 2): new band cells, typed heading
            cells[(r, c)] = "heading"
            band_keys.add((s.name, r, c))
        if cells:
            wanted[s.name] = [(r, c, t) for (r, c), t in sorted(cells.items())]
    if not wanted:
        return []
    import warnings

    import openpyxl

    from . import workbook
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(info.path)
    palette = workbook.theme_palette(getattr(wb, "loaded_theme", None))
    indexed = list(wb._colors) if getattr(wb, "_colors", None) else None
    out: list[_Target] = []
    for name, cells in wanted.items():
        ws = wb[name]
        sp = plan[name]
        for r, c, ctype in cells:
            if ctype not in d.cell_types():
                continue
            cell = ws._cells.get((r, c))
            if cell is not None and cell.value is not None:
                continue                                  # not empty after all
            coord = f"{common.col_letter(c)}{r}"
            # v11b pass 2 (R4): a typed coordinate the sheet no longer holds (build stores every typed cell) is
            # read with the look of a new cell and restyled like the others
            src_cell = cell if cell is not None else ws.cell(row=r, column=c)
            ci = workbook.CellInfo(sheet=name, coord=coord, row=r, col=c, value=None, formula=None)
            for k, v in workbook._style_attrs(src_cell, palette, indexed).items():
                setattr(ci, k, v)
            # an empty cell shows nothing under any number format, so the style's formats are always written
            attrs = attributes + tuple(a for a in ("number_format", "border")
                                       if a in extra.get(ctype, ()) and a not in attributes)
            if (name, r, c) not in band_keys:
                attrs = tuple(a for a in attrs if a != "align")
            elif "align" not in attrs:
                attrs = attrs + ("align",)                # v11c T3-4: as a fresh build aligns a band cell
            exp = styles.expected_style(d, ctype, sheet_size=sp.size)
            tf = (total_fill or {}).get(name, {}).get((r, c))
            if tf is not None:
                exp = styles.with_fill(exp, tf)               # v12: the total fill
            changed = tuple(dict.fromkeys(m.attribute for m in styles.mismatches(ci, exp, attributes=attrs)))
            out.append(_Target(name, coord, r, c, ctype, exp, attrs, changed, None, None))
    try:
        wb.close()
    except Exception:  # noqa: BLE001
        pass
    return out


def _cover_texts(info: Any, plan: dict[str, Any], d: Any, report: Any) -> dict[tuple[str, str], str]:
    """v11b fix pass (F2), pass 2 (R1), pass 3 (S1): with a style applied to a workbook the plugin built, the two
    cover texts that name the style (the legend heading and the Build record's Dictionary line) are set to the
    text build writes for the new state. A cell is changed only when its text equals exactly the text build wrote
    for the state the manifest records (its style or none, its applied overrides), computed by build's own
    functions, and only in build's own place: the legend in column B, typed heading in the manifest, above build's
    header row (B "Cell type", D "Looks like", E "Meaning"); the Dictionary line in column E of the row labelled
    "Dictionary" right below the row labelled "Specification". No pattern, no search for a phrase. When either
    text is not found exactly once, nothing on the cover is changed and the report says so (T-COVER-STYLE).
    Returns (sheet, cell) -> new text for the texts that change."""
    if not getattr(d, "style_name", None) or not info.manifest:
        return {}
    from openpyxl.utils.cell import get_column_letter

    from . import build
    from . import dictionary as dict_mod
    from . import manifest as mmod
    old_style = dict_mod.manifest_style(info.manifest)
    old_applied = info.manifest.get("dictionary_applied")
    old_applied = list(old_applied) if isinstance(old_applied, list) else []
    old_legend = build.cover_legend_text(old_style)
    old_line = build.dictionary_line_text(d.data, old_style, old_applied)
    new_legend = build.cover_legend_text(d.style_name)
    new_line = build.dictionary_line_text(d.data, d.style_name, list(d.applied))
    label, value = 2, 5                                    # build.LABEL_COL and build.FIRST_VALUE_COL + 1
    covers = [name for name, sp in plan.items() if sp.sheet_type == "cover"]
    sheets = {s.name: s for s in info.sheets}
    legends: list[tuple[str, str]] = []
    lines: list[tuple[str, str]] = []
    for name in covers:
        s = sheets.get(name)
        if s is None:
            continue
        text = {(c.row, c.col): c.value for c in s.iter_cells() if c.formula is None and isinstance(c.value, str)}
        ranges = mmod.cell_type_ranges(info.manifest, name)
        for (row, col), v in text.items():
            if col != label:
                continue
            if (v == old_legend and mmod.cell_type_at(ranges, row, col) == "heading"
                    and text.get((row + 1, label)) == "Cell type" and text.get((row + 1, 4)) == "Looks like"
                    and text.get((row + 1, value)) == "Meaning"):
                legends.append((name, f"{get_column_letter(label)}{row}"))
            elif (v == "Dictionary" and text.get((row - 1, label)) == "Specification"
                    and text.get((row, value)) == old_line):
                lines.append((name, f"{get_column_letter(value)}{row}"))
    if len(legends) != 1 or len(lines) != 1:
        report.warning("T-COVER-STYLE", f"the cover texts that name the style were not found once each with the "
                       f"text build wrote (legend heading {old_legend!r}: {len(legends)}; Dictionary line "
                       f"{old_line!r}: {len(lines)}), so the cover was not changed and may still name another "
                       f"style than {d.style_name}",
                       "rebuild the workbook (rotm.py build <model> --style " + d.style_name + ")")
        return {}
    out: dict[tuple[str, str], str] = {}
    if old_legend != new_legend:
        out[legends[0]] = new_legend
    if old_line != new_line:
        out[lines[0]] = new_line
    return out


def _named_changes(path: Path, d: Any, manifest: dict[str, Any] | None) -> dict[str, Any]:
    """v11b fix pass (F1): the plugin's named styles of a built workbook that differ from a fresh build with `d`
    (name -> expected NamedStyle); {} for a workbook without a manifest or without the plugin's named styles."""
    if not manifest:
        return {}
    import warnings
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            if b'name="' + styles_prefix().encode() not in z.read("xl/styles.xml"):
                return {}
    except (OSError, KeyError, zipfile.BadZipFile):
        return {}
    import openpyxl

    from . import styles
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path)
    try:
        return styles.named_style_differences(wb, d)
    finally:
        try:
            wb.close()
        except Exception:  # noqa: BLE001
            pass


def _v11_named_migrations(path: Path, d: Any, named: dict[str, Any]) -> list[str]:
    """v12 fix r1 (F5): the names in `named` that styles.migratable_v11_named_styles accepts."""
    import warnings

    import openpyxl

    from . import styles
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path)
    try:
        return styles.migratable_v11_named_styles(wb, d, list(named))
    finally:
        try:
            wb.close()
        except Exception:  # noqa: BLE001
            pass


def styles_prefix() -> str:
    from . import styles
    return styles.NAMED_STYLE_PREFIX


def _named_ops(named: dict[str, Any]) -> list[dict[str, Any]]:
    """The Excel operations that give each named style in `named` its expected definition (F1, Excel path)."""
    from . import styles
    ops = []
    for name, ns in sorted(named.items()):
        f = ns.font
        color = styles._color_signature(f.color)
        fill = styles._color_signature(ns.fill.fgColor) if ns.fill.fill_type else None
        border = {}
        for side in styles.SIDES:
            sd = getattr(ns.border, side, None) if ns.border is not None else None     # v11b pass 2 (R2)
            border[side] = ({"style": sd.style, "color": styles._color_signature(sd.color)}
                            if sd is not None and sd.style else "none")
        ops.append({"op": "named_style", "name": name,
                    "font": {"name": f.name, "size": float(f.sz), "bold": bool(f.b), "italic": bool(f.i),
                             "color": color if isinstance(color, str) else None},
                    "fill": fill if isinstance(fill, str) else None,
                    "number_format": ns.number_format or "General", "border": border})
    return ops


def _read_cells(path: Path, keys: Sequence[tuple[str, str]]) -> dict[tuple[str, str], Any]:
    """workbook.CellInfo of the given cells, empty ones included (v11b fix pass, F4: the check that confirms a
    restyle reads the empty typed cells too); a cell the file does not hold is read as a new cell (pass 2, R4)."""
    import warnings

    import openpyxl

    from . import common, workbook
    if not keys:
        return {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path)
    palette = workbook.theme_palette(getattr(wb, "loaded_theme", None))
    indexed = list(wb._colors) if getattr(wb, "_colors", None) else None
    out: dict[tuple[str, str], Any] = {}
    for sheet, coord in keys:
        if sheet not in wb.sheetnames:
            continue
        cnum, row = common.split_cell(coord)
        cell = wb[sheet]._cells.get((row, cnum))
        if cell is None:
            # v11b pass 2 (R4): a typed cell the file does not hold is read with the look of a new cell, so a
            # missing cell still counts as a difference
            cell = wb[sheet].cell(row=row, column=cnum)
        ci = workbook.CellInfo(sheet=sheet, coord=coord, row=row, col=cnum, value=cell.value, formula=None)
        for k, v in workbook._style_attrs(cell, palette, indexed).items():
            setattr(ci, k, v)
        out[(sheet, coord)] = ci
    try:
        wb.close()
    except Exception:  # noqa: BLE001
        pass
    return out


def _refuse_partial_style(d: Any, targets: list[Any]) -> None:
    """v11 round 1 (W1): a style whose number format cannot be written on some check cells (they hold a value other
    than 0 or 1) cannot be applied whole: refused, nothing written."""
    from . import common
    extra = style_attributes(d)
    short = [t for t in targets
             if "number_format" in extra.get(t.cell_type, ()) and "number_format" not in t.attributes]
    if not short:
        return
    # round 2 (R3): say what is the case: a formula with no saved value, or a value other than 0 or 1
    unsaved = [f"{t.sheet}!{t.coord}" for t in short if isinstance(t.value, str) and t.value.startswith("=")]
    other = [f"{t.sheet}!{t.coord}" for t in short if f"{t.sheet}!{t.coord}" not in unsaved]
    parts, fixes = [], []
    if unsaved:
        parts.append(f"{len(unsaved)} check cells hold a formula with no saved value, so theme cannot see whether "
                     f"it gives 0 or 1 (first: {unsaved[0]})")
        fixes.append("open and save the workbook in Excel (or run rotm.py check on a model folder) so the values are "
                     "saved")
    if other:
        parts.append(f"{len(other)} check cells hold a value other than 0 or 1 (first: {other[0]})")
        fixes.append("convert those checks to 0/1 flags (checks.md)")
    raise common.Refusal(f"style {d.style_name} sets the number format of check cells, and "
                         + "; ".join(parts) + ", so the style cannot be applied whole; nothing was written",
                         fix="; ".join(fixes) + ", then run theme again")


def _excel_ops(targets: list[_Target], d: Any, plan: dict[str, Any]) -> list[dict[str, Any]]:
    from . import styles
    groups: dict[tuple[Any, ...], list[tuple[int, int]]] = {}
    specs: dict[tuple[Any, ...], dict[str, Any]] = {}
    for t in targets:
        if not t.changed:
            continue
        spec = styles.style_spec(d, t.cell_type, size=plan[t.sheet].size, format_key=t.format_key, value=t.value,
                                 attributes=t.attributes)
        if "fill" in spec:
            # v12 fix r1 (F2): the fill of the target's resolved look (the total fill on a total
            # cell it colours), as the openpyxl writer applies it
            spec["fill"] = t.expected.get("fill")
        key = (t.sheet, repr(sorted(spec.items())))
        groups.setdefault(key, []).append((t.row, t.col))
        specs[key] = spec
    # v11b fix pass: Excel treats the edge two cells share as one line, so clearing the top of a cell also clears
    # the bottom rule of the cell above. The sides with no border are therefore cleared first, for every range,
    # and the drawn sides set after them, so that no clear undoes a rule set earlier.
    clears, ops = [], []
    for key, cells in groups.items():
        ranges = compress_ranges(cells)
        spec = dict(specs[key])
        border = spec.pop("border", None)
        if border is not None:
            none = {side: "none" for side, v in border.items() if v == "none"}
            drawn = {side: v for side, v in border.items() if v != "none"}
            if none:
                clears.append({"op": "style", "sheet": key[0], "ranges": ranges, "border": none})
            if drawn:
                spec["border"] = drawn
        if spec:
            ops.append({"op": "style", "sheet": key[0], "ranges": ranges, **spec})
    return clears + ops


def _write_openpyxl(src: Path, dest: Path, targets: list[_Target], plan: dict[str, Any], d: Any,
                    views: bool, named: dict[str, Any] | None = None,
                    cover: dict[tuple[str, str], str] | None = None,
                    band: dict[str, list[tuple[int, int]]] | None = None) -> None:
    import warnings

    import openpyxl

    from . import styles
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(src)
    # v11c T4-2: a new band cell gets the named cell style a fresh build gives it ("rotm heading"), then its look
    new_band = {(sheet, r, c) for sheet, cells in (band or {}).items() for r, c in cells}
    heading_style = styles.named_style_name("heading")
    for t in targets:
        if (t.sheet, t.row, t.col) in new_band and heading_style in wb.named_styles:
            wb[t.sheet][t.coord].style = heading_style
        if t.changed:
            styles.apply_attributes(wb[t.sheet][t.coord], t.expected, attributes=t.attributes)
    # v11b fix pass (F1): the plugin's named styles get the definition a fresh build gives them; the cells keep
    # their own formats (a cell's look does not come from its named style)
    for ns in wb._named_styles:
        want = (named or {}).get(ns.name)
        if want is None:
            continue
        for attr in ("font", "fill", "border", "alignment", "number_format", "protection"):
            setattr(ns, attr, getattr(want, attr))
        ns.bind(wb)
    # v11b fix pass (F2): the two cover texts that name the style; nothing else of the cell changes
    for (sheet, coord), text in (cover or {}).items():
        wb[sheet][coord].value = text
    if views:
        for name, sp in plan.items():
            view = d.sheet_view(sp.sheet_type)
            ws = wb[name]
            ws.sheet_view.showGridLines = bool(view["gridlines"])
            ws.sheet_view.zoomScale = int(view["zoom"])
    wb.save(dest)


def _settle_with_excel(src: Path, candidate: Path, diffs: list[Any], report: Any) -> list[Any]:
    """Conditional-format and data-validation counts as openpyxl reads them can differ between a file written by
    another program and the same file saved by Excel: Excel merges duplicate rules when it opens a file (seen on
    a foreign copy on 2026-11-25: openpyxl counted 23 rules, Excel 19, and a plain Excel re-save also held 19).
    Such differences are settled with Excel's own inventory of both files: equal there, the difference is dropped
    with a note; different there, it stays."""
    from . import common, excel
    kinds = {"cf": "format_conditions", "dv": "validation_cells"}
    pending = [x for x in diffs if x.kind in kinds]
    if not pending:
        return diffs
    try:
        inv_before = {s.get("name"): s for s in excel.inventory(src).get("sheets", [])}
        inv_after = {s.get("name"): s for s in excel.inventory(candidate).get("sheets", [])}
    except common.ExcelBusy:
        raise
    except common.RotmError as exc:
        report.note(f"conditional-format and validation counts were not checked with Excel: {exc.message}")
        return diffs
    kept = [x for x in diffs if x.kind not in kinds]
    for x in pending:
        key = kinds[x.kind]
        b = (inv_before.get(x.sheet) or {}).get(key)
        a = (inv_after.get(x.sheet) or {}).get(key)
        if b is not None and b == a:
            report.note(f"sheet '{x.sheet}': openpyxl reads {x.before} {x.kind} entries in the original and {x.after} "
                        f"in the result; Excel reads {b} {key.replace('_', ' ')} in both (Excel merges duplicate "
                        "rules when it opens a file), so nothing was lost")
        else:
            x.message += f" (Excel's own count: {b} before, {a} after)"
            kept.append(x)
    return kept


def _report_differences(report: Any, diffs: list[Any], when: str) -> None:
    for diff in diffs[:200]:
        report.error("T-UNINTENDED", f"{when}: {diff.message}",
                     "nothing was written; report this workbook (theme must change styles only)",
                     sheet=diff.sheet, cell=diff.cell, data={"kind": diff.kind})
    if len(diffs) > 200:
        report.note(f"{len(diffs) - 200} more differences were found and not listed")


def _verify_by_recalc(src: Path, candidate: Path, work: Path, report: Any,
                      calc_tolerance: float | None = None, intended: Any = None) -> tuple[bool, Path | None]:
    """Recalculate copies of the original and of the candidate in Excel and compare them under the one
    preservation rule (compat.preserved: formulas and typed values exactly, calculated values within
    `calc_tolerance`, cells that hold a volatile function or depend on one left out of the value comparison and
    counted). Returns (passed, the recalculated candidate copy) or (True, None) when the comparison could not
    run."""
    from . import common, compat, excel, workbook
    tolerance = compat.check_calc_tolerance(calc_tolerance)
    before = work / f"before{src.suffix}"
    after = work / f"after{src.suffix}"
    shutil.copy2(src, before)
    shutil.copy2(candidate, after)
    try:
        r1 = excel.recalc(before, save=True)
        r2 = excel.recalc(after, save=True)
    except common.ExcelBusy:
        raise
    except common.RotmError as exc:
        report.warning("T-NOT-VERIFIED", f"values were not compared after recalculation: {exc.message}",
                       "open both files in Excel and compare, or run theme again when Excel works")
        return True, None
    if not (r1.ok and r2.ok):
        why = "; ".join(r1.errors + r2.errors) or "the Excel job did not finish"
        report.warning("T-NOT-VERIFIED", f"values were not compared after recalculation: {why}",
                       "open both files in Excel and compare, or run theme again when Excel works")
        return True, None
    sb = workbook.snapshot(before)
    sa = workbook.snapshot(after)
    report.note("both the original and the result were recalculated in Excel (copies) and compared")
    diffs = compat.preserved(sb, sa, intended or workbook.Intended(kind="styles_only"), calc_tolerance=tolerance,
                             report=report)
    if diffs:
        _report_differences(report, diffs, "after recalculation in Excel")
        return False, None
    report.verified["recalculated"] = True
    return True, after


_FACING = {"top": ("bottom", -1, 0), "bottom": ("top", 1, 0), "left": ("right", 0, -1), "right": ("left", 0, 1)}


def _line(side: Any) -> tuple[Any, Any] | None:
    """(style, RRGGBB) of an openpyxl Side, or None when it draws nothing."""
    if side is None or side.style is None:
        return None
    rgb = getattr(side.color, "rgb", None) if side.color is not None else None
    return side.style, (rgb[-6:].upper() if isinstance(rgb, str) else None)


def _shared_edge_holds(ws: Any, coord: str, t: Any, by_key: dict[tuple[str, str], Any]) -> bool:
    """v11b fix pass: Excel keeps one record for the line two cells share, held by the cell that set it last, so
    the cell beside it reads as having no line there. A border difference holds when every differing side is
    drawn as expected by the facing side of the neighbour (or a side drawn here is the neighbour's expected line).
    """
    from openpyxl.utils.cell import coordinate_from_string, column_index_from_string, get_column_letter
    from . import styles
    want_all = (t.expected or {}).get("border") or {}
    col_letter, row = coordinate_from_string(coord)
    col = column_index_from_string(col_letter)
    cell = ws[coord]
    for side in styles.SIDES:
        w = want_all.get(side)
        want = (w["style"], str(w["color"]).upper()) if w else None
        got = _line(getattr(cell.border, side))
        if got == want:
            continue
        facing, dr, dc = _FACING[side]
        if row + dr < 1 or col + dc < 1:
            return False
        ncoord = f"{get_column_letter(col + dc)}{row + dr}"
        if want is not None and got is None:
            if _line(getattr(ws[ncoord].border, facing)) != want:
                return False
        elif want is None and got is not None:
            nt = by_key.get((ws.title, ncoord))
            nw = ((nt.expected or {}).get("border") or {}).get(facing) if nt is not None else None
            if nw is None or (nw["style"], str(nw["color"]).upper()) != got:
                return False
        else:
            return False
    return True


def _residual(path: Path, d: Any, plan: dict[str, Any], types: dict[tuple[str, str], str],
              targets: list[_Target], raw_sheets: set[str] | None, manifest: dict[str, Any] | None,
              report: Any) -> int:
    """Compare the written copy with the dictionary again (the original's manifest, because the working copy has
    no sidecar); returns the number of cells that still differ."""
    from . import classify, styles, workbook
    info = workbook.open_workbook(path)
    new_types = classify.classify_workbook(info, manifest, raw_sheets=raw_sheets)
    by_key = {(t.sheet, t.coord): t for t in targets}
    moved: dict[str, list[str]] = {}
    left: dict[tuple[str, str], list[str]] = {}
    seen: set[tuple[str, str]] = set()
    loaded: list[Any] = []

    def _edge_ok(sheet: str, coord: str, t: Any) -> bool:
        if not loaded:
            import warnings
            import openpyxl
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                loaded.append(openpyxl.load_workbook(path))
        return _shared_edge_holds(loaded[0][sheet], coord, t, by_key)

    for s in info.sheets:
        sp = plan.get(s.name)
        if sp is None:
            continue
        for cell in s.iter_cells():
            key = (s.name, cell.coord)
            t = by_key.get(key)
            if t is None:
                continue
            seen.add(key)
            if new_types.get(key) != types.get(key):
                moved.setdefault(s.name, []).append(cell.coord)
            exp = t.expected      # the look _targets gave it (v12: with the total fill where it applies)
            for m in styles.mismatches(cell, exp, attributes=t.attributes):
                if m.attribute == "border" and _edge_ok(s.name, cell.coord, t):
                    continue
                left.setdefault((s.name, m.attribute), []).append(cell.coord)
    # v11b fix pass (F4): the empty cells theme styled (a cell type in the manifest) are read too; the iterator
    # above holds only cells with a value
    rest = [k for k in by_key if k not in seen and k[0] in plan]
    for key, cell in _read_cells(path, rest).items():
        t = by_key[key]
        exp = t.expected
        for m in styles.mismatches(cell, exp, attributes=t.attributes):
            if m.attribute == "border" and _edge_ok(key[0], key[1], t):
                continue
            left.setdefault((key[0], m.attribute), []).append(key[1])
    # v11b fix pass (F1): the plugin's named styles
    for name in sorted(_named_changes(path, d, manifest)):
        left.setdefault(("(named styles)", "named style"), []).append(name)
    # v11c release pass (R5): the band, by the one check audit's S-BAND uses
    from . import audit
    for (sheet, _row), coords in audit.band_gaps(path, manifest, d,
                                                 lambda n: plan[n].size if n in plan else None).items():
        left.setdefault((sheet, "band"), []).extend(coords)
    for sheet, coords in moved.items():
        report.warning("T-RECLASSIFIED", f"{len(coords)} cells get another cell type when the result is read again",
                       "report this workbook: the classifier must not depend on styles", sheet=sheet,
                       cell=coords[0], count=len(coords), cells=coords[:20])
    for (sheet, attr), coords in left.items():
        report.warning("T-RESIDUAL", f"{len(coords)} cells still differ from the dictionary in {attr} after theme",
                       "open the cells in Excel to see what holds the old look (a cell style, rich text or a "
                       "protected sheet), then run theme again", sheet=sheet, cell=coords[0], count=len(coords),
                       cells=coords[:20], data={"attribute": attr})
    return sum(len(v) for v in left.values())


def _place(source: Path, dest: Path) -> None:
    """Copy `source` next to `dest` and replace `dest` atomically."""
    from . import common
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        shutil.copy2(source, part)
        os.replace(part, dest)
    except PermissionError:
        if part.exists():
            part.unlink()
        raise common.Refusal(f"{dest.name} cannot be written (it is open in Excel or read-only)",
                             fix="close it in Excel, or give another output with -o") from None


def _place_keeping(source: Path, dest: Path, previous: Path | None) -> None:
    """_place; the kept copy of the earlier file is removed when placing fails (the earlier file is then unchanged)."""
    try:
        _place(source, dest)
    except BaseException:
        if previous is not None and previous.exists():
            previous.unlink()
        raise


def _keep_previous(dest: Path) -> Path | None:
    """v11b pass 3 (S2): a copy of a file already at the output path, kept until the new manifest is written, so
    that a failure can put the earlier workbook back beside its earlier manifest; None when no file was there."""
    if not dest.exists():
        return None
    # v11b pass 3 (T1): a unique name created in the same folder, so no file of the user's is overwritten or deleted
    fd, name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".rotm_prev", dir=dest.parent)
    os.close(fd)
    keep = Path(name)
    try:
        shutil.copy2(dest, keep)
    except BaseException:
        keep.unlink(missing_ok=True)
        raise
    return keep


def _update_model(src: Path, dest: Path, d: Any, info: Any, report: Any, changed: int,
                  style_whole: bool = True, previous: Path | None = None,
                  band: dict[str, list[tuple[int, int]]] | None = None,
                  total_layout: dict[str, Any] | None = None) -> None:
    """Manifest beside the result (dictionary fields) and reports/status.json when the result is in a model folder.
    v12: `total_layout` ({"total_fill": mode, "total_fill_color": preset or None}, given when theme was given
    --total-fill, --no-total-fill or --total-fill-color) is written into the manifest's layout."""
    from . import common, manifest, modelfolder
    if info.manifest is not None:
        data = dict(info.manifest)
        data["workbook"] = dest.name
        data["dictionary_sha256"] = d.sha256
        data["dictionary_applied"] = list(d.applied)
        if band:
            # v11c (slice 2): the band cells theme added are typed cells from now on, as in a fresh build
            ct = {k: list(v) for k, v in (data.get("cell_types") or {}).items()}
            for sheet, coords in band.items():
                ct.setdefault(sheet, []).extend([rng, "heading"] for rng in compress_ranges(coords))
            data["cell_types"] = ct
        if total_layout is not None:
            data["layout"] = {**(data.get("layout") or {}), **total_layout}   # v12: read by the next audit
        if getattr(d, "style_name", None) and style_whole:
            data["style"] = d.style_name           # v11: the style theme applied, read by the next audit
        elif getattr(d, "style_name", None):
            data.pop("style", None)                # v11 round 1: a style not applied whole is not recorded
            report.warning("T-STYLE-PARTIAL", f"style {d.style_name} was not applied to every cell (see T-RESIDUAL), "
                           "so the manifest does not name it", "fix the cells T-RESIDUAL names, then run theme again")
        else:
            data.pop("style", None)
        data["updated_at"] = common.now_iso()
        try:
            manifest.write_manifest(dest, data)
            report.note(f"manifest {manifest.manifest_path(dest).name} written (dictionary fields updated)")
        except (common.RotmError, OSError) as exc:
            # v11b pass 2 (R3), pass 3 (S2): a copy is never left without its manifest, and a manifest is never
            # left without its workbook: the folder keeps the earlier pair (the file that was at the output path
            # is put back) or, when there was none, the new copy is removed. A caught error is an error.
            why = exc.line() if isinstance(exc, common.RotmError) else str(exc)
            copy = Path(os.path.abspath(dest)) != Path(os.path.abspath(src))
            if copy:
                try:
                    if previous is not None:
                        os.replace(previous, dest)
                        previous = None
                        what = "the file that was at the output path was put back, beside its earlier manifest"
                    else:
                        dest.unlink()
                        what = "the copy was removed"
                    report.data["written"] = False
                except OSError as exc2:
                    if previous is not None:
                        # v11c release pass (R3): the earlier file stays in its recovery copy, which is kept
                        what = (f"the file that was at the output path could not be put back ({exc2}); it is kept "
                                f"in {previous}: copy it over {dest.name} by hand")
                        report.data["recovery_copy"] = str(previous)
                        previous = None
                    else:
                        what = f"the copy could not be removed ({exc2}); remove {dest.name} by hand"
            else:
                what = ("the workbook was written, its manifest still holds the earlier dictionary fields"
                        + (f" (backup: {Path(report.data['backup']).name})" if report.data.get("backup") else ""))
            report.error("T-MANIFEST", f"the manifest beside {dest.name} could not be written ({why}); {what}",
                         "make the folder writable (close the manifest in any editor), then run theme again")
            return
        finally:
            if previous is not None and previous.exists():
                previous.unlink()
    root = modelfolder.find_model_root(dest)
    if root is None:
        return
    try:
        modelfolder.record_step(root, str(dest), "theme", {
            "exit_code": report.exit_code, "sha256": common.file_sha256(dest), "input_sha256": info.sha256,
            "output_sha256": common.file_sha256(dest), "cells_changed": changed, "dictionary_sha256": d.sha256})
    except (common.RotmError, ValueError, OSError) as exc:
        report.note(f"status not recorded in reports/status.json: {exc}")


def _workbook_notes(info: Any, report: Any) -> None:
    for s in info.sheets:
        if s.cf_count:
            report.info("T-CF", f"{s.cf_count} conditional-format rules; they can draw colours the dictionary does "
                        "not define, and theme leaves them as they are",
                        "remove them in Excel when they only add colour (minimal colour, spec 1.2)", sheet=s.name)
    if info.package.rich_text:
        report.info("T-RICHTEXT", "some cells hold rich text (more than one font in one cell); theme gives each such "
                    "cell one font", "")
    _table_styles(info.path, report)


_TABLE_NAME_RE = re.compile(rb'<table\b[^>]*\bdisplayName="([^"]+)"')
_TABLE_STYLE_RE = re.compile(rb'<tableStyleInfo\b[^>]*\bname="([^"]+)"')


def _table_styles(path: Path, report: Any) -> None:
    """Excel tables with a table style (read from xl/tables/*.xml; theme leaves table styles as they are)."""
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not re.match(r"^xl/tables/table\d+\.xml$", name):
                    continue
                head = z.read(name)[:4096]
                style = _TABLE_STYLE_RE.search(head)
                if style:
                    table = _TABLE_NAME_RE.search(head)
                    label = table.group(1).decode("utf-8", "replace") if table else name
                    report.info("T-TABLESTYLE", f"table {label} uses the table style "
                                f"{style.group(1).decode('utf-8', 'replace')}, which draws banded colours the "
                                "dictionary does not define; theme does not change table styles",
                                "in Excel: Table Design > Table Styles > None (SYNTHESIS D8: table style None)")
    except (OSError, zipfile.BadZipFile, KeyError):
        return


# ----------------------------------------------------------------------------- the command

def theme_workbook(path: str | Path, *, out: str | Path | None = None, in_place: bool = False,
                   dictionary: Any = None, use: Sequence[str] = (), number_formats: bool = False,
                   borders: bool = False, views: bool = False, dry_run: bool = False,
                   strict: bool = False, align: bool = False, raw_sheets: Sequence[str] | None = None,
                   verify: bool | None = None, calc_tolerance: float | None = None,
                   style: str | None = None, total_fill: str | None = None,
                   total_fill_color: str | None = None) -> Any:
    """Returns a common.Report (data: cells changed per sheet and attribute; output path).
    `dictionary` is a lib.dictionary.Dictionary, a path of an override file, or None (the model folder's
    override when the workbook sits in a model folder, else the plugin dictionary). `style` (v11, --style): a
    whole look of the dictionary, applied before `use` and the override; without it the style the workbook's
    manifest records, else none. `verify` (default: when
    Excel is available) recalculates copies of both files in Excel before the value comparison.
    `calc_tolerance`: relative tolerance for calculated values in that comparison (default
    workbook.DEFAULT_CALC_TOLERANCE); typed values are compared exactly. v12: `total_fill` (--total-fill MODE, or
    "off" for --no-total-fill) and `total_fill_color` (--total-fill-color PRESET) set the total fill; without them
    the workbook keeps the total fill its manifest records, in the colour of the look theme applies (the preset
    recorded, else the look's built-in colour). A workbook without a manifest gets no total fill
    (T-TOTAL-FILL-NONE)."""
    from . import classify, common, compat, excel, workbook
    tolerance = compat.check_calc_tolerance(calc_tolerance)
    src = Path(os.path.abspath(common.native_path(path)))
    report = common.Report(command="theme", target=src.as_posix(), strict=strict)
    if in_place and out is not None:
        raise common.Refusal("give -o or --in-place, not both", key="out",
                             fix="-o writes a new file; --in-place replaces the workbook after keeping a .bak copy")
    info = workbook.open_workbook(src)
    from . import dictionary as dict_mod
    style_name = style if style is not None and str(style).strip() else dict_mod.manifest_style(info.manifest)
    d = _load_dictionary(src, dictionary, use, style_name)
    from . import styles as styles_mod
    no_band = styles_mod.has_band(d) and not info.manifest
    if no_band:
        # v11c (slice 2): no manifest, so no band can be placed; a filled heading cell alone would show white text
        # running over white cells. The heading gets no fill and the base heading font colour instead.
        d = styles_mod.without_band(d)
    dest = src if in_place else _check_out(src, Path(os.path.abspath(common.native_path(out))) if out is not None
                                           else _default_out(src))
    raw = set(raw_sheets or ())
    missing = sorted(raw - set(info.sheet_names))
    if missing:
        raise common.Refusal(f"--raw-sheets names no sheet of this workbook: {', '.join(missing)}", key="raw-sheets",
                             fix="give sheet names exactly as the tabs show them: " + ", ".join(info.sheet_names))
    plan = classify.plan_workbook(info, d, info.manifest, raw_sheets=raw or None)
    types = classify.classify_workbook(info, info.manifest, raw_sheets=raw or None)
    attributes = _attributes(number_formats, borders, align)
    band = _band_additions(info, d, plan)                  # v11c (slice 2)
    if no_band:
        report.warning("T-BAND-NONE", f"{'style ' + d.style_name if d.style_name else 'the dictionary'} draws "
                       "headings as a band across the sheet, which needs the manifest of a built model to know "
                       "where each band ends; this workbook has none, so headings get no fill and the base heading "
                       "font colour (dark text) instead of white text on one filled cell",
                       "to get the band, rebuild the model with rotm.py build --style; otherwise nothing to do")
    # v12: the total fill: the command line wins over the manifest's layout
    rec_mode, rec_preset = styles_mod.layout_total_fill(info.manifest)
    from . import schemas
    if total_fill is not None and total_fill not in schemas.TOTAL_FILL_MODES:
        raise common.Refusal(f"--total-fill: '{total_fill}' is not a total-fill mode", key="total-fill",
                             fix="use one of: " + ", ".join(schemas.TOTAL_FILL_MODES))
    tf_mode = total_fill if total_fill is not None else rec_mode
    tf_given = total_fill_color is not None and bool(str(total_fill_color).strip())
    tf_preset = str(total_fill_color).strip().casefold() if tf_given else rec_preset
    if tf_preset is not None:
        d.total_fill_hex(tf_preset, origin="--total-fill-color" if tf_given else "manifest layout.total_fill_color")
    total_layout = ({"total_fill": tf_mode, "total_fill_color": tf_preset}
                    if total_fill is not None or tf_given else None)
    total_cells: dict[str, dict[tuple[int, int], str]] = {}
    if tf_mode != "off" and not info.manifest:
        report.warning("T-TOTAL-FILL-NONE", f"--total-fill {tf_mode} needs the manifest of a built model to know "
                       "which cells are totals; this workbook has none, so no total is filled",
                       "rebuild the model with rotm.py build --total-fill " + tf_mode)
        total_layout = None
    elif tf_mode != "off":
        total_cells = styles_mod.manifest_total_fill(info.manifest, d, mode=tf_mode, preset=tf_preset)
        n = sum(len(v) for v in total_cells.values())
        hexv = d.total_fill_hex(tf_preset)
        report.info("T-TOTAL-FILL", f"total fill {tf_mode}: {n} total cells in {hexv} "
                    f"({'preset ' + tf_preset if tf_preset else 'the built-in colour of the look'})", "",
                    data={"mode": tf_mode, "preset": tf_preset, "fill": hexv,
                          "cells": {k: compress_ranges(sorted(v)) for k, v in total_cells.items()}})
    report.data["total_fill"] = {"mode": tf_mode, "preset": tf_preset}
    targets = _targets(info, d, plan, types, attributes, report, band, total_cells)
    changed = [t for t in targets if t.changed]
    if band:
        n = sum(len(v) for v in band.values())
        report.info("T-BAND", f"{n} band cells {'would be' if dry_run else 'are'} added: the look gives headings a "
                    "fill, so each heading row is filled to the band end, as a fresh build does", "",
                    data={"band": {k: compress_ranges(v) for k, v in band.items()}})
    report.data["band_added"] = {k: compress_ranges(v) for k, v in band.items()}
    _refuse_partial_style(d, targets)            # v11 round 1 (W1): the whole style, or nothing
    named = _named_changes(src, d, info.manifest)          # v11b fix pass (F1)
    # v11c release pass (R1, R2): with no style named and none recorded in the manifest, theme keeps the rules of
    # 0.10.2: it leaves the plugin's named cell styles as they are (a run that changes no cell writes no workbook)
    # and writes the manifest only when it writes a restyled workbook.
    published = not style_name
    if named and published:
        # v12 fix r1 (F5): 'rotm check' and 'rotm alert' as 0.11.0 shipped them (black, not italic)
        # are migrated with the cells (R1); any other differing named style is left alone as before
        migrate = _v11_named_migrations(src, d, named)     # reported with T-NAMED-STYLES below
        keep = {k: v for k, v in named.items() if k not in migrate}
        migrated = {k: v for k, v in named.items() if k in migrate}
        named = keep
    else:
        migrated = {}
    if named and published:
        report.warning("T-NAMED-STYLES-DIFFER", f"{len(named)} of the plugin's named cell styles differ from the "
                       f"definition a fresh build gives them ({', '.join(sorted(named))}); with no style named, "
                       "theme leaves named cell styles as they are",
                       "to rewrite them on purpose, name the look: rotm.py theme <workbook> --style <name> (for the "
                       "default look: --style maximus)", data={"named_styles": sorted(named)})
        named = {}
    named = {**named, **migrated}
    cover = _cover_texts(info, plan, d, report)            # v11b fix pass (F2)
    intended = workbook.Intended(kind="styles_only", texts=dict(cover))
    if named:
        report.info("T-NAMED-STYLES", f"{len(named)} of the plugin's named styles {'would get' if dry_run else 'get'} "
                    f"the definition a fresh build gives them: {', '.join(sorted(named))}", "")
    for (sheet, coord), text in sorted(cover.items()):
        report.info("T-COVER-STYLE", f"{'would be' if dry_run else 'set to'} '{text}' (the cover names the style "
                    "theme applies, as the manifest does)", "", sheet=sheet, cell=coord)
    if d.style_name:
        extra = style_attributes(d)
        also = sorted({a for v in extra.values() for a in v})
        report.note(f"style {d.style_name} applied: font, size, colour, bold, italic and fill"
                    + (f", and the {' and '.join(x.replace('_', ' ') + 's' for x in also)} it sets" if also else ""))

    # what changes, per sheet
    sheets_data: dict[str, Any] = {}
    for name, sp in plan.items():
        sheet_targets = [t for t in targets if t.sheet == name]
        counts: dict[str, int] = {}
        for t in sheet_targets:
            for a in t.changed:
                counts[a] = counts.get(a, 0) + 1
        type_counts: dict[str, int] = {}
        for t in sheet_targets:
            type_counts[t.cell_type] = type_counts.get(t.cell_type, 0) + 1
        cells = [t.coord for t in sheet_targets if t.changed]
        sheets_data[name] = {"sheet_type": sp.sheet_type, "size": sp.size, "plan": sp.source, "reason": sp.reason,
                             "cells": len(sheet_targets), "changed_cells": len(cells), "changed": counts,
                             "types": type_counts}
        if cells:
            what = ", ".join(f"{a} {n}" for a, n in sorted(counts.items()))
            verb = "would be restyled" if dry_run else "restyled"
            report.info("T-STYLE", f"{len(cells)} of {len(sheet_targets)} cells {verb} at size {sp.size} "
                        f"({sp.sheet_type} sheet): {what}", "", sheet=name, cell=cells[0], count=len(cells),
                        cells=cells[:20], data={"changed": counts, "size": sp.size, "sheet_type": sp.sheet_type})
    _workbook_notes(info, report)
    fragile = list(info.package.fragile)
    use_excel = bool(fragile) or src.suffix.lower() not in _OPENPYXL_SUFFIXES
    status = excel.excel_status()
    report.data.update({
        "workbook": src.as_posix(), "output": dest.as_posix(), "in_place": in_place, "dry_run": dry_run,
        "written": False, "writer": None, "attributes": list(attributes), "views": views,
        "dictionary": {"sha256": d.sha256, "applied": list(d.applied), "style": d.style_name}, "fragile_parts": fragile,
        "excel_available": status.available, "cells": len(targets), "cells_changed": len(changed),
        "sheets": sheets_data, "backup": None, "named_styles_changed": sorted(named),
        "cover_texts": {f"{s}!{c}": v for (s, c), v in sorted(cover.items())}})
    report.note("sizes: " + "; ".join(f"{n} {sp.size} ({sp.reason})" for n, sp in plan.items()))

    if use_excel and not status.available:
        parts = "; ".join(fragile) if fragile else f"the {src.suffix} format (macros or template parts)"
        report.error("T-FRAGILE", f"{src.name} holds parts openpyxl would drop: {parts}. Excel is not available "
                     f"({status.reason}), so nothing was written", "run this command on a machine with Excel")
        report.data["writer"] = "excel"
        report.finish(strict, not_available=True)
        return report
    if dry_run:
        report.data["writer"] = "excel" if use_excel else "openpyxl"
        report.note("dry run: nothing was written")
        report.finish(strict)
        return report
    if not changed and not views and not named and not cover and not band:
        report.info("T-UNCHANGED", "no cell needed a change", "")
        # v12 fix r1 (F3): a total-fill option given on the command line is recorded in the manifest
        # even when no cell changes (in place: the manifest; with -o: the copy and its manifest); with no such
        # option the 0.10.2 rule below holds unchanged
        record_layout = total_layout is not None and info.manifest is not None
        if published and not record_layout:
            # v11c release pass (R1, R2): as 0.10.2: in place nothing is written; -o gets a copy of the original
            # and no manifest is written or changed
            if not in_place:
                _place(src, dest)
                report.data["written"] = True
                report.note(f"{dest.name} is a copy of the original")
            report.finish(strict)
            _follow_up_note(report, dest, dictionary, use, raw_sheets, d.style_name, styles_mod.has_band(d))
            return report
        previous = None
        if not in_place:
            previous = _keep_previous(dest) if info.manifest is not None else None
            _place_keeping(src, dest, previous)
            report.data["written"] = True
            report.note(f"{dest.name} is a copy of the original")
        report.finish(strict)
        if info.manifest is not None:
            # v11b fix pass (F3): the manifest still records the style and dictionary theme applied, beside the
            # copy and in place
            _update_model(src, dest, d, info, report, 0, previous=previous, band=band, total_layout=total_layout)
            report.finish(strict)
        _follow_up_note(report, dest, dictionary, use, raw_sheets, d.style_name, styles_mod.has_band(d))
        return report

    do_verify = status.available if verify is None else (bool(verify) and status.available)
    if verify and not status.available:
        report.warning("T-NOT-VERIFIED", f"--verify needs Excel, which is not available ({status.reason})",
                       "run theme on a machine with Excel")
    state_work = common.state_dir(create=True) / "theme"
    state_work.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d_%H%M%S_"), dir=str(state_work)))
    try:
        candidate = work / f"themed{src.suffix}"
        if use_excel:
            report.data["writer"] = "excel"
            ops = _excel_ops(targets, d, plan) + _named_ops(named)
            ops += [{"op": "value", "sheet": s, "cell": c, "value": v} for (s, c), v in sorted(cover.items())]
            if ops:
                res = excel.apply_edits(src, ops, out=candidate)
                if not res.ok:
                    raise excel.ExcelJobFailed(f"Excel did not apply the styles: {res.message()}",
                                               fix="close other Excel windows that hold the file and run theme again")
            else:
                shutil.copy2(src, candidate)
            if views:
                report.warning("T-VIEWS", "gridlines and zoom were not set: the workbook goes through Excel, and the "
                               "Excel bridge has no view operation", "in Excel, on each sheet: View > clear "
                               "Gridlines, View > Zoom > 100%")
        else:
            report.data["writer"] = "openpyxl"
            _write_openpyxl(src, candidate, targets, plan, d, views, named, cover, band)
        # 4. comparison without recalculation: formulas and typed values (and the parts); the cover texts that
        # name the style may change, to exactly the new text
        before = workbook.snapshot(src)
        after = workbook.snapshot(candidate)
        after.has_cached_values = False
        diffs = workbook.compare(before, after, intended)
        if diffs and use_excel:
            diffs = _settle_with_excel(src, candidate, diffs, report)
        if diffs:
            _report_differences(report, diffs, "after theme")
            report.finish(strict)
            return report
        deliver = candidate
        if do_verify:
            ok, recalculated = _verify_by_recalc(src, candidate, work, report, tolerance, intended)
            if not ok:
                report.finish(strict)
                return report
            if recalculated is not None and not use_excel:
                deliver = recalculated          # openpyxl dropped the cached values; Excel's copy holds them
        else:
            why = "--no-verify was given" if status.available else "Excel is not available"
            tail = "" if use_excel else "; the result holds no cached values until Excel opens it"
            report.info("T-NOT-RECALC", f"{why}: formulas and typed values were compared and are equal; cached "
                        f"values were not compared after recalculation{tail}", "")
        # 5. the result against the dictionary
        left = _residual(deliver, d, plan, types, targets, raw or None, info.manifest, report)
        if left and d.style_name:
            # v11b fix pass (F4): a style is applied whole or not at all; the result is not placed
            report.error("T-STYLE-INCOMPLETE", f"style {d.style_name} was not applied whole: {left} cells or named "
                         "styles still differ from it after theme (see T-RESIDUAL); nothing was written",
                         "fix what T-RESIDUAL names (a protected sheet, a cell style Excel keeps), then run theme "
                         "again")
            report.finish(strict)
            return report
        # 6. deliver
        if in_place:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            backup = src.with_name(f"{src.stem}.bak_{stamp}{src.suffix}")
            shutil.copy2(src, backup)
            report.data["backup"] = backup.as_posix()
        previous = _keep_previous(dest) if not in_place and info.manifest is not None else None
        _place_keeping(deliver, dest, previous)
        report.data["written"] = True
        report.finish(strict)
        _update_model(src, dest, d, info, report, len(changed), style_whole=(left == 0), previous=previous,
                      band=band, total_layout=total_layout)
        report.finish(strict)
        _follow_up_note(report, dest, dictionary, use, raw_sheets, d.style_name, styles_mod.has_band(d))
        return report
    finally:
        shutil.rmtree(work, ignore_errors=True)


FOLLOW_UP_RULES = "S-FONT,S-SIZE,S-FILL,S-FONTCOLOR,S-BOLD"   # the style rules of the follow-up audit (skill step 5)


def follow_up_command(output: Path, dictionary: Any = None, use: Sequence[str] = (),
                      raw_sheets: Sequence[str] | None = None, style: str | None = None,
                      band: bool = False) -> str:
    """The audit command that checks theme's result with the look theme applied (v5, C-sol-11): the style rules,
    --style NAME (v11) when theme applied a style, each --use NAME and the --dictionary file theme was given (and
    --raw-sheets when given), so that the audit loads the same dictionary as theme."""
    from . import audit, common
    rules = FOLLOW_UP_RULES
    if style:
        # v11 round 1 (W1): a style that sets number formats can also break S-NUMFMT (borders are not audited)
        from . import dictionary as dict_mod
        try:
            d = dict_mod.load_dictionary(style=str(style))
            if any("number_format" in v for v in style_attributes(d).values()):
                rules += ",S-NUMFMT"
        except common.RotmError:
            pass
    if band:
        rules += ",S-BAND"                      # v11c release pass (R5): a look that draws bands
    args = [output.as_posix(), "--strict", "--rules", rules]
    if style:
        args += ["--style", str(style)]
    for name in use or ():
        args += ["--use", str(name)]
    if isinstance(dictionary, (str, os.PathLike)):
        args += ["--dictionary", Path(os.path.abspath(common.native_path(dictionary))).as_posix()]
    if raw_sheets:
        args += ["--raw-sheets", ",".join(raw_sheets)]
    return audit._rotm_cmd("audit", *args)


def _follow_up_note(report: Any, dest: Path, dictionary: Any, use: Sequence[str],
                    raw_sheets: Sequence[str] | None, style: str | None = None, band: bool = False) -> None:
    """The last note of the report: the follow-up audit command, when the result exists."""
    if report.data.get("written") or (report.data.get("in_place") and dest.is_file()):
        report.note("follow-up audit: " + follow_up_command(dest, dictionary, use, raw_sheets, style, band))


def add_theme_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("workbook")
    p.add_argument("-o", "--out", help="output file (default <stem>_theme.xlsx next to the workbook)")
    p.add_argument("--in-place", action="store_true", help="replace the workbook (a .bak_<time>.xlsx copy is kept)")
    p.add_argument("--dictionary", help="project override file (style_overrides.json format)")
    p.add_argument("--use", action="append", default=[], metavar="NAME", help="named override, e.g. input_blue_font")
    p.add_argument("--style", metavar="NAME",
                   help="whole look of the dictionary (maximus, bw, candy, cfi, mckinsey, 365career or an alias); "
                        "default: the style the workbook's manifest records, else none")
    p.add_argument("--number-formats", action="store_true", help="also set number formats")
    p.add_argument("--borders", action="store_true", help="also set borders")
    p.add_argument("--views", action="store_true", help="also set gridlines and zoom")
    p.add_argument("--align", action="store_true", help="also set horizontal alignment and wrap")
    p.add_argument("--raw-sheets", metavar="S,...", help="sheets to treat as raw data (comma-separated names)")
    p.add_argument("--no-verify", action="store_true",
                   help="do not recalculate copies in Excel before comparing values (default: verify when Excel "
                        "is available)")
    from . import build
    build.add_total_fill_arguments(p, what="theme")         # v12
    from . import compat
    compat.add_calc_tolerance_argument(p)
    p.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    p.add_argument("--strict", action="store_true", help="exit 1 on any warning")
    p.add_argument("--json", metavar="FILE", help="write the report as JSON ('-' = stdout)")
    p.add_argument("--quiet", action="store_true", help="print only the summary line")


def run_theme(args: argparse.Namespace) -> int:
    raw = [s.strip() for s in (getattr(args, "raw_sheets", None) or "").split(",") if s.strip()]
    report = theme_workbook(args.workbook, out=args.out, in_place=args.in_place, dictionary=args.dictionary,
                            use=args.use, number_formats=args.number_formats, borders=args.borders,
                            views=args.views, dry_run=args.dry_run, strict=args.strict,
                            align=getattr(args, "align", False), raw_sheets=raw or None,
                            verify=False if getattr(args, "no_verify", False) else None,
                            calc_tolerance=getattr(args, "calc_tolerance", None),
                            style=getattr(args, "style", None), total_fill=getattr(args, "total_fill", None),
                            total_fill_color=getattr(args, "total_fill_color", None))
    return report.emit(args.json, quiet=getattr(args, "quiet", False))
