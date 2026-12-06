"""v11 (0.11.0): whole-look styles chosen by one name, and the layout option merge_headings.

The owner's note of 2026-12-05 (not shipped with the plugin) names five styles (Barebone/black-and-white/bw/BW, Maximus/Suit-and-tie, Candy, CFI,
McKinsey) and one setting with two values (With merge / Without merge). The build's acceptance points (not shipped) tested here:
2 (maximus = the default cell formats), 3 (every style with merge on and off builds and audits strictly; the Excel
check is in test_v11_excel.py), 4 (bw: no fill, no font colour but 000000), 5 (an unknown style is refused with the
nearest name and nothing is written), 6 (merged ranges = the manifest's list; a merge added by hand is S-MERGED),
7 (theme --style on a workbook the plugin did not build; the follow-up audit it prints passes). The builds run
without Excel (ROTM_NO_EXCEL=1).
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SCRIPTS, SKILL
from lib import common, dictionary

EXAMPLE = SKILL / "examples" / "sales_vs_target"
STYLES = ("maximus", "bw", "candy", "cfi", "mckinsey", "365career")       # v11b: 365career added
ALIASES = {"suit-and-tie": "maximus", "Maximus": "maximus", "barebone": "bw", "black-and-white": "bw", "BW": "bw",
           "Candy": "candy", "CFI": "cfi", "McKinsey": "mckinsey", "365careers": "365career",
           "365Career": "365career"}


def _rotm(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-P", "-X", "utf8", "-B", str(SCRIPTS / "rotm.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)


def _env(root: Path) -> dict[str, str]:
    return dict(os.environ, ROTM_EXAMPLE_ROOTS=str(root), ROTM_NO_EXCEL="1", PYTHONUTF8="1")


def _copy_example(tmp_path: Path, name: str = "m") -> Path:
    dest = tmp_path / name
    shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", "reports"))
    return dest


def _build(dest: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return _rotm("build", str(dest), "--force", "--no-power-query", "--quiet", *extra, env=_env(dest.parent))


def _manifest(dest: Path) -> dict:
    return json.loads((dest / "model.manifest.json").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- the dictionary

def test_the_dictionary_holds_the_six_styles_with_their_aliases() -> None:
    data = common.read_json(dictionary.default_path())
    assert tuple(data["styles"]) == STYLES
    for alias, name in ALIASES.items():
        assert dictionary.resolve_style(data, alias) == name
    assert dictionary.source_problems(data) == []


@pytest.mark.parametrize("name", STYLES)
def test_every_style_loads_and_keeps_arial_and_the_sizes(name: str) -> None:
    d = dictionary.load_dictionary(style=name)
    base = dictionary.load_dictionary()
    assert d.style_name == name
    assert d.font_name == "Arial" and d.sizes == base.sizes == {"dense": 8, "spaced": 9}
    assert d.data["sheet_types"] == base.data["sheet_types"]
    for ct in d.cell_types():
        assert d.data["cell_types"][ct]["size"] == base.data["cell_types"][ct]["size"]
        assert d.data["cell_types"][ct]["number_format"] == base.data["cell_types"][ct]["number_format"]


def test_a_style_may_not_change_the_font_or_the_sizes() -> None:
    from lib import schemas
    data = common.read_json(dictionary.default_path())
    data["styles"]["candy"]["set"]["font"] = {"value": "Calibri", "source": "PM"}
    data["styles"]["candy"]["set"]["cell_types"]["input"]["number_format"] = {"value": "general", "source": "PM"}
    lines = [e.line() for e in schemas.validate(data, "dictionary")]
    assert any("styles.candy.set.font" in x for x in lines), lines
    assert any("styles.candy.set.cell_types.input.number_format" in x for x in lines), lines


def test_maximus_is_the_default_look_and_keeps_its_hash() -> None:
    base, maximus = dictionary.load_dictionary(), dictionary.load_dictionary(style="suit-and-tie")
    assert maximus.style_name == "maximus" and base.style_name is None
    assert {k: v for k, v in maximus.data.items() if k != "styles"} == \
        {k: v for k, v in base.data.items() if k != "styles"}
    assert maximus.sha256 == base.sha256


def test_the_reference_lists_every_style_and_the_disclaimer() -> None:
    md = (SKILL / "references" / "style-dictionary.md").read_text(encoding="utf-8")
    for name in STYLES:
        assert f"#### {name}" in md
    assert "not affiliated" in md and "CFI" in md and "McKinsey" in md


# ----------------------------------------------------------------------------- point 5: unknown style refused

def test_an_unknown_style_is_refused_with_the_nearest_name_and_nothing_is_written(tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    before = {p.name: p.read_bytes() for p in (dest / "model.xlsx", dest / "model.manifest.json")}
    proc = _build(dest, "--style", "candi")
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "did you mean 'candy'" in proc.stdout + proc.stderr
    after = {p.name: p.read_bytes() for p in (dest / "model.xlsx", dest / "model.manifest.json")}
    assert after == before


def test_an_unknown_style_in_the_spec_is_refused_naming_the_key(tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["style"] = "mckinsy"
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    before = (dest / "model.xlsx").read_bytes()               # the copied earlier workbook
    proc = _build(dest)
    assert proc.returncode == 2
    out = proc.stdout + proc.stderr
    assert '"style"' in out and "did you mean 'mckinsey'" in out
    assert (dest / "model.xlsx").read_bytes() == before


# ----------------------------------------------------------------------------- point 2: maximus = default formats

def test_style_maximus_gives_the_default_cell_formats(tmp_path: Path) -> None:
    import openpyxl
    a, b = _copy_example(tmp_path, "a"), _copy_example(tmp_path, "b")
    assert _build(a).returncode == 0
    assert _build(b, "--style", "Maximus").returncode == 0
    wa, wb = openpyxl.load_workbook(a / "model.xlsx"), openpyxl.load_workbook(b / "model.xlsx")
    value_diffs = []
    for ws in wa.worksheets:
        other = wb[ws.title]
        for row in ws.iter_rows():
            for c in row:
                o = other[c.coordinate]
                look_a = repr((c.font, c.fill, c.border, c.number_format, c.alignment, c.protection))
                look_b = repr((o.font, o.fill, o.border, o.number_format, o.alignment, o.protection))
                assert look_a == look_b, f"{ws.title}!{c.coordinate}"
                if c.value != o.value:
                    value_diffs.append((ws.title, c.value, o.value))
    assert value_diffs == [("cover", "Cell types", "Cell types (style maximus)"),
                           ("cover", value_diffs[1][1], value_diffs[1][1].replace("0.1.0; ", "0.1.0; style maximus; "))]
    ma, mb = _manifest(a), _manifest(b)
    keys = sorted(k for k in set(ma) | set(mb) if k != "built_at" and ma.get(k) != mb.get(k))
    assert keys == ["style"] and mb["style"] == "maximus" and "layout" not in mb


# ----------------------------------------------------------------------------- point 3: every style, merge on/off

@pytest.mark.parametrize("merge", (False, True), ids=("no-merge", "merge"))
@pytest.mark.parametrize("name", STYLES)
def test_every_style_builds_and_passes_the_strict_audit(name: str, merge: bool, tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    proc = _build(dest, "--style", name, "--merge-headings" if merge else "--no-merge-headings")
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    man = _manifest(dest)
    assert man["style"] == name and man["layout"]["merge_headings"] is merge
    assert bool(man["layout"]["merged"]) is merge
    audit = _rotm("audit", str(dest), "--strict", "--quiet", env=_env(tmp_path))
    assert audit.returncode == 0, audit.stdout[-3000:] + audit.stderr[-2000:]


# ----------------------------------------------------------------------------- point 4: bw has no colour

def test_bw_has_no_fill_and_no_font_colour_but_black(tmp_path: Path) -> None:
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "barebone").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    bad = []
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.fill is not None and c.fill.fill_type not in (None, "none"):
                    bad.append(f"{ws.title}!{c.coordinate} fill {c.fill.fgColor.rgb}")
                color = c.font.color
                if color is not None and color.rgb not in (None, "FF000000", "000000"):
                    bad.append(f"{ws.title}!{c.coordinate} font {color.rgb}")
                if "[Red]" in str(c.number_format):
                    bad.append(f"{ws.title}!{c.coordinate} number format {c.number_format}")
        assert not ws.conditional_formatting, ws.title
    assert bad == [], bad[:20]


# ----------------------------------------------------------------------------- point 6: merged ranges

def test_merged_ranges_equal_the_manifest_and_a_hand_merge_is_reported(tmp_path: Path) -> None:
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest, "--merge-headings").returncode == 0
    man = _manifest(dest)
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    written = {ws.title: sorted(str(r) for r in ws.merged_cells.ranges) for ws in wb.worksheets
               if ws.merged_cells.ranges}
    assert written == {k: sorted(v) for k, v in man["layout"]["merged"].items()}
    raw = [s["name"] for s in man["sheets"] if s.get("type") in ("raw", "helpers")]
    assert raw and not any(s in written for s in raw)
    for sheet, ranges in written.items():
        for rng in ranges:
            assert wb[sheet][rng.split(":")[0]].alignment.horizontal == "center"
    assert "calc" in written and "B1" in written["calc"][0]
    # a merge added by hand afterwards
    ws = wb["notes"]
    ws.merge_cells("B20:D20")
    wb.save(dest / "model.xlsx")
    audit = _rotm("audit", str(dest / "model.xlsx"), "--strict", "--rules", "S-MERGED", env=_env(tmp_path))
    assert audit.returncode != 0
    assert "S-MERGED" in audit.stdout and "B20:D20" in audit.stdout
    for rng in man["layout"]["merged"]["calc"]:
        assert rng not in audit.stdout


def test_without_the_option_nothing_is_merged_and_the_manifest_has_no_layout(tmp_path: Path) -> None:
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    assert not any(ws.merged_cells.ranges for ws in wb.worksheets)
    man = _manifest(dest)
    assert "layout" not in man and "style" not in man


def test_the_spec_layout_and_style_are_read_and_the_command_line_wins(tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["style"] = "CFI"
    spec["layout"] = {"merge_headings": True}
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    assert _build(dest).returncode == 0
    man = _manifest(dest)
    assert man["style"] == "cfi" and man["layout"]["merge_headings"] is True and man["layout"]["merged"]
    assert _build(dest, "--style", "bw", "--no-merge-headings").returncode == 0
    man = _manifest(dest)
    assert man["style"] == "bw" and man["layout"] == {"merge_headings": False, "merged": {}}


def test_theme_never_changes_merged_cells(tmp_path: Path) -> None:
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest, "--merge-headings", "--style", "candy").returncode == 0
    before = _manifest(dest)["layout"]["merged"]
    align_before = _merge_alignment(dest / "model.xlsx")
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    after = {ws.title: sorted(str(r) for r in ws.merged_cells.ranges) for ws in wb.worksheets
             if ws.merged_cells.ranges}
    assert after == {k: sorted(v) for k, v in before.items()}
    assert _merge_alignment(dest / "model.xlsx") == align_before
    assert set(align_before.values()) == {"center"}
    assert _manifest(dest)["style"] == "bw"


def _merge_alignment(path: Path) -> dict[str, str | None]:
    """sheet!first cell -> horizontal alignment, for every merged range of the workbook."""
    import openpyxl
    wb = openpyxl.load_workbook(path)
    out = {}
    for ws in wb.worksheets:
        for r in ws.merged_cells.ranges:
            first = ws.cell(r.min_row, r.min_col)
            out[f"{ws.title}!{first.coordinate}"] = first.alignment.horizontal
    return out


# ----------------------------------------------------------------------------- point 7: theme a foreign workbook

def _foreign(path: Path) -> Path:
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Model"
    ws["A1"] = "Revenue plan"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="FF0000")
    for r, row in enumerate((("Item", "2025", "2026"), ("Units", 100, 120), ("Price", 5, 6),
                             ("Revenue", "=B4*B5", "=C4*C5")), start=3):
        for c, v in enumerate(row, start=1):
            ws.cell(r, c, v)
    ws["B4"].fill = PatternFill("solid", fgColor="00FF00")
    other = wb.create_sheet("Data")
    other["A1"], other["B1"] = "x", "=Model!B6"
    wb.save(path)
    return path


@pytest.mark.parametrize("name", STYLES)
def test_theme_style_restyles_a_foreign_workbook_and_its_follow_up_audit_passes(name: str,
                                                                               outside_tmp: Path) -> None:
    src = _foreign(outside_tmp / "plan.xlsx")
    out = outside_tmp / f"plan_{name}.xlsx"
    env = dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1")
    proc = _rotm("theme", str(src), "-o", str(out), "--style", name, env=env)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    line = next(x for x in proc.stdout.splitlines() if "follow-up audit:" in x)
    assert f"--style {name}" in line
    cmd = shlex.split(line.split("follow-up audit:", 1)[1].strip(), posix=True)
    follow = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=300)
    assert follow.returncode == 0, follow.stdout[-2000:]


def test_theme_refuses_an_unknown_style_and_writes_nothing(outside_tmp: Path) -> None:
    src = _foreign(outside_tmp / "plan.xlsx")
    before = src.read_bytes()
    proc = _rotm("theme", str(src), "--in-place", "--style", "mckinsy",
                 env=dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1"))
    assert proc.returncode == 2 and "did you mean 'mckinsey'" in proc.stdout + proc.stderr
    assert src.read_bytes() == before
    assert sorted(p.name for p in outside_tmp.iterdir()) == ["plan.xlsx"]


# ----------------------------------------------------------------------------- the other commands on a merged build

def test_the_other_commands_work_on_a_merged_build(tmp_path: Path) -> None:
    old, new = _copy_example(tmp_path, "old"), _copy_example(tmp_path, "new")
    assert _build(old).returncode == 0
    assert _build(new, "--merge-headings", "--style", "mckinsey").returncode == 0
    env = _env(tmp_path)
    runs = {
        "lift": _rotm("lift", str(new), "-o", str(tmp_path / "lift.py"), env=env),
        "diff": _rotm("diff", str(old / "model.xlsx"), str(new / "model.xlsx"), env=env),
        "document": _rotm("document", str(new), "-o", str(tmp_path / "MAP.md"), env=env),
        "trace": _rotm("trace", str(new / "model.xlsx"), "calc!E6", env=env),
        "extend": _rotm("extend", str(new), env=env),
    }
    for name, proc in runs.items():
        assert proc.returncode == 0, (name, proc.stdout[-2000:], proc.stderr[-2000:])
    doc = (tmp_path / "MAP.md").read_text(encoding="utf-8")
    assert "- Style: mckinsey" in doc and "- Merged headings: on" in doc


def _add_raw_rows(model: Path, n: int) -> None:
    """Copy the last row of raw_sales n times below it (new raw rows, as after a refresh)."""
    import openpyxl
    wb = openpyxl.load_workbook(model / "model.xlsx")
    ws = wb["raw_sales"]
    last = ws.max_row
    for i in range(1, n + 1):
        for c in range(1, ws.max_column + 1):
            ws.cell(last + i, c, ws.cell(last, c).value)
    wb.save(model / "model.xlsx")


def _same_text(a: str, b: str, *paths: Path) -> tuple[str, str]:
    """Both texts with the folder paths, the time stamps (ISO 8601 with seconds) and the file hashes (the workbooks'
    bytes differ by the merges themselves) replaced."""
    import re
    for p in paths:
        a = a.replace(p.as_posix(), "<M>").replace(str(p), "<M>")
        b = b.replace(p.as_posix(), "<M>").replace(str(p), "<M>")
    stamp = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:\d{2}|Z)?")
    sha = re.compile(r"\b[0-9a-f]{12,64}\b")
    return sha.sub("<H>", stamp.sub("<T>", a)), sha.sub("<H>", stamp.sub("<T>", b))


def test_the_other_commands_give_the_same_results_on_a_merged_build(tmp_path: Path) -> None:
    """W10 (A-10): lift, diff, document, trace and extend on a merged build give what they give on the same build
    without merges (paths and the style lines aside), and extend covers new raw rows the same way."""
    import openpyxl
    plain, merged = _copy_example(tmp_path, "plain"), _copy_example(tmp_path, "merged")
    assert _build(plain).returncode == 0
    assert _build(merged, "--merge-headings").returncode == 0
    env = _env(tmp_path)
    for name, args in (("lift", ["lift", "{m}", "-o", "{o}/lift.py"]),
                       ("document", ["document", "{m}", "-o", "{o}/MAP.md"]),
                       ("trace", ["trace", "{m}/model.xlsx", "calc!E6"])):
        outs = []
        for m in (plain, merged):
            o = tmp_path / f"out_{name}_{m.name}"
            o.mkdir()
            proc = _rotm(*[a.format(m=m, o=o) for a in args], env=env)
            assert proc.returncode == 0, (name, proc.stdout[-2000:])
            text = proc.stdout
            for f in o.iterdir():
                text += f.read_text(encoding="utf-8")
            outs.append((text, m, o))
        a, b = _same_text(outs[0][0], outs[1][0], plain, merged, outs[0][2], outs[1][2])
        if name == "document":
            b = "\n".join(x for x in b.splitlines() if not x.startswith("- Merged headings:"))
            a = "\n".join(a.splitlines())
        assert a == b, name
    diff = _rotm("diff", str(plain / "model.xlsx"), str(merged / "model.xlsx"), env=env)
    assert diff.returncode == 0 and "note no differences" in diff.stdout and "errors: 0  warnings: 0" in diff.stdout
    # extend after new raw rows: the same helper formulas on both
    before = openpyxl.load_workbook(plain / "model.xlsx")["h_sales"].max_row
    for m in (plain, merged):
        _add_raw_rows(m, 5)
        proc = _rotm("extend", str(m), env=env)
        assert proc.returncode == 0, proc.stdout[-2000:]
    raw_rows = openpyxl.load_workbook(plain / "model.xlsx")["raw_sales"].max_row
    fa = [[c.value for c in row] for row in openpyxl.load_workbook(plain / "model.xlsx")["h_sales"].iter_rows()]
    fb = [[c.value for c in row] for row in openpyxl.load_workbook(merged / "model.xlsx")["h_sales"].iter_rows()]
    assert fa == fb and len(fa) >= raw_rows and len(fa) >= before, (len(fa), raw_rows, before)
    assert _manifest(plain).get("layout") is None and _manifest(merged)["layout"]["merge_headings"] is True


def _data_look(data: dict, ctype: str) -> dict:
    """v11b fix pass (F5): the look of a cell type read from the dictionary data itself (the resolved
    `cell_types` of the style, colour names resolved through `colors`), not from the helper build writes with."""
    colors = {k: v["value"] for k, v in data["colors"].items()}

    def hexof(v):
        return None if v is None else str(colors.get(v, v)).upper()

    ct = data["cell_types"][ctype]
    border = {side: (spec["style"], hexof(spec.get("color")) or "000000")
              for side, spec in ((ct["border"]["value"] or {}).items())}
    return {"font_color": hexof(ct["font_color"]["value"]) or "000000", "bold": bool(ct["bold"]["value"]),
            "italic": bool(ct["italic"]["value"]), "fill": hexof(ct["fill"]["value"]),
            "border": {s: border.get(s, (None, None)) for s in ("left", "right", "top", "bottom")}}


def _cell_look(c) -> dict:
    """The same keys read from an openpyxl cell (an automatic colour counts as 000000)."""
    def rgb(color):
        return str(color.rgb)[-6:].upper() if color is not None and isinstance(color.rgb, str) else None

    fill = rgb(c.fill.fgColor) if c.fill is not None and c.fill.fill_type == "solid" else None
    sides = {}
    for s in ("left", "right", "top", "bottom"):
        sd = getattr(c.border, s)
        sides[s] = (sd.style, rgb(sd.color) or "000000") if sd is not None and sd.style else (None, None)
    return {"font_color": rgb(c.font.color) or "000000", "bold": bool(c.font.b), "italic": bool(c.font.i),
            "fill": fill, "border": sides}


def _dictionary_mismatches(xlsx: Path, man: dict, data: dict, keys: tuple[str, ...]) -> tuple[list[str], int, int]:
    """Every coordinate the manifest types, empty cells included (the cover legend's blank header and unit cells),
    against the dictionary data: (mismatches, cells compared, empty cells compared). v11b pass 2 (R4): the walk
    goes through the manifest's coordinates, not the cells stored in the sheet, so a typed cell missing from the
    sheet is a mismatch. The covered parts of a merged range are left out (they carry the anchor's look)."""
    import openpyxl
    from openpyxl.cell.cell import MergedCell
    from lib import manifest as mmod
    wb = openpyxl.load_workbook(xlsx)
    bad, seen, empty = [], 0, 0
    for ws in wb.worksheets:
        ranges = mmod.cell_type_ranges(man, ws.title)
        coords = sorted({(r, col) for c1, r1, c2, r2, _ in ranges
                         for r in range(r1, r2 + 1) for col in range(c1, c2 + 1)})
        for r, col in coords:
            c = ws._cells.get((r, col))
            if c is None:
                bad.append(f"{ws.title}!R{r}C{col} missing from the sheet")
                continue
            if isinstance(c, MergedCell):
                continue
            ctype = mmod.cell_type_at(ranges, r, col)
            if ctype is None:
                continue
            seen += 1
            empty += c.value is None
            want, got = _data_look(data, ctype), _cell_look(c)
            bad += [f"{ws.title}!{c.coordinate} {ctype} {k} {got[k]} expected {want[k]}" for k in keys
                    if got[k] != want[k]]
    return bad, seen, empty


@pytest.mark.parametrize("name", ("candy", "cfi", "mckinsey", "365career"))
def test_a_built_style_has_the_dictionary_colours_fills_and_borders(name: str, tmp_path: Path) -> None:
    """W10 (A-10): every cell build typed has the font colour, fill and border of its cell type in the style.
    v11b fix pass (F5): the expectation is read from the dictionary data, and the empty typed cells are compared."""
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", name).returncode == 0
    data = dictionary.load_dictionary(style=name).data
    bad, seen, empty = _dictionary_mismatches(dest / "model.xlsx", _manifest(dest), data,
                                              ("font_color", "fill", "border"))
    assert seen > 1000 and empty > 0 and bad == [], bad[:10]


# ----------------------------------------------------------------------------- round 1: theme applies a style whole

def test_theme_style_bw_on_a_default_build_passes_the_full_strict_audit(tmp_path: Path) -> None:
    """W1 (A-1, C-1): theme --style bw --in-place on a default build writes the box around inputs and the check
    formats without [Red]; the full strict audit then exits 0; the manifest names bw."""
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert "style bw applied" in proc.stdout
    follow = next(x for x in proc.stdout.splitlines() if "follow-up audit:" in x)
    assert "S-NUMFMT" in follow and "--style bw" in follow
    audit = _rotm("audit", str(dest), "--strict", env=_env(tmp_path))
    assert audit.returncode == 0, audit.stdout[-3000:]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    assert not any("[Red]" in str(c.number_format) for ws in wb.worksheets for row in ws.iter_rows() for c in row)
    man = _manifest(dest)
    inputs = [rng for rng, ct in man["cell_types"]["inputs"] if ct == "input"]
    first = wb["inputs"][inputs[0].split(":")[0]]
    assert {first.border.left.style, first.border.right.style, first.border.top.style,
            first.border.bottom.style} == {"thin"}
    assert man["style"] == "bw"


def test_theme_style_bw_boxes_the_inputs_of_a_foreign_workbook(outside_tmp: Path) -> None:
    """W1: on a workbook the plugin did not build, theme --style bw marks the inputs by their box."""
    import openpyxl
    src = _foreign(outside_tmp / "plan.xlsx")
    out = outside_tmp / "plan_bw.xlsx"
    proc = _rotm("theme", str(src), "-o", str(out), "--style", "bw",
                 env=dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1"))
    assert proc.returncode == 0, proc.stdout[-2000:]
    c = openpyxl.load_workbook(out)["Model"]["B4"]               # a typed number: an input
    assert c.fill.fill_type in (None, "none")
    assert {c.border.left.style, c.border.right.style, c.border.top.style, c.border.bottom.style} == {"thin"}


def test_theme_refuses_a_style_it_cannot_apply_whole(tmp_path: Path) -> None:
    """W1: a check cell that holds a value other than 0 or 1 cannot take bw's check format: refused, nothing
    written, the manifest keeps no style."""
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    man = _manifest(dest)
    sheet, cell = man["master_check"].split("!")
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    wb[sheet][cell] = 7
    wb.save(dest / "model.xlsx")
    before = (dest / "model.xlsx").read_bytes()
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", env=_env(tmp_path))
    assert proc.returncode == 2, proc.stdout[-2000:]
    assert "cannot be applied whole" in proc.stdout + proc.stderr
    assert (dest / "model.xlsx").read_bytes() == before
    assert "style" not in _manifest(dest)


def test_theme_align_keeps_merged_headings_centred(tmp_path: Path) -> None:
    """W2 (A-2): theme --align on a merged build leaves the alignment of each merge's first cell as it was."""
    dest = _copy_example(tmp_path)
    assert _build(dest, "--merge-headings").returncode == 0
    before = _merge_alignment(dest / "model.xlsx")
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--align", "--borders", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert _merge_alignment(dest / "model.xlsx") == before and set(before.values()) == {"center"}


# ----------------------------------------------------------------------------- round 1: audit

def test_audit_reports_a_styled_build_whose_style_changed(tmp_path: Path, monkeypatch) -> None:
    """W3 (A-3): build bw, change a bw border value in a scratch copy of the dictionary, audit reports W-STYLE-HASH
    naming the style; a build with no style is not compared."""
    dest = _copy_example(tmp_path, "styled")
    plain = _copy_example(tmp_path, "plain")
    assert _build(dest, "--style", "bw").returncode == 0
    assert _build(plain).returncode == 0
    scratch = tmp_path / "skill"
    shutil.copytree(SKILL, scratch, ignore=shutil.ignore_patterns("__pycache__", "tests", "examples", "templates"))
    path = scratch / "references" / "style_dictionary.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["styles"]["bw"]["set"]["cell_types"]["input"]["border"]["value"]["left"]["style"] = "medium"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    rotm = scratch / "scripts" / "rotm.py"
    env = _env(tmp_path)
    run = lambda *a: subprocess.run([sys.executable, "-P", "-X", "utf8", "-B", str(rotm), *a],  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)
    styled = run("audit", str(dest), "--strict", "--no-record")
    assert styled.returncode == 1 and "W-STYLE-HASH" in styled.stdout and "'bw'" in styled.stdout
    unstyled = run("audit", str(plain), "--strict", "--no-record")
    assert unstyled.returncode == 0 and "W-STYLE-HASH" not in unstyled.stdout
    same = _rotm("audit", str(dest), "--strict", "--no-record", env=env)          # the unchanged dictionary
    assert same.returncode == 0 and "W-STYLE-HASH" not in same.stdout


def test_a_listed_range_over_formulas_is_still_s_merged(tmp_path: Path) -> None:
    """W8 (A-8): a range that the manifest lists but that covers SUM formulas fails a strict audit."""
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest, "--merge-headings").returncode == 0
    man = _manifest(dest)
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    ws = wb["calc"]
    target = next(f"D{r}:F{r}" for r in range(5, 60)
                  if isinstance(ws[f"E{r}"].value, str) and ws[f"E{r}"].value.startswith("=SUM"))
    ws.merge_cells(target)
    wb.save(dest / "model.xlsx")
    man["layout"]["merged"]["calc"].append(target)
    (dest / "model.manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    audit = _rotm("audit", str(dest / "model.xlsx"), "--strict", "--rules", "S-MERGED", "--no-record",
                  env=_env(tmp_path))
    assert audit.returncode == 1 and "S-MERGED" in audit.stdout and target in audit.stdout


# ----------------------------------------------------------------------------- round 1: spec and reports

def test_the_spec_style_is_checked_also_under_style_on_the_command_line(tmp_path: Path) -> None:
    """W9 (A-9): build --style bw on a spec with "style": "neon" is refused naming the key."""
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["style"] = "neon"
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    proc = _build(dest, "--style", "bw")
    assert proc.returncode == 2 and '"style"' in proc.stdout + proc.stderr and "neon" in proc.stdout + proc.stderr


def test_layout_that_is_not_an_object_is_refused_naming_merge_headings(tmp_path: Path) -> None:
    """W15 (C-10)."""
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["layout"] = True
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    proc = _build(dest)
    assert proc.returncode == 2 and "merge_headings" in proc.stdout + proc.stderr


def test_the_reports_say_which_style_and_merge_option_were_applied(tmp_path: Path) -> None:
    """W12 (C-5): build names the style and the merge option when given, and says nothing new without them."""
    dest = _copy_example(tmp_path)
    styled = _rotm("build", str(dest), "--force", "--no-power-query", "--style", "candy", "--merge-headings",
                   env=_env(tmp_path))
    assert styled.returncode == 0
    assert "style candy applied" in styled.stdout and "merge_headings on:" in styled.stdout
    off = _rotm("build", str(dest), "--force", "--no-power-query", "--no-merge-headings", env=_env(tmp_path))
    assert "merge_headings off: no heading merged" in off.stdout and "style " not in off.stdout.split("applied")[0][-40:]
    plain = _rotm("build", str(dest), "--force", "--no-power-query", env=_env(tmp_path))
    assert "applied (the manifest" not in plain.stdout and "merge_headings" not in plain.stdout


def test_no_merge_headings_overrides_the_spec_and_is_recorded(tmp_path: Path) -> None:
    """W14 (C-7): --no-merge-headings wins over a spec that sets merge_headings true, and the manifest records it."""
    import openpyxl
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["layout"] = {"merge_headings": True}
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    assert _build(dest, "--no-merge-headings").returncode == 0
    assert _manifest(dest)["layout"] == {"merge_headings": False, "merged": {}}
    assert not any(ws.merged_cells.ranges for ws in openpyxl.load_workbook(dest / "model.xlsx").worksheets)
    help_text = _rotm("build", "-h").stdout
    assert "(the default)" not in help_text.split("--no-merge-headings", 1)[1][:300]


# ----------------------------------------------------------------------------- round 2

def _look(path: Path, man: dict) -> dict:
    """sheet!cell -> (font colour, fill, border, bold, italic, number format) of every cell build typed."""
    from lib import manifest as mmod
    from lib import workbook
    info = workbook.open_workbook(path)
    out = {}
    for s in info.sheets:
        ranges = mmod.cell_type_ranges(man, s.name)
        for c in s.iter_cells():
            if mmod.cell_type_at(ranges, c.row, c.col) is not None:
                out[f"{s.name}!{c.coord}"] = (c.font_color, c.fill, repr(sorted((c.border or {}).items())), c.bold,
                                              c.italic, c.number_format)
    return out


@pytest.mark.parametrize("before, after", (("bw", "maximus"), ("bw", "candy"), ("candy", "bw")))
def test_theme_restyles_a_styled_build_whole(before: str, after: str, tmp_path: Path) -> None:
    """R1: theme --in-place --style AFTER on a BEFORE build leaves nothing of BEFORE: the strict audit exits 0, the
    manifest names AFTER, and every typed cell has the colours, fills, borders, bold, italic and number format of a
    build made directly in AFTER."""
    dest = _copy_example(tmp_path, "restyled")
    direct = _copy_example(tmp_path, "direct")
    assert _build(dest, "--style", before).returncode == 0
    assert _build(direct, "--style", after).returncode == 0
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", after, env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    audit = _rotm("audit", str(dest), "--strict", "--no-record", env=_env(tmp_path))
    assert audit.returncode == 0, audit.stdout[-3000:]
    assert _manifest(dest)["style"] == after
    got, want = _look(dest / "model.xlsx", _manifest(dest)), _look(direct / "model.xlsx", _manifest(direct))
    bad = [k for k in want if got.get(k) != want[k]]
    assert len(want) > 1000 and bad == [], [(k, got.get(k), want[k]) for k in bad[:5]]


def _sheet_part(xlsx: Path, name: str) -> str:
    import zipfile
    from lib import workbook
    with zipfile.ZipFile(xlsx) as z:
        return dict(workbook._sheet_parts(z))[name]


def _rewrite_part(xlsx: Path, part: str, old: str, new: str) -> None:
    import zipfile
    tmp = xlsx.with_suffix(".tmp")
    with zipfile.ZipFile(xlsx) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            data = zi.read(it.filename)
            if it.filename == part:
                text = data.decode("utf-8")
                assert text.count(old) == 1
                data = text.replace(old, new).encode("utf-8")
            zo.writestr(it, data)
    tmp.replace(xlsx)


@pytest.mark.parametrize("old, new, cell, value", (("B4:J4", "B4:K4", "K4", 123), ("B12:J12", "B12:K12", "K12", "=1+1")))
def test_a_listed_merge_over_a_hidden_value_or_formula_is_s_merged(old: str, new: str, cell: str, value,
                                                                   tmp_path: Path) -> None:
    """R2: openpyxl reads the covered cells of a merge as empty; a listed range widened in the XML over a typed
    value or a formula still gives S-MERGED."""
    import openpyxl
    dest = _copy_example(tmp_path)
    assert _build(dest, "--merge-headings").returncode == 0
    man = _manifest(dest)
    assert old in man["layout"]["merged"]["calc"]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    wb["calc"][cell] = value
    wb.save(dest / "model.xlsx")
    _rewrite_part(dest / "model.xlsx", _sheet_part(dest / "model.xlsx", "calc"), f'ref="{old}"', f'ref="{new}"')
    man["layout"]["merged"]["calc"] = [new if r == old else r for r in man["layout"]["merged"]["calc"]]
    (dest / "model.manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    assert openpyxl.load_workbook(dest / "model.xlsx")["calc"][cell].value is None   # what openpyxl shows
    audit = _rotm("audit", str(dest / "model.xlsx"), "--strict", "--no-record", env=_env(tmp_path))
    assert audit.returncode == 1 and "S-MERGED" in audit.stdout and new in audit.stdout, audit.stdout[-2000:]


def test_theme_style_with_number_formats_on_a_fresh_build_is_not_refused(tmp_path: Path) -> None:
    """R3: on a model just built (no cached values) theme --style bw --number-formats writes the style: build's
    check formulas give 0 or 1, so a missing cached value is harmless; the strict audit then exits 0."""
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", "--number-formats",
                 env=_env(tmp_path))
    assert proc.returncode == 0 and "hold a value other than 0 or 1" not in proc.stdout + proc.stderr, \
        proc.stdout[-2000:] + proc.stderr[-1000:]
    assert _rotm("audit", str(dest), "--strict", "--no-record", env=_env(tmp_path)).returncode == 0


def test_a_scratch_dictionary_drives_the_build_and_the_hash_check(tmp_path: Path) -> None:
    """R4 and the ruled extra test: with a copy of the skill whose candy input fill is changed, a candy build has the
    changed fill; with a base value changed that bw keeps (rule_line), a bw build made with the shipped dictionary
    gets W-STYLE-HASH saying the dictionary differs for style 'bw'."""
    import openpyxl
    scratch = tmp_path / "skill"
    shutil.copytree(SKILL, scratch, ignore=shutil.ignore_patterns("__pycache__", "tests", "examples", "templates"))
    path = scratch / "references" / "style_dictionary.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["styles"]["candy"]["set"]["colors"]["candy_input_fill"]["value"] = "ABCDEF"
    data["colors"]["rule_line"]["value"] = "707070"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    env = _env(tmp_path)
    run = lambda *a: subprocess.run([sys.executable, "-P", "-X", "utf8", "-B", str(scratch / "scripts" / "rotm.py"),  # noqa: E731
                                     *a], capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)
    candy = _copy_example(tmp_path, "candy")
    assert run("build", str(candy), "--force", "--no-power-query", "--quiet", "--style", "candy").returncode == 0
    man = _manifest(candy)
    first = next(rng for rng, ct in man["cell_types"]["inputs"] if ct == "input").split(":")[0]
    assert openpyxl.load_workbook(candy / "model.xlsx")["inputs"][first].fill.fgColor.rgb[-6:] == "ABCDEF"
    bw = _copy_example(tmp_path, "bw")
    assert _build(bw, "--style", "bw").returncode == 0                   # the shipped dictionary
    out = run("audit", str(bw), "--strict", "--no-record").stdout
    assert "W-STYLE-HASH" in out and "differs from the current dictionary for style 'bw'" in out


# ----------------------------------------------------------------------------- v11b: a style name may start with a digit

@pytest.mark.parametrize("how", ("option", "spec", "alias"))
def test_a_style_name_that_starts_with_a_digit_resolves_to_its_canonical_name(how: str, tmp_path: Path) -> None:
    """v11b: --style 365career, "style": "365career" in the specification and the alias 365careers all give the
    canonical 365career in the manifest and on the cover legend; the strict audit passes."""
    import openpyxl
    dest = _copy_example(tmp_path)
    if how == "spec":
        spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
        spec["style"] = "365career"
        (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
        proc = _build(dest)
    else:
        proc = _build(dest, "--style", "365career" if how == "option" else "365careers")
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(dest)["style"] == "365career"
    cover = openpyxl.load_workbook(dest / "model.xlsx")["cover"]
    assert any(c.value == "Cell types (style 365career)" for row in cover.iter_rows() for c in row)
    audit = _rotm("audit", str(dest), "--strict", "--no-record", env=_env(tmp_path))
    assert audit.returncode == 0, audit.stdout[-3000:]


def test_a_name_near_365career_is_refused_with_the_nearest_name_and_nothing_is_written(tmp_path: Path) -> None:
    """v11b: 365carer on build, in the specification and on theme is refused with "did you mean '365career'?" and
    nothing is written."""
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0

    def folder() -> dict:
        """v11b fix pass (F14): every file of the model folder, nested ones included: relative path -> bytes."""
        return {p.relative_to(dest).as_posix(): p.read_bytes() for p in sorted(dest.rglob("*")) if p.is_file()}

    before = folder()
    proc = _build(dest, "--style", "365carer")
    assert proc.returncode == 2 and "did you mean '365career'" in proc.stdout + proc.stderr, proc.stdout[-2000:]
    assert folder() == before
    theme = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "365carer", env=_env(tmp_path))
    assert theme.returncode == 2 and "did you mean '365career'" in theme.stdout + theme.stderr
    assert folder() == before                                             # no backup, no new or changed file
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    spec["style"] = "365carer"
    (dest / "model.spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    before = folder()                                                     # the changed specification included
    proc = _build(dest)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 2 and '"style"' in out and "did you mean '365career'" in out
    assert folder() == before


def test_the_schemas_take_a_style_name_that_starts_with_a_digit() -> None:
    """v11b: the dictionary's style keys and the manifest's "style" take a first digit; an upper-case letter, a
    hyphen or an underscore as first character is still refused; a colour key still starts with a letter."""
    from lib import schemas
    import re
    assert re.fullmatch(schemas.STYLE_NAME_RE, "365career") and re.fullmatch(schemas.STYLE_NAME_RE, "bw")
    for bad in ("_x", "-x", "X365", "365 career", ""):
        assert not re.fullmatch(schemas.STYLE_NAME_RE, bad), bad
    man = {"rotm_manifest": 1, "workbook": "model.xlsx", "sheets": [], "style": "365career"}
    assert schemas.validate(man, "manifest") == []
    assert schemas.validate(dict(man, style="-365"), "manifest") != []
    data = common.read_json(dictionary.default_path())
    data["colors"]["365_navy"] = {"value": "002060", "source": "PM"}
    assert any("colors" in e.line() for e in schemas.validate(data, "dictionary"))


@pytest.mark.parametrize("name", STYLES)
def test_a_built_style_has_the_dictionary_bold_and_italic(name: str, tmp_path: Path) -> None:
    """v11b: every cell build typed has the bold and italic of its cell type in the style (cfi sets total bold
    off), read from the dictionary, with the font colour, fill and border. v11b fix pass (F5): the expectation is
    read from the dictionary data, not from the helper build writes with, and the empty typed cells are compared."""
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", name).returncode == 0
    data = dictionary.load_dictionary(style=name).data
    bad, seen, empty = _dictionary_mismatches(dest / "model.xlsx", _manifest(dest), data,
                                              ("font_color", "fill", "border", "bold", "italic"))
    assert seen > 1000 and empty > 0 and bad == [], bad[:10]


def test_the_dictionary_check_finds_a_writer_helper_that_returns_a_wrong_value(tmp_path: Path, monkeypatch) -> None:
    """v11b fix pass (F5): the check above fails when the helper build writes with (styles.expected_style) gives a
    wrong value: total cells bold in cfi, where the dictionary says not bold. Built in this process, so the patched
    helper is the one build uses."""
    from lib import build, styles
    dest = _copy_example(tmp_path)
    real = styles.expected_style

    def wrong(dictionary_, cell_type, **kw):
        exp = real(dictionary_, cell_type, **kw)
        return dict(exp, bold=True) if cell_type == "total" else exp

    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    monkeypatch.setattr(styles, "expected_style", wrong)
    monkeypatch.setattr(styles, "_OBJECTS", {})
    rep = build.build(dest, force=True, power_query=False, style="cfi")
    assert rep.exit_code == 0
    data = dictionary.load_dictionary(style="cfi").data
    assert data["cell_types"]["total"]["bold"]["value"] is False
    bad, seen, _empty = _dictionary_mismatches(dest / "model.xlsx", _manifest(dest), data, ("bold",))
    assert seen > 1000 and bad and all(" total bold True expected False" in x for x in bad), bad[:5]


# ----------------------------------------------------------------------------- v11b: restyle every ordered pair

def _color_key(color) -> object:
    """v11b fix pass (F6): a colour by its kind: RRGGBB for RGB (black 000000 and no colour both None), a theme
    colour by (index, tint), an indexed colour by its index; two different theme colours never compare equal."""
    if color is None:
        return None
    if color.type == "theme":
        return ("theme", color.theme, round(float(color.tint or 0), 6))
    if color.type == "indexed":
        return ("indexed", color.indexed)
    rgb = str(color.rgb)[-6:].upper() if isinstance(color.rgb, str) else None
    return None if rgb == "000000" else rgb


def _all_cells_look(path: Path) -> dict:
    """sheet!cell -> (font name, size, colour, bold, italic, fill, the four border sides, number format) of every
    cell openpyxl holds, typed or empty; v11b fix pass (F1, F6): also "(named) rotm X" -> the definition of each of
    the plugin's named styles, and colours by kind (theme index and tint, not only .rgb)."""
    import openpyxl
    wb = openpyxl.load_workbook(path)

    def side(s) -> tuple:
        return (s.style, _color_key(s.color)) if s is not None and s.style else (None, None)

    def look(font, fill, border, number_format) -> tuple:
        fl = _color_key(fill.fgColor) if fill is not None and fill.fill_type == "solid" else None
        return (font.name, float(font.sz) if font.sz is not None else None, _color_key(font.color), bool(font.b),
                bool(font.i), fl, side(border.left), side(border.right), side(border.top), side(border.bottom),
                number_format)

    out = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                # v11c T3-4: the horizontal alignment too (last, so the indexes above stay)
                out[f"{ws.title}!{c.coordinate}"] = look(c.font, c.fill, c.border, c.number_format) + (
                    c.alignment.horizontal if c.alignment is not None else None,
                    getattr(c, "style", None))                # v11c T4-2: the named cell style
    for ns in wb._named_styles:
        if ns.name.startswith("rotm "):
            out[f"(named) {ns.name}"] = look(ns.font, ns.fill, ns.border, ns.number_format) + (
                ns.alignment.horizontal, bool(ns.alignment.wrapText), bool(ns.protection.locked))
    return out


def _look_differences(got: dict, want: dict) -> list:
    """Every key of either workbook (cells present in one only included) whose look differs."""
    return [(k, got.get(k), want.get(k)) for k in sorted(set(got) | set(want)) if got.get(k) != want.get(k)]


def test_the_look_comparison_tells_theme_colours_and_extra_cells_apart(tmp_path: Path) -> None:
    """v11b fix pass (F6): the restyle matrix's comparison finds a cell present only in the result and two
    different theme colours (which share the same .rgb in openpyxl)."""
    import openpyxl
    from openpyxl.styles import Font
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    for path, theme, extra in ((a, 4, False), (b, 5, True)):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["B2"] = "x"
        ws["B2"].font = Font(name="Arial", sz=9, color=openpyxl.styles.colors.Color(theme=theme))
        if extra:
            ws["C3"].font = Font(name="Arial", sz=9, color="FFFF0000")
        wb.save(path)
    ga, gb = _all_cells_look(a), _all_cells_look(b)
    assert ga["Sheet!B2"][2] != gb["Sheet!B2"][2]
    keys = [k for k, _x, _y in _look_differences(ga, gb)]
    assert "Sheet!B2" in keys and "Sheet!C3" in keys


@pytest.fixture(scope="module")
def built_styles(tmp_path_factory) -> dict:
    """One build of the worked example in each style (no merge), and the look of every cell of each."""
    root = tmp_path_factory.mktemp("styles")
    out = {}
    for name in STYLES:
        dest = root / f"d_{name}"
        shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", "reports"))
        proc = _build(dest, "--style", name, "--no-merge-headings")
        assert proc.returncode == 0, proc.stdout[-2000:]
        out[name] = (dest, _all_cells_look(dest / "model.xlsx"))
    return out


@pytest.mark.parametrize("before, after", [(a, b) for a in STYLES for b in STYLES if a != b],
                         ids=[f"{a}-{b}" for a in STYLES for b in STYLES if a != b])
def test_theme_restyles_every_ordered_pair_and_leaves_nothing_of_the_first(before: str, after: str, built_styles,
                                                                           tmp_path: Path) -> None:
    """v11b: theme --in-place --style AFTER on a BEFORE build: the full strict audit exits 0, the manifest names
    AFTER, and every cell of the workbook, typed or left empty by build (the cover legend's blank header and unit
    cells), has the font, colour, bold, italic, fill, borders and number format of a build made directly in AFTER.
    The styles set kinds of property no style set before v11b (a title fill, a link fill, total bold off, hair and
    medium rules, heading and note colours), so every ordered pair of the six styles is run."""
    src, _ = built_styles[before]
    dest = tmp_path / "m"
    shutil.copytree(src, dest)
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", after, env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    audit = _rotm("audit", str(dest), "--strict", "--no-record", env=_env(tmp_path))
    assert audit.returncode == 0, audit.stdout[-3000:]
    assert _manifest(dest)["style"] == after
    got, want = _all_cells_look(dest / "model.xlsx"), built_styles[after][1]
    bad = _look_differences(got, want)                 # v11b fix pass (F6): both sides' keys, named styles too
    if before == "candy":
        # v11c slice 2 (brief section 4): the band cells of a candy build stay as blank typed heading cells with the
        # new look's heading format, so they differ from the empty cells of a direct build; none keeps a fill
        band = {f"{s}!{common.col_letter(c)}{r}" for s, r, c in _band_cells_of(dest)}
        assert band and all(got[k][5] is None for k in band)
        bad = [x for x in bad if x[0] not in band]
    assert len(want) > 2000 and sum(k.startswith("(named) ") for k in want) >= 18 and bad == [], bad[:5]


@pytest.mark.parametrize("before, after", (("maximus", "cfi"), ("cfi", "365career"), ("365career", "mckinsey")))
def test_theme_restyles_a_merged_build_and_leaves_nothing_of_the_first(before: str, after: str,
                                                                       tmp_path: Path) -> None:
    """v11b: the same on builds with merged headings (the title fill of cfi lies on a merged title)."""
    dest, direct = _copy_example(tmp_path, "restyled"), _copy_example(tmp_path, "direct")
    assert _build(dest, "--style", before, "--merge-headings").returncode == 0
    assert _build(direct, "--style", after, "--merge-headings").returncode == 0
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", after, env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert _rotm("audit", str(dest), "--strict", "--no-record", env=_env(tmp_path)).returncode == 0
    got, want = _all_cells_look(dest / "model.xlsx"), _all_cells_look(direct / "model.xlsx")
    bad = _look_differences(got, want)                 # v11b fix pass (F6)
    assert bad == [], bad[:5]


# ----------------------------------------------------------------------------- v11b fix pass: theme

def _named_definitions(path: Path) -> dict:
    """The plugin's named styles of a workbook, read with openpyxl: name -> (font, fill, borders, number format,
    alignment, locking), colours by kind."""
    return {k: v for k, v in _all_cells_look(path).items() if k.startswith("(named) ")}


def test_theme_gives_the_named_styles_the_definition_of_a_fresh_build(tmp_path: Path) -> None:
    """v11b fix pass (F1): after theme --style bw on a cfi build, every "rotm" named style has the definition a
    fresh bw build gives it, and a named style applied to a new cell gives the bw look, not the cfi one."""
    import openpyxl
    dest, direct = _copy_example(tmp_path, "restyled"), _copy_example(tmp_path, "direct")
    assert _build(dest, "--style", "cfi").returncode == 0
    assert _build(direct, "--style", "bw").returncode == 0
    assert _named_definitions(dest / "model.xlsx") != _named_definitions(direct / "model.xlsx")
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert "T-NAMED-STYLES" in proc.stdout
    got, want = _named_definitions(dest / "model.xlsx"), _named_definitions(direct / "model.xlsx")
    assert len(want) >= 18 and got == want, [(k, got.get(k), want[k]) for k in want if got.get(k) != want[k]][:3]
    looks = []
    for folder in (dest, direct):
        wb = openpyxl.load_workbook(folder / "model.xlsx")
        wb["notes"]["Z99"].style = "rotm input"
        wb.save(folder / "applied.xlsx")
        looks.append(_all_cells_look(folder / "applied.xlsx")["notes!Z99"])
    assert looks[0] == looks[1]
    assert looks[0][2] != "3271D2"                            # not the cfi input blue


@pytest.mark.parametrize("merge", (False, True), ids=("no-merge", "merge"))
def test_theme_makes_the_cover_name_the_style_it_applies(merge: bool, tmp_path: Path) -> None:
    """v11b fix pass (F2): after theme --style mckinsey on a 365career build, the cover's legend heading and the
    Dictionary line of the Build record name mckinsey, as the manifest does, and equal a fresh mckinsey build's
    texts; no other value of the workbook changes, and the alignment of merged cells is unchanged."""
    import openpyxl
    flag = "--merge-headings" if merge else "--no-merge-headings"
    dest, direct = _copy_example(tmp_path, "restyled"), _copy_example(tmp_path, "direct")
    assert _build(dest, "--style", "365career", flag).returncode == 0
    assert _build(direct, "--style", "mckinsey", flag).returncode == 0
    before = openpyxl.load_workbook(dest / "model.xlsx")
    values_before = {(ws.title, c.coordinate): c.value for ws in before.worksheets for row in ws.iter_rows()
                     for c in row}
    merged_before = _merge_alignment(dest / "model.xlsx")
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", "--style", "mckinsey", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert _manifest(dest)["style"] == "mckinsey"
    after = openpyxl.load_workbook(dest / "model.xlsx")
    fresh = openpyxl.load_workbook(direct / "model.xlsx")
    changed = {k: (v, after[k[0]][k[1]].value) for k, v in values_before.items() if after[k[0]][k[1]].value != v}
    assert sorted(v[1] for v in changed.values())[0] == "Cell types (style mckinsey)", changed
    assert len(changed) == 2 and all("365career" in old and "mckinsey" in new for old, new in changed.values())
    for (sheet, coord), (_old, new) in changed.items():
        assert sheet == "cover" and fresh[sheet][coord].value == new
    assert _merge_alignment(dest / "model.xlsx") == merged_before


@pytest.mark.parametrize("mode", ("in-place", "copy"))
def test_theme_that_changes_no_cell_still_records_the_style_in_the_manifest(mode: str, tmp_path: Path) -> None:
    """v11b fix pass (F3): theme --style 365career on a 365career build changes no cell (T-UNCHANGED); the
    manifest beside the result still names the style and the current dictionary, in place and in copy mode, and a
    copy is delivered with its manifest."""
    from lib import dictionary as dict_mod
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "365career").returncode == 0
    man_path = dest / "model.manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    man.pop("style")
    man["dictionary_sha256"] = "0" * 64
    man_path.write_text(json.dumps(man, indent=1), encoding="utf-8")
    args = ["--in-place"] if mode == "in-place" else ["-o", str(dest / "copy.xlsx")]
    proc = _rotm("theme", str(dest / "model.xlsx"), *args, "--style", "365career", env=_env(tmp_path))
    assert proc.returncode == 0 and "T-UNCHANGED" in proc.stdout, proc.stdout[-2000:]
    out = dest / ("model.manifest.json" if mode == "in-place" else "copy.manifest.json")
    assert out.is_file()
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["style"] == "365career"
    assert got["dictionary_sha256"] == dict_mod.load_dictionary(style="365career").sha256
    if mode == "copy":
        assert got["workbook"] == "copy.xlsx" and (dest / "copy.xlsx").is_file()


def test_theme_refuses_when_a_blank_cell_keeps_the_earlier_look_and_writes_nothing(tmp_path: Path,
                                                                                   monkeypatch) -> None:
    """v11b fix pass (F4): the check that confirms a restyle reads the empty typed cells. When the written copy
    still has the cfi medium blue rule on the blank cover header C22 after theme --style bw (the writer made to
    miss it), theme refuses (T-STYLE-INCOMPLETE): the workbook, the manifest and the folder are byte for byte as
    before. Run in this process, so the patched writer is the one theme uses."""
    import openpyxl
    from openpyxl.styles import Border, Side
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "cfi", "--no-merge-headings").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    assert wb["cover"]["C22"].value is None and wb["cover"]["C22"].border.bottom.style == "medium"
    before = {p.relative_to(dest).as_posix(): p.read_bytes() for p in sorted(dest.rglob("*")) if p.is_file()}
    real = theme._write_openpyxl

    def missing_one(src, out, *a, **kw):
        real(src, out, *a, **kw)
        w = openpyxl.load_workbook(out)
        w["cover"]["C22"].border = Border(bottom=Side(style="medium", color="FF3271D2"))
        w.save(out)

    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    monkeypatch.setattr(theme, "_write_openpyxl", missing_one)
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="bw")
    codes = [x.rule for x in rep.findings]
    assert rep.exit_code != 0 and "T-STYLE-INCOMPLETE" in codes and "T-RESIDUAL" in codes, codes
    assert not rep.data["written"]
    after = {p.relative_to(dest).as_posix(): p.read_bytes() for p in sorted(dest.rglob("*")) if p.is_file()}
    assert after == before


def test_the_residual_check_reads_the_line_two_cells_share() -> None:
    """v11b fix pass: Excel keeps the line between two cells on one of them. A header whose bottom rule is held as
    the top of the cell below is not a difference; the same header with no line there is."""
    from types import SimpleNamespace
    import openpyxl
    from openpyxl.styles import Border, Side
    from lib import theme
    thin = Side(style="thin", color="FF000000")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["D6"].border = Border(top=thin, bottom=thin, left=thin, right=thin)
    head = SimpleNamespace(expected={"border": {"bottom": {"style": "thin", "color": "000000"}}})
    inp = SimpleNamespace(expected={"border": {s: {"style": "thin", "color": "000000"}
                                               for s in ("top", "bottom", "left", "right")}})
    by_key = {(ws.title, "D5"): head, (ws.title, "D6"): inp}
    assert theme._shared_edge_holds(ws, "D5", head, by_key)
    ws["D6"].border = Border(bottom=thin, left=thin, right=thin)
    assert not theme._shared_edge_holds(ws, "D5", head, by_key)
    ws["D5"].border = Border(bottom=Side(style="medium", color="FF3271D2"))
    assert not theme._shared_edge_holds(ws, "D5", head, by_key)
    ws["D5"].border = Border(bottom=thin)                      # the line is held here: D6's top reads as shared
    assert theme._shared_edge_holds(ws, "D6", inp, by_key)


def _cover_values(xlsx: Path) -> dict:
    import openpyxl
    ws = openpyxl.load_workbook(xlsx)["cover"]
    return {c.coordinate: c.value for c in ws._cells.values() if c.value is not None}


def test_theme_leaves_a_cover_without_builds_legend_unchanged(tmp_path: Path, monkeypatch) -> None:
    """v11b pass 2 (R1): theme writes the style name only into the two cells build wrote for it, found by build's
    own place and form. With the legend heading removed and the purpose text set to "Cell types", theme changes no
    cover value and warns T-COVER-STYLE."""
    import openpyxl
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "365career", "--no-merge-headings").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    ws = wb["cover"]
    legend = [c for c in ws._cells.values() if c.value == "Cell types (style 365career)"]
    assert len(legend) == 1 and ws["B5"].value not in (None, "Cell types")
    legend[0].value = None
    ws["B5"] = "Cell types"
    wb.save(dest / "model.xlsx")
    before = _cover_values(dest / "model.xlsx")
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="mckinsey")
    assert "T-COVER-STYLE" in [x.rule for x in rep.findings]
    assert _cover_values(dest / "model.xlsx") == before


def test_theme_reads_a_named_style_with_no_entry_for_an_unused_side(tmp_path: Path, monkeypatch) -> None:
    """v11b pass 2 (R2): a valid named style whose border has no entry for a side it does not draw (the empty
    <left/> elements removed from styles.xml) does not crash theme, with or without --dry-run."""
    import re
    import zipfile
    import openpyxl
    from lib import styles, theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "cfi", "--no-merge-headings").returncode == 0
    src = dest / "model.xlsx"
    tmp = dest / "edited.xlsx"
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/styles.xml":
                text = data.decode("utf-8")
                text, n = re.subn("<left */>", "", text)
                assert n > 0
                data = text.encode("utf-8")
            zout.writestr(item, data)
    tmp.replace(src)
    wb = openpyxl.load_workbook(src)
    none_sides = [ns.name for ns in wb._named_styles if ns.border is not None and ns.border.left is None]
    assert none_sides, "the edit left no named style without a left entry"
    for ns in wb._named_styles:
        styles.named_style_signature(ns)
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    dry = theme.theme_workbook(src, in_place=True, style="bw", dry_run=True)
    assert dry.exit_code == 0, [(x.rule, x.message) for x in dry.findings if x.severity != "info"]
    rep = theme.theme_workbook(src, in_place=True, style="bw")
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]


@pytest.mark.parametrize("before", ("no-file", "earlier-pair"))
@pytest.mark.parametrize("change", ("restyle", "unchanged"))
def test_theme_removes_a_copy_whose_manifest_cannot_be_written(change: str, before: str, tmp_path: Path,
                                                               monkeypatch) -> None:
    """v11b pass 2 (R3), pass 3 (S2): when the manifest beside a copy cannot be written, the exit code is not 0
    (T-MANIFEST) and the folder keeps what it had at the output path: nothing (the new copy is removed), or the
    earlier workbook and manifest byte for byte; never a workbook without its manifest. After a restyle and when
    no cell needed a change."""
    from lib import common
    from lib import manifest as mmod
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "cfi", "--no-merge-headings").returncode == 0

    def fail(*a, **kw):
        raise OSError("injected write failure")

    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    monkeypatch.setattr(mmod, "write_manifest", fail)
    out = dest / "copy.xlsx"
    if before == "earlier-pair":
        out.write_bytes(b"earlier workbook")
        (dest / "copy.manifest.json").write_bytes(b'{"earlier": true}')
    snap = {x.name: x.read_bytes() for x in dest.iterdir() if x.is_file()}
    rep = theme.theme_workbook(dest / "model.xlsx", out=out, style="bw" if change == "restyle" else "cfi")
    codes = [x.rule for x in rep.findings]
    assert rep.exit_code != common.EXIT_OK and "T-MANIFEST" in codes, codes
    assert {x.name: x.read_bytes() for x in dest.iterdir() if x.is_file()} == snap
    assert not rep.data.get("written")


def test_theme_restyles_a_typed_cell_missing_from_the_sheet(tmp_path: Path, monkeypatch) -> None:
    """v11b pass 2 (R4): the cover's blank typed cell C22 removed from the sheet (its manifest entry kept) gets the
    look a fresh bw build gives it; the dictionary check of the tests reports such a cell as missing."""
    import openpyxl
    from lib import theme
    dest, fresh = _copy_example(tmp_path), _copy_example(tmp_path / "f")
    assert _build(dest, "--style", "cfi", "--no-merge-headings").returncode == 0
    assert _build(fresh, "--style", "bw", "--no-merge-headings").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    del wb["cover"]._cells[(22, 3)]
    wb.save(dest / "model.xlsx")
    bad, _, _ = _dictionary_mismatches(dest / "model.xlsx", _manifest(dest),
                                       dictionary.load_dictionary(style="cfi").data, ("border",))
    assert "cover!R22C3 missing from the sheet" in bad
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="bw")
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]
    got = openpyxl.load_workbook(dest / "model.xlsx")["cover"]["C22"]
    want = openpyxl.load_workbook(fresh / "model.xlsx")["cover"]["C22"]
    assert _cell_look(got) == _cell_look(want)
    bad, _, _ = _dictionary_mismatches(dest / "model.xlsx", _manifest(dest),
                                       dictionary.load_dictionary(style="bw").data, ("font_color", "fill", "border"))
    assert bad == [], bad[:5]


@pytest.mark.parametrize("case", ("own-sentence", "moved-text"))
def test_theme_changes_only_the_exact_text_build_wrote(case: str, tmp_path: Path, monkeypatch) -> None:
    """v11b pass 3 (S1): theme changes a cover text only when it equals exactly the text build wrote for the state
    the manifest records, in build's place. A Dictionary cell rewritten into another sentence of the same form, or
    build's exact line moved away from its labels, is left as it is (T-COVER-STYLE)."""
    import openpyxl
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "365career", "--no-merge-headings").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    ws = wb["cover"]
    line = [c for c in ws._cells.values() if isinstance(c.value, str) and "overrides applied" in c.value]
    assert len(line) == 1
    if case == "own-sentence":
        line[0].value = "Budget review; overrides applied: board approved"
    else:
        ws["E80"] = line[0].value
        line[0].value = None
    wb.save(dest / "model.xlsx")
    before = _cover_values(dest / "model.xlsx")
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="mckinsey")
    assert "T-COVER-STYLE" in [x.rule for x in rep.findings]
    assert _cover_values(dest / "model.xlsx") == before


@pytest.mark.parametrize("outcome", ("success", "manifest-fails"))
def test_theme_keeps_an_unrelated_file_named_like_its_backup(outcome: str, tmp_path: Path, monkeypatch) -> None:
    """v11b pass 3 (T1): theme's backup of the earlier output has a unique name of its own. An unrelated file named
    `copy.xlsx.rotm_prev` stays byte for byte as it was after a successful copy and after a failed manifest write,
    and no temporary file is left in the folder."""
    from lib import manifest as mmod
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "cfi", "--no-merge-headings").returncode == 0
    out = dest / "copy.xlsx"
    out.write_bytes(b"earlier workbook")
    (dest / "copy.manifest.json").write_bytes(b'{"earlier": true}')
    other = dest / "copy.xlsx.rotm_prev"
    other.write_bytes(b"the user's own file")
    names = {x.name for x in dest.iterdir()}
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    if outcome == "manifest-fails":
        def fail(*a, **kw):
            raise OSError("injected write failure")
        monkeypatch.setattr(mmod, "write_manifest", fail)
    rep = theme.theme_workbook(dest / "model.xlsx", out=out, style="bw")
    assert (rep.exit_code == 0) == (outcome == "success"), [(x.rule, x.message) for x in rep.findings
                                                            if x.severity != "info"]
    assert other.read_bytes() == b"the user's own file"
    assert {x.name for x in dest.iterdir()} == names


# ----------------------------------------------------------------------------- v11c slice 2: the section band

def _typed(dest: Path) -> dict:
    """(sheet, row, col) -> cell type of every coordinate the manifest records."""
    from lib import manifest as mmod
    man = _manifest(dest)
    out = {}
    for e in man["sheets"]:
        for c1, r1, c2, r2, t in mmod.cell_type_ranges(man, e["name"]):
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    out[(e["name"], r, c)] = t
    return out


def _band_cells_of(dest: Path) -> list:
    """(sheet, row, col) of the band cells of a built model: typed heading, not in the label column, in a row whose
    label-column cell is a heading (the cover legend's heading sample in column D is not band)."""
    typed = _typed(dest)
    return sorted(k for k, t in typed.items() if t == "heading" and k[2] != 2
                  and typed.get((k[0], k[1], 2)) == "heading")


def test_only_a_heading_fill_makes_a_band() -> None:
    """v11c slice 2: the trigger is the merged value cell_types.heading.fill, no new key; candy is the only style
    that sets it, and the base value is null."""
    from lib import styles
    assert [n for n in (None,) + STYLES if styles.has_band(dictionary.load_dictionary(style=n))] == ["candy"]
    data = json.loads((SKILL / "references" / "style_dictionary.json").read_text(encoding="utf-8"))
    assert data["cell_types"]["heading"]["fill"]["value"] is None
    d = dictionary.load_dictionary(style="candy")
    st = d.style("heading")
    assert (st.fill, st.font_color, st.bold) == ("1F3864", "FFFFFF", True)


@pytest.mark.parametrize("case", ("last-grid-column-merged", "last-grid-column", "later-cell-written",
                                  "no-header-run", "earlier-band-kept"))
def test_band_cells_follow_the_rule(case: str) -> None:
    """v11c slice 2, point 4: the band rule on its own (styles.band_cells). A band ends at the end of the widest
    column-header run of the sheet and starts after the heading's own cell or merged range; it stops before a cell
    of another type (never written over a cell build wrote) and never goes past the grid; a sheet with no header
    run ends its band at its last typed column."""
    from lib import styles
    last = 16384                                   # XFD, the last column of the grid
    if case.startswith("last-grid-column"):
        types = {(4, 2): "heading"}
        types.update({(5, c): "col_header" for c in range(2, last + 1)})
        merged = ["B4:XFD4"] if case.endswith("merged") else []
        got = styles.band_cells(types, merged)
        assert got == ([] if merged else [(4, c) for c in range(3, last + 1)])
    elif case == "later-cell-written":
        types = {(4, 2): "heading", (4, 6): "unit"}
        types.update({(5, c): "col_header" for c in range(2, 9)})       # run B..H
        assert styles.band_cells(types) == [(4, 3), (4, 4), (4, 5)]      # stops before F, never over it
    elif case == "no-header-run":
        # v11c T3-2, T3-5: the band ends where the longest heading text ends, not at the last typed column (F)
        types = {(4, 2): "heading", (6, 2): "row_header", (7, 6): "input"}
        assert styles.band_cells(types) == []
        assert styles.band_cells(types, reach={4: 4}) == [(4, 3), (4, 4)]
    else:
        types = {(4, 2): "heading", (4, 3): "heading", (4, 4): "heading"}
        types.update({(5, c): "col_header" for c in range(2, 6)})
        assert styles.band_cells(types) == [(4, 3), (4, 4), (4, 5)]      # cells banded before count as band


@pytest.mark.parametrize("merge", (False, True), ids=("no-merge", "merge"))
def test_a_candy_build_bands_every_heading_row(merge: bool, tmp_path: Path) -> None:
    """v11c slice 2, point 2: every heading row is navy from column B to the band end (one end per sheet), the
    heading text is white and bold, the band cells are typed heading in the manifest, and no band cell holds a
    value or covers a cell of another type."""
    import openpyxl
    from lib import common as cm
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "candy", "--merge-headings" if merge else "--no-merge-headings").returncode == 0
    typed = _typed(dest)
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    merged = _manifest(dest).get("layout", {}).get("merged", {})
    heads = sorted((s, r) for (s, r, c), t in typed.items() if t == "heading" and c == 2)
    assert len(heads) >= 15
    ends: dict[str, set] = {}
    for s, r in heads:
        ws = wb[s]
        head = ws.cell(row=r, column=2)
        assert head.fill.fgColor.rgb[-6:] == "1F3864" and head.font.color.rgb[-6:] == "FFFFFF" and head.font.b
        start = max([cm.range_bounds(x)[2] for x in merged.get(s, []) if cm.range_bounds(x)[1] == r
                     and cm.range_bounds(x)[0] == 2] or [2]) + 1
        c = start
        while typed.get((s, r, c)) == "heading":
            cell = ws.cell(row=r, column=c)
            assert cell.value is None and cell.fill.fgColor.rgb[-6:] == "1F3864", (s, cell.coordinate)
            c += 1
        assert typed.get((s, r, c)) is None
        ends.setdefault(s, set()).add(c - 1)
    assert all(len(v) == 1 for v in ends.values()), ends
    if merge:
        assert ends["calc"] == {10}                # J, the end of the widest header run of calc
    else:                                          # v11c T4-1: or past it, where the longest heading's bound ends
        reach = max(_reach_of(wb["calc"], r, None) for s, r in heads if s == "calc")
        assert ends["calc"] == {max(10, reach)}


@pytest.mark.parametrize("merge", (False, True), ids=("no-merge", "merge"))
def test_theme_to_candy_adds_the_band_of_a_fresh_build(merge: bool, tmp_path: Path, monkeypatch) -> None:
    """v11c slice 2, point 3 (in short; INT/v11c/band_pairs.py runs all ten pairs): a maximus build restyled to
    candy gets the band cells a fresh candy build has, with its look, and the manifest records them; restyled back
    to maximus, no heading row keeps a fill and the band cells stay typed heading."""
    from lib import theme
    dest, fresh = _copy_example(tmp_path), _copy_example(tmp_path, "fresh")
    layout = "--merge-headings" if merge else "--no-merge-headings"
    assert _build(dest, "--style", "maximus", layout).returncode == 0
    assert _build(fresh, "--style", "candy", layout).returncode == 0
    assert _band_cells_of(dest) == []
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="candy")
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]
    assert "T-BAND" in [x.rule for x in rep.findings]
    assert _typed(dest) == _typed(fresh)
    want = _all_cells_look(fresh / "model.xlsx")
    assert _look_differences(_all_cells_look(dest / "model.xlsx"), want) == []
    band = _band_cells_of(dest)
    assert band
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="maximus")
    assert rep.exit_code == 0
    assert _band_cells_of(dest) == band
    import openpyxl
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    for s, r, c in band + [(s, r, 2) for (s, r, _c) in band]:
        assert wb[s].cell(row=r, column=c).fill.fill_type is None, (s, r, c)


def test_theme_to_candy_without_a_manifest_draws_no_band_and_warns(outside_tmp: Path, monkeypatch) -> None:
    """v11c slice 2, point 4: on a workbook without a manifest no band can be placed. Theme then gives headings no
    fill and the base heading font colour (never white text on one filled cell), warns T-BAND-NONE, and adds no
    band cell; the follow-up audit in candy passes."""
    import openpyxl
    from lib import classify, theme, workbook
    src = outside_tmp / "plan.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Model"
    ws["A1"] = "Revenue plan"
    ws["A3"] = "Volumes"
    for r, row in enumerate((("Item", "2025", "2026"), ("Units", 100, 120), ("Price", 5, 6)), start=4):
        for c, v in enumerate(row, start=1):
            ws.cell(r, c, v)
    wb.save(src)
    heads = [k for k, t in classify.classify_workbook(workbook.open_workbook(src), None).items() if t == "heading"]
    assert heads == [("Model", "A3")]
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    out = outside_tmp / "plan_candy.xlsx"
    rep = theme.theme_workbook(src, out=out, style="candy")
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]
    assert "T-BAND-NONE" in [x.rule for x in rep.findings if x.severity == "warning"]
    assert not rep.data["band_added"]
    res = openpyxl.load_workbook(out)["Model"]
    want = dictionary.load_dictionary().style("heading")
    for c in range(1, 5):
        assert res.cell(row=3, column=c).fill.fill_type is None
    head = res["A3"]
    assert want.font_color != "FFFFFF" and str(head.font.color.rgb)[-6:] == want.font_color and head.font.b
    audit = _rotm("audit", str(out), "--style", "candy", env=dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1"))
    assert audit.returncode == 0, audit.stdout[-2000:]


@pytest.mark.parametrize("how", ("unfilled", "missing"))
def test_audit_finds_a_heading_row_without_its_band(how: str, tmp_path: Path) -> None:
    """v11c slice 2, section 4: with a band look in force, a band cell that lost its fill or is missing from the
    file is S-BAND; the untouched candy build has none."""
    import openpyxl
    from openpyxl.styles import PatternFill
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "candy", "--no-merge-headings").returncode == 0
    clean = _rotm("audit", str(dest), "--strict", "--rules", "S-BAND", env=_env(tmp_path))
    assert clean.returncode == 0 and "S-BAND" not in clean.stdout, clean.stdout[-2000:]
    s, r, c = _band_cells_of(dest)[3]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    if how == "unfilled":
        wb[s].cell(row=r, column=c).fill = PatternFill()
    else:
        del wb[s]._cells[(r, c)]
    wb.save(dest / "model.xlsx")
    audit = _rotm("audit", str(dest), "--strict", "--rules", "S-BAND", env=_env(tmp_path))
    assert audit.returncode != 0 and "S-BAND" in audit.stdout, audit.stdout[-2000:]
    assert f"heading row {r}" in audit.stdout


def _band_bound(text: str, size: float) -> float:
    """v11c T4-1, written out here from the stated values: an upper bound of the heading text's width in column
    units: 1.52 em a narrow character, 1.1 em an East Asian wide or full-width one, 7 pixels a column unit, a margin
    of one unit."""
    import unicodedata
    ems = sum(1.1 if unicodedata.east_asian_width(ch) in "WF" else 1.52 for ch in text)
    return ems * size * 96 / 72 / 7 + 1


def _reach_of(ws, row: int, d) -> int:
    """The last column the heading text in B<row> may reach: the first at which the widths from B hold the bound."""
    from lib import build as bmod
    cell = ws.cell(row=row, column=2)                    # at the size the heading is drawn in
    need, total, col = _band_bound(cell.value, cell.font.sz), 0.0, 2
    while True:
        total += bmod._column_width(ws, col)
        if total >= need:
            return col
        col += 1


def _band_holds(dest: Path, sheet: str, title: str) -> tuple[float, float]:
    """(width in column units of B to the last navy cell of the title's row, the bound of the title)."""
    import openpyxl
    from lib import build as bmod
    ws = openpyxl.load_workbook(dest / "model.xlsx")[sheet]
    row = next(c.row for c in ws["B"] if c.value == title)
    col = 2
    while (ws.cell(row=row, column=col + 1).fill.fgColor.rgb or "")[-6:] == "1F3864":
        col += 1
    width = sum(bmod._column_width(ws, c) for c in range(2, col + 1))
    return width, _band_bound(title, ws.cell(row=row, column=2).font.sz)


@pytest.mark.parametrize("title", ["W" * 85, ("지역별 매출 실적과 목표 대비 차이를 월별로 보여 주는 요약표" * 3)[:60]],
                         ids=["85_W", "korean_60"])
def test_a_band_holds_the_upper_bound_of_its_heading_width(tmp_path: Path, title: str) -> None:
    """v11c T4-1 (aera: 85 letters W drew 850 px of white text on 543 px of navy, because the band counted
    characters): without merge, the band of a heading of wide glyphs is at least the upper bound of the text's
    width, in column units. On summary (header run to G, size 9) both cases were short under T3: 88 and 97 units
    against bounds of 223 and 126."""
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    block = next(x for x in spec["sheets"] if x["name"] == "summary")["blocks"][0]
    block["title"] = title
    (dest / "model.spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    assert _build(dest, "--style", "candy", "--no-merge-headings").returncode == 0
    width, bound = _band_holds(dest, "summary", title)
    assert width >= bound, (width, bound)


def test_a_heading_longer_than_its_band_widens_the_band(tmp_path: Path) -> None:
    """v11c T3-2 (aera: a long title on a narrow band ran on as white text over white cells): without merge, the
    band end of a sheet reaches as far as its longest heading text, so the whole text sits on navy."""
    import openpyxl
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    block = next(x for x in spec["sheets"] if x["name"] == "summary")["blocks"][0]
    block["title"] = ("Year to date by region, with the actual sales, the target and the variance in KRW thousand, "
                      "for every region of the model")
    (dest / "model.spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    assert _build(dest, "--style", "candy", "--no-merge-headings").returncode == 0
    ws = openpyxl.load_workbook(dest / "model.xlsx")["summary"]
    row = next(c.row for c in ws["B"] if c.value == block["title"])
    reach = _reach_of(ws, row, dictionary.load_dictionary(style="candy"))
    assert reach > 7                                       # past G, where the header run ends
    for col in range(2, reach + 1):
        assert ws.cell(row=row, column=col).fill.fgColor.rgb[-6:] == "1F3864", col


@pytest.mark.parametrize("style", ("candy", None), ids=("candy", "default"))
def test_no_text_width_note_for_a_heading_its_band_holds(tmp_path: Path, monkeypatch, style) -> None:
    """v11c T4-4 (aera): I-TEXT-WIDTH runs after the band is made, so a long title that its band holds gets no note
    in candy; the same title in the default look, with no band, still gets one."""
    from lib import build as bmod
    dest = _copy_example(tmp_path)
    spec = json.loads((dest / "model.spec.json").read_text(encoding="utf-8"))
    block = next(x for x in spec["sheets"] if x["name"] == "summary")["blocks"][0]
    block["title"] = ("Year to date by region, with the actual sales, the target and the variance in KRW thousand, "
                      "for every region of the model")
    (dest / "model.spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = bmod.build(dest, force=True, power_query=False, style=style, merge_headings=False)
    notes = [f for f in rep.findings if f.rule == "I-TEXT-WIDTH" and f.sheet == "summary" and f.cell == "B4"]
    assert len(notes) == (0 if style else 1), [f.line() for f in notes]


def test_theme_bands_a_sheet_with_no_header_run_to_its_heading_text(tmp_path: Path, monkeypatch) -> None:
    """v11c T3-5: theme uses build's band function. On a sheet whose manifest records no header run, the band ends
    where the heading text ends, not at the last typed column of the sheet."""
    import openpyxl
    from lib import common as cm
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--style", "maximus", "--no-merge-headings").returncode == 0
    man = _manifest(dest)
    rows = man["cell_types"]["summary"]
    rows += [[rng, "label"] for rng, t in list(rows) if t == "col_header"]
    (dest / "model.manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    ws = openpyxl.load_workbook(dest / "model.xlsx")["summary"]
    heads = [r for (s, r, c), t in _typed(dest).items() if s == "summary" and t == "heading" and c == 2]
    reach = max(_reach_of(ws, r, dictionary.load_dictionary(style="candy")) for r in heads)
    last = max(c for (s, _r, c) in _typed(dest) if s == "summary")
    assert reach < last
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="candy")
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]
    want = [f"{cm.col_letter(c)}{r}" for r in heads for c in range(3, reach + 1)]
    got = [x for rng in rep.data["band_added"].get("summary", []) for x in [rng]]
    expanded = sorted(f"{cm.col_letter(c)}{r}" for rng in got for (c1, r1, c2, r2) in [cm.range_bounds(rng)]
                      for r in range(r1, r2 + 1) for c in range(c1, c2 + 1))
    assert expanded == sorted(want)


def test_a_restyle_to_the_default_look_clears_a_custom_band(tmp_path: Path, monkeypatch) -> None:
    """v11c T3-6 (aera): a band drawn by an override that gives headings a fill, then theme with no style and no
    override (the default look): no band cell keeps a fill."""
    import openpyxl
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--no-merge-headings").returncode == 0
    ov = tmp_path / "ov.json"
    ov.write_text(json.dumps({"rotm_dictionary_override": 1, "set": {"cell_types": {"heading": {
        "fill": {"value": "row_header_fill", "source": "test"}}}}}), encoding="utf-8")
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    assert theme.theme_workbook(dest / "model.xlsx", in_place=True, dictionary=str(ov)).exit_code == 0
    band = _band_cells_of(dest)
    assert band
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True)
    assert rep.exit_code == 0, [(x.rule, x.message) for x in rep.findings if x.severity != "info"]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    assert [k for k in band if wb[k[0]].cell(row=k[1], column=k[2]).fill.fill_type is not None] == []


# ----------------------------------------------------------------------------- v11c release pass: theme with no style

def _change_named_style(xlsx: Path, name: str = "rotm input") -> None:
    """Change only the definition of one named cell style (its font id) in xl/styles.xml, at zip level."""
    import re
    import zipfile
    tmp = xlsx.with_suffix(".tmp")
    with zipfile.ZipFile(xlsx) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/styles.xml":
                s = data.decode("utf-8")
                xf_id = int(re.search(r'<cellStyle [^>]*name="' + name + r'"[^>]*xfId="(\d+)"', s).group(1))
                block = re.search(r"<cellStyleXfs[^>]*>(.*?)</cellStyleXfs>", s, re.S)
                xf = list(re.finditer(r"<xf\b[^>]*?(?:/>|>.*?</xf>)", block.group(1), re.S))[xf_id]
                font = int(re.search(r'fontId="(\d+)"', xf.group(0)).group(1))
                new_xf = re.sub(r'fontId="\d+"', f'fontId="{0 if font else 1}"', xf.group(0), count=1)
                start = block.start(1) + xf.start()
                data = (s[:start] + new_xf + s[start + len(xf.group(0)):]).encode("utf-8")
            zout.writestr(item, data)
    os.replace(tmp, xlsx)


def test_theme_without_a_style_keeps_a_workbook_whose_named_style_differs(tmp_path: Path) -> None:
    """v11c release pass (R1, aera): with no style named and none recorded, a workbook whose only difference is
    the definition of one named cell style is kept byte for byte (0.10.2's rule; a rewrite would lose every cached
    formula result), with its manifest; a warning says how to rewrite named styles on purpose."""
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    _change_named_style(dest / "model.xlsx")
    before = {p.name: p.read_bytes() for p in dest.glob("model*")}
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
    assert "T-NAMED-STYLES-DIFFER" in proc.stdout and "--style" in proc.stdout
    assert {p.name: p.read_bytes() for p in dest.glob("model*")} == before


def test_theme_without_a_style_writes_no_manifest_for_an_unchanged_workbook(tmp_path: Path) -> None:
    """v11c release pass (R2, aera): with no style named and none recorded, an unchanged workbook: in place, no
    file of the folder is written; to a copy onto an existing workbook and manifest, the workbook is replaced by a
    copy of the original and the manifest there is kept, as 0.10.2 does."""
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    stamp = {p.relative_to(dest).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns) for p in dest.rglob("*")
             if p.is_file()}
    proc = _rotm("theme", str(dest / "model.xlsx"), "--in-place", env=_env(tmp_path))
    assert proc.returncode == 0 and "T-UNCHANGED" in proc.stdout, proc.stdout[-2000:]
    assert {p.relative_to(dest).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns) for p in dest.rglob("*")
            if p.is_file()} == stamp
    out = tmp_path / "out"
    out.mkdir()
    (out / "copy.xlsx").write_bytes(b"an earlier workbook")
    (out / "copy.manifest.json").write_text('{"earlier": true}\n', encoding="utf-8")
    proc = _rotm("theme", str(dest / "model.xlsx"), "-o", str(out / "copy.xlsx"), env=_env(tmp_path))
    assert proc.returncode == 0 and "T-UNCHANGED" in proc.stdout, proc.stdout[-2000:]
    assert (out / "copy.xlsx").read_bytes() == (dest / "model.xlsx").read_bytes()
    assert (out / "copy.manifest.json").read_text(encoding="utf-8") == '{"earlier": true}\n'
    fresh = tmp_path / "fresh.xlsx"
    assert _rotm("theme", str(dest / "model.xlsx"), "-o", str(fresh), env=_env(tmp_path)).returncode == 0
    assert fresh.read_bytes() == (dest / "model.xlsx").read_bytes()
    assert not (tmp_path / "fresh.manifest.json").exists()


def test_a_failed_restore_keeps_the_recovery_copy(tmp_path: Path, monkeypatch) -> None:
    """v11c release pass (R3, aera): the manifest write fails and putting the earlier file back fails too: the
    recovery copy is kept and the error names its path."""
    from lib import manifest as mmod
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    out = tmp_path / "out"
    out.mkdir()
    earlier = b"the earlier workbook at the output path"
    (out / "copy.xlsx").write_bytes(earlier)

    def no_manifest(*a, **k):
        raise OSError("injected: the manifest cannot be written")
    real_replace = os.replace

    def no_restore(a, b, *rest, **k):
        if str(a).endswith(".rotm_prev"):
            raise OSError("injected: the earlier file cannot be put back")
        return real_replace(a, b, *rest, **k)
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    monkeypatch.setattr(mmod, "write_manifest", no_manifest)
    monkeypatch.setattr(theme.os, "replace", no_restore)
    rep = theme.theme_workbook(dest / "model.xlsx", out=out / "copy.xlsx", style="bw")
    errors = [f for f in rep.findings if f.rule == "T-MANIFEST"]
    assert rep.exit_code != 0 and len(errors) == 1
    kept = Path(rep.data["recovery_copy"])
    assert kept.exists() and kept.read_bytes() == earlier
    assert str(kept) in errors[0].message


def _style_use_examples() -> list[tuple[str, str]]:
    """Every code span of the plugin's documents that gives `--style` with `--use`: (document, command line)."""
    import re
    plugin = SKILL.parent.parent
    docs = [plugin / "README.md", *sorted((plugin / "skills").glob("*/SKILL.md")),
            *sorted((SKILL / "references").glob("*.md"))]
    out = []
    for doc in docs:
        for span in re.findall(r"`([^`]*)`", doc.read_text(encoding="utf-8")):
            if "--style" in span and "--use" in span:
                out.append((doc.relative_to(plugin).as_posix(), span))
    return out


def test_every_style_and_use_example_of_the_documents_runs(tmp_path: Path) -> None:
    """v11c release pass (R4, aera: `build --style bw --use links_green` exits 2, because build has no --use, in
    0.10.2 as in 0.11.0): every example of `--style` with `--use` in the documents is a whole command line that
    runs (exit 0), and a build gets the same named override from the model's style_overrides.json."""
    examples = _style_use_examples()
    assert len(examples) >= 6, examples
    dest = _copy_example(tmp_path)
    assert _build(dest).returncode == 0
    for doc, line in examples:
        words = shlex.split(line)
        assert words[0] == "rotm.py" and words[1] in ("theme", "audit"), (doc, line)
        args = [str(dest / "model.xlsx") if w == "<workbook>" else w for w in words[1:]]
        proc = _rotm(*args, env=_env(tmp_path))
        assert proc.returncode == 0, (doc, line, proc.stdout[-1500:], proc.stderr[-1500:])
    (dest / "style_overrides.json").write_text(json.dumps({"rotm_dictionary_override": 1, "use": ["links_green"]}),
                                               encoding="utf-8")
    assert _build(dest, "--style", "bw").returncode == 0
    man = _manifest(dest)
    assert man.get("style") == "bw" and "links_green" in man.get("dictionary_applied", []), man.get("style")


def test_a_white_band_that_lost_its_fill_is_s_band(tmp_path: Path) -> None:
    """v11c release pass (R5, aera: a missing solid white fill passed audit): with an override that gives headings
    a solid white fill, a band cell without it is S-BAND (S-FILL reads white as no fill; the band check does not)."""
    import openpyxl
    from openpyxl.styles import PatternFill
    dest = _copy_example(tmp_path)
    (dest / "style_overrides.json").write_text(json.dumps({"rotm_dictionary_override": 1, "set": {
        "colors": {"white_band": {"value": "FFFFFF", "source": "test"}},
        "cell_types": {"heading": {"fill": {"value": "white_band", "source": "test: a white band"}}}}}), encoding="utf-8")
    assert _build(dest, "--no-merge-headings").returncode == 0
    clean = _rotm("audit", str(dest), "--strict", "--rules", "S-BAND", env=_env(tmp_path))
    assert clean.returncode == 0 and "S-BAND" not in clean.stdout, clean.stdout[-2000:]
    s, r, c = _band_cells_of(dest)[3]
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    assert wb[s].cell(row=r, column=c).fill.fgColor.rgb[-6:] == "FFFFFF"
    wb[s].cell(row=r, column=c).fill = PatternFill()
    wb.save(dest / "model.xlsx")
    audit = _rotm("audit", str(dest), "--strict", "--rules", "S-BAND", env=_env(tmp_path))
    assert audit.returncode != 0 and f"heading row {r}" in audit.stdout, audit.stdout[-2000:]


def test_theme_checks_the_band_with_the_check_audit_uses(tmp_path: Path, monkeypatch) -> None:
    """v11c release pass (R5, aera: an interrupted band passed theme and its follow-up audit and failed the full
    audit): theme's check after writing reads the band with audit.band_gaps, so a band theme could not complete is
    refused (T-STYLE-INCOMPLETE, nothing written), and the follow-up audit command includes S-BAND."""
    from lib import theme
    dest = _copy_example(tmp_path)
    assert _build(dest, "--no-merge-headings").returncode == 0
    monkeypatch.setenv("ROTM_NO_EXCEL", "1")
    monkeypatch.setenv("ROTM_EXAMPLE_ROOTS", str(tmp_path))
    real = theme._write_openpyxl

    def skip_one_band_cell(src, dest_, targets, plan, d, views, named=None, cover=None, band=None):
        sheet = sorted(band)[0]
        first = sorted(band[sheet])[0]
        targets = [t for t in targets if (t.sheet, t.row, t.col) != (sheet, *first)]
        band = {k: [x for x in v if (k, *x) != (sheet, *first)] for k, v in band.items()}
        return real(src, dest_, targets, plan, d, views, named, cover, band)
    monkeypatch.setattr(theme, "_write_openpyxl", skip_one_band_cell)
    before = (dest / "model.xlsx").read_bytes()
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="candy")
    assert rep.exit_code != 0 and "T-STYLE-INCOMPLETE" in [f.rule for f in rep.findings]
    assert any(f.rule == "T-RESIDUAL" and (f.data or {}).get("attribute") == "band" for f in rep.findings)
    assert (dest / "model.xlsx").read_bytes() == before
    monkeypatch.setattr(theme, "_write_openpyxl", real)
    rep = theme.theme_workbook(dest / "model.xlsx", in_place=True, style="candy")
    assert rep.exit_code == 0
    follow = [n for n in rep.notes if n.startswith("follow-up audit: ")]
    assert follow and "S-BAND" in follow[0]
    proc = _rotm(*shlex.split(follow[0].split("rotm.py\" ", 1)[1] if "rotm.py\" " in follow[0]
                              else follow[0].split("rotm.py ", 1)[1]), env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:]
