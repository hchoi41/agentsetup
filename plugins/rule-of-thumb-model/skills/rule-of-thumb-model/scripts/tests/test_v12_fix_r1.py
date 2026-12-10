"""v12 (0.12.0) fix pass, review round 1: the fixes made after the review of the 0.12.0 build.

- F2: the Excel writer of theme takes the fill of each target's resolved look (the total fill).
- F3: an explicit total-fill option is recorded in the manifest even when no cell changes; with no
  such option a run on an unchanged workbook writes nothing, as in 0.11.0.
- F4: the master check keeps its 0.11.0 number format in every style (bw's [Black] is for the check
  and alert cells only).
- F5: with no style named, theme migrates 'rotm check' and 'rotm alert' as 0.11.0 shipped them.
- F8a (revised in round 2, R2-F1): without a manifest (absent or refused) a total-fill colour on a cell is S-FILL,
  as in 0.11.0, with a message that names it a total-fill colour.
- R2-F1b: a layer that sets the check format and not the master check's gives the master check the same format.
- R2-F2b: a 'rotm check' with an underline, strike or vertical alignment is not migrated.
- F9: a recorded total-fill layout that cannot be resolved is a warning, not a note.
- F12a: theme's help for --no-total-fill names the manifest.
The tests without the excel mark run without Excel (ROTM_NO_EXCEL=1). tests/data/v11_example holds the workbook and
manifest of the example as 0.11.0 published it (examples/sales_vs_target).
"""
from __future__ import annotations

import copy
import json
import os
import shutil
from pathlib import Path

import pytest

from conftest import SKILL
from lib import common, dictionary, styles
from test_v12_checks_total_fill import (BUILT_IN, CALC_COL, CALC_ROW, PRESETS, STYLES, _audit_ok, _build,
                                        _copy_example, _env, _fills, _manifest, _rotm, _with)

V11_EXAMPLE = SKILL / "scripts" / "tests" / "data" / "v11_example"
MASTER_FORMAT = {"bw": '"FAIL";"FAIL";"OK"'}            # 0.11.0's master-check format per style
MASTER_DEFAULT = '[Red]"FAIL";[Red]"FAIL";"OK"'


def _expand(ranges: list[str]) -> set[tuple[int, int]]:
    from openpyxl.utils import range_boundaries
    out: set[tuple[int, int]] = set()
    for rng in ranges:
        c1, r1, c2, r2 = range_boundaries(rng if ":" in rng else f"{rng}:{rng}")
        out |= {(r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)}
    return out


def _typed(manifest: dict, cell_type: str) -> dict[str, set[tuple[int, int]]]:
    from lib import manifest as mmod
    out: dict[str, set[tuple[int, int]]] = {}
    for entry in manifest.get("sheets", []):
        types = styles.expand_type_ranges(mmod.cell_type_ranges(manifest, entry["name"]))
        cells = {rc for rc, t in types.items() if t == cell_type}
        if cells:
            out[entry["name"]] = cells
    return out


def _cell_looks(xlsx: Path, cells: dict[str, set[tuple[int, int]]]) -> dict[tuple[str, int, int], tuple]:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx)
    out = {}
    for sheet, rcs in cells.items():
        for r, c in rcs:
            x = wb[sheet].cell(row=r, column=c)
            f = x.font
            out[(sheet, r, c)] = (x.number_format, bool(f.b), bool(f.i), styles._color_signature(f.color),
                                  x.fill.fill_type, x.style)
    return out


def _named(xlsx: Path, name: str) -> tuple:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx)
    for ns in wb._named_styles:
        if ns.name == name:
            return styles.named_style_signature(ns)
    raise AssertionError(f"{name} not in {xlsx.name}")


# ----------------------------------------------------------------------------- F4

@pytest.mark.parametrize("name", (None,) + STYLES)
def test_the_master_check_keeps_its_0_11_0_number_format(name) -> None:
    d = dictionary.load_dictionary(style=name)
    want = MASTER_FORMAT.get(name or "", MASTER_DEFAULT)
    assert d.style("master_check").number_format == want
    if name == "bw":
        # the check and alert cells keep their [Black] forms
        assert d.number_format("check") == '[Black]"FAIL";[Black]"FAIL";"OK"'
        assert d.number_format("alert") == '[Black]"ALERT";[Black]"ALERT";"OK"'


@pytest.fixture(scope="module")
def bw_built(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("bw")
    dest = _copy_example(root, "bw")
    proc = _build(dest, "--style", "bw")
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    return dest


def test_bw_master_check_cells_hold_the_0_11_0_format_and_audit_passes(bw_built) -> None:
    m = _manifest(bw_built / "model.manifest.json")
    looks = _cell_looks(bw_built / "model.xlsx", _typed(m, "master_check"))
    assert len(looks) >= 7
    assert {v[0] for v in looks.values()} == {MASTER_FORMAT["bw"]}
    proc = _rotm("audit", str(bw_built / "model.xlsx"), "--strict", "--rules", "S-NUMFMT", "--no-record",
                 env=_env(bw_built.parent))
    assert proc.returncode == 0, proc.stdout[-2000:]


def test_theme_on_a_0_11_0_bw_look_leaves_the_master_check_alone(bw_built, tmp_path: Path) -> None:
    """A bw workbook whose check and alert cells hold the 0.11.0 look: audit flags those cells only, never the
    master-check cells, and theme leaves the master-check cells and 'rotm master_check' as they are."""
    import openpyxl
    from openpyxl.styles import Font
    src = tmp_path / "m"
    shutil.copytree(bw_built, src)
    m = _manifest(src / "model.manifest.json")
    wb = openpyxl.load_workbook(src / "model.xlsx")
    for ct, fmt in (("check", '"FAIL";"FAIL";"OK"'), ("alert", '"ALERT";"ALERT";"OK"')):
        for sheet, rcs in _typed(m, ct).items():
            for r, c in rcs:
                x = wb[sheet].cell(row=r, column=c)
                x.number_format = fmt
                x.font = Font(name="Arial", sz=x.font.sz, b=True, i=False, color="FF000000")
    wb.save(src / "model.xlsx")
    masters = _typed(m, "master_check")
    proc = _rotm("audit", str(src / "model.xlsx"), "--rules", "S-NUMFMT", "--no-record", "--json", "-",
                 env=_env(tmp_path))
    rep = json.loads(proc.stdout[proc.stdout.index("{"):])
    flagged = {(f.get("sheet"), f.get("cell")) for f in rep["findings"] if f["rule"] == "S-NUMFMT"}
    assert flagged, "the 0.11.0 check formats are flagged"
    master_coords = {(s, f"{common.col_letter(c)}{r}") for s, rcs in masters.items() for r, c in rcs}
    assert not (flagged & master_coords), flagged & master_coords
    before = _cell_looks(src / "model.xlsx", masters)
    named_before = _named(src / "model.xlsx", "rotm master_check")
    out = src / "out.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _cell_looks(out, masters) == before
    assert _named(out, "rotm master_check") == named_before
    _audit_ok(out, tmp_path)


# ----------------------------------------------------------------------------- F2

def _ops_for(model: Path, mode: str, preset: str | None) -> tuple[list[dict], dict]:
    from lib import classify, theme, workbook
    info = workbook.open_workbook(model)
    d = theme._load_dictionary(model, None, (), dictionary.manifest_style(info.manifest))
    plan = classify.plan_workbook(info, d, info.manifest)
    types = classify.classify_workbook(info, info.manifest)
    attrs = theme._attributes(False, False, False)
    cells = styles.manifest_total_fill(info.manifest, d, mode=mode, preset=preset) if mode != "off" else {}
    report = common.Report(command="theme", target=str(model), strict=False)
    targets = theme._targets(info, d, plan, types, attrs, report, {}, cells)
    return theme._excel_ops(targets, d, plan), cells


def _fill_of(ops: list[dict], sheet: str, coord: str) -> object:
    from openpyxl.utils import coordinate_to_tuple
    rc = coordinate_to_tuple(coord)
    found = [op["fill"] for op in ops if op.get("sheet") == sheet and "fill" in op and rc in _expand(op["ranges"])]
    assert found, f"no style operation for {sheet}!{coord}"
    return found[-1]


@pytest.fixture(scope="module")
def tf_built(tmp_path_factory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("tf")
    out = {}
    for key, extra in (("default", ()), ("both", ("--total-fill", "both"))):
        dest = _copy_example(root, key)
        proc = _build(dest, *extra)
        assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
        out[key] = dest
    return out


def test_the_excel_operations_carry_the_total_fill(tf_built) -> None:
    # off -> row + rose: the total cells get F2DCDB
    ops, cells = _ops_for(tf_built["default"] / "model.xlsx", "row", "rose")
    assert {f"{common.col_letter(c)}{r}" for r, c in cells["calc"]} == CALC_ROW
    for coord in sorted(CALC_ROW):
        assert _fill_of(ops, "calc", coord) == PRESETS["rose"], coord
    # built-in blue -> another preset: the new colour
    ops, _ = _ops_for(tf_built["both"] / "model.xlsx", "both", "green")
    for coord in sorted(CALC_ROW | CALC_COL):
        assert _fill_of(ops, "calc", coord) == PRESETS["green"], coord
    # on -> off: no fill
    ops, _ = _ops_for(tf_built["both"] / "model.xlsx", "off", None)
    for coord in sorted(CALC_COL):
        assert _fill_of(ops, "calc", coord) is None, coord


@pytest.mark.excel
def test_theme_through_excel_gives_the_cells_build_gives(tmp_path: Path) -> None:
    """One rich-text cell makes theme write through Excel (as in test_v11_excel): on, change preset and off give
    the same fills as a fresh build with the same option."""
    import openpyxl
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    env = dict(os.environ, ROTM_EXAMPLE_ROOTS=str(tmp_path), PYTHONUTF8="1")
    env.pop("ROTM_NO_EXCEL", None)

    def build(name: str, *extra: str) -> Path:
        dest = _copy_example(tmp_path, name)
        proc = _rotm("build", str(dest), "--force", "--no-power-query", "--quiet", *extra, env=env)
        assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
        return dest / "model.xlsx"

    off = build("off")
    rose = build("rose", "--total-fill", "both", "--total-fill-color", "rose")
    green = build("green", "--total-fill", "both", "--total-fill-color", "green")
    wb = openpyxl.load_workbook(off, rich_text=True)
    wb["notes"]["H40"] = CellRichText(["plain ", TextBlock(InlineFont(b=True), "bold")])
    wb.save(off)

    def theme(src: Path, out: Path, *extra: str) -> None:
        proc = _rotm("theme", str(src), "-o", str(out), *extra, "--json", "-", env=env)
        assert proc.returncode == 0, proc.stdout[-3000:]
        assert json.loads(proc.stdout)["data"]["writer"] == "excel"

    a, b, c = (tmp_path / "off" / f"{x}.xlsx" for x in "abc")
    theme(off, a, "--total-fill", "both", "--total-fill-color", "rose")
    assert _fills(a) == _fills(rose)
    theme(a, b, "--total-fill-color", "green")
    assert _fills(b) == _fills(green)
    theme(b, c, "--no-total-fill")
    assert _fills(c) == _fills(off)


# ----------------------------------------------------------------------------- F3

def test_a_preset_named_while_off_is_recorded_and_used_by_a_later_mode(tf_built, tmp_path: Path) -> None:
    src = tmp_path / "m"
    shutil.copytree(tf_built["default"], src)
    proc = _rotm("theme", str(src / "model.xlsx"), "--in-place", "--total-fill-color", "rose", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert "T-UNCHANGED" in proc.stdout
    assert _manifest(src / "model.manifest.json")["layout"] == {"total_fill": "off", "total_fill_color": "rose"}
    out = src / "both.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), "--total-fill", "both", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(src / "both.manifest.json")["layout"] == {"total_fill": "both", "total_fill_color": "rose"}
    assert _with(_fills(out), PRESETS["rose"])["calc"] == CALC_ROW | CALC_COL
    _audit_ok(out, tmp_path)


def test_an_explicit_mode_on_a_model_with_no_matching_totals_is_recorded(tf_built, tmp_path: Path) -> None:
    src = tmp_path / "m"
    shutil.copytree(tf_built["default"], src)
    mpath = src / "model.manifest.json"
    m = _manifest(mpath)
    for entry in m["sheets"]:
        for be in entry.get("blocks") or []:
            be.pop("total_row", None)
            be.pop("total_col", None)
    mpath.write_text(json.dumps(m, indent=1), encoding="utf-8")
    out = src / "copy.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), "--total-fill", "row", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert "T-UNCHANGED" in proc.stdout
    assert _manifest(src / "copy.manifest.json")["layout"] == {"total_fill": "row", "total_fill_color": None}
    assert out.exists()


def test_a_run_with_no_option_on_an_unchanged_workbook_writes_nothing(tf_built, tmp_path: Path) -> None:
    src = tmp_path / "m"
    shutil.copytree(tf_built["default"], src)
    before = {p.name: p.read_bytes() for p in src.iterdir() if p.is_file()}
    proc = _rotm("theme", str(src / "model.xlsx"), "--in-place", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert "T-UNCHANGED" in proc.stdout
    after = {p.name: p.read_bytes() for p in src.iterdir() if p.is_file()}
    assert after == before


# ----------------------------------------------------------------------------- F5

def _v11_copy(tmp_path: Path) -> Path:
    src = tmp_path / "v11"
    src.mkdir()
    for p in V11_EXAMPLE.iterdir():
        shutil.copy2(p, src / p.name)
    return src


def test_plain_theme_brings_the_0_11_0_example_to_the_0_12_0_look(tmp_path: Path) -> None:
    import openpyxl
    src = _v11_copy(tmp_path)
    out = src / "out.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), "--strict", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]
    assert "T-NAMED-STYLES-DIFFER" not in proc.stdout
    _audit_ok(out, tmp_path)
    proc = _rotm("theme", str(out), "-o", str(src / "again.xlsx"), "--strict", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-3000:]
    # a cell given the 'rotm check' named style looks like a migrated check cell
    m = _manifest(src / "out.manifest.json")
    sheet, cells = next(iter(_typed(m, "check").items()))
    r, c = sorted(cells)[0]
    wb = openpyxl.load_workbook(out)
    ws = wb[sheet]
    probe = ws.cell(row=ws.max_row + 5, column=2)
    probe.style = "rotm check"
    ref = ws.cell(row=r, column=c)
    for x in (probe, ref):
        assert styles._color_signature(x.font.color) == "767676" and bool(x.font.i) is True, x.coordinate
    assert bool(probe.font.b) == bool(ref.font.b)


def test_a_user_changed_check_style_is_kept_and_warned(tmp_path: Path) -> None:
    import openpyxl
    from openpyxl.styles import Font
    src = _v11_copy(tmp_path)
    wb = openpyxl.load_workbook(src / "model.xlsx")
    for ns in wb._named_styles:
        if ns.name == "rotm check":
            ns.font = Font(name="Arial", sz=ns.font.sz, color="FF0000FF")
    wb.save(src / "model.xlsx")
    changed = _named(src / "model.xlsx", "rotm check")
    out = src / "out.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), env=_env(tmp_path))
    assert "T-NAMED-STYLES-DIFFER" in proc.stdout and "rotm check" in proc.stdout, proc.stdout[-3000:]
    assert _named(out, "rotm check") == changed
    # the untouched 'rotm alert' is still migrated
    assert _named(out, "rotm alert")[0][3:] == (True, "767676")


# ----------------------------------------------------------------------------- F8a, -9

def _sfill_cells(stdout: str) -> str:
    return "\n".join(line for line in stdout.splitlines() if "S-FILL" in line)


def test_a_v11_build_without_its_manifest_flags_total_fill_colours(outside_tmp: Path) -> None:
    """R2-F1 case 1: a 0.11.0 build without its manifest, with D9E1F2 on calc!D6 and FCE4D6 on inputs!B2."""
    import openpyxl
    from openpyxl.styles import PatternFill
    src = outside_tmp / "v11_alone.xlsx"
    shutil.copy2(V11_EXAMPLE / "model.xlsx", src)
    wb = openpyxl.load_workbook(src)
    wb["calc"]["D6"].fill = PatternFill(fill_type="solid", fgColor="FFD9E1F2")
    wb["inputs"]["B2"].fill = PatternFill(fill_type="solid", fgColor="FFFCE4D6")
    wb.save(src)
    proc = _rotm("audit", str(src), "--rules", "S-FILL", "--no-record",
                 env=dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1"))
    lines = _sfill_cells(proc.stdout)
    assert "calc!D6" in lines and "inputs!B2" in lines, proc.stdout[-3000:]
    assert "is a total-fill colour; without the manifest the audit cannot tell" in lines


def test_a_total_fill_build_apart_from_its_manifest_gets_s_fill_on_its_totals(tf_built, outside_tmp: Path) -> None:
    """R2-F1 cases 2 and 3: the filled totals are flagged; a fill outside the dictionary is flagged too."""
    import openpyxl
    from openpyxl.styles import PatternFill
    src = outside_tmp / "maximus_both.xlsx"
    shutil.copy2(tf_built["both"] / "model.xlsx", src)
    env = dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1")
    proc = _rotm("audit", str(src), "--strict", "--rules", "S-FILL", "--no-record", env=env)
    assert proc.returncode == 1 and "calc!" in _sfill_cells(proc.stdout), proc.stdout[-3000:]
    assert BUILT_IN["maximus"] in _sfill_cells(proc.stdout)
    wb = openpyxl.load_workbook(src)
    wb["calc"]["B6"].fill = PatternFill(fill_type="solid", fgColor="FF00FF00")
    wb.save(src)
    proc = _rotm("audit", str(src), "--rules", "S-FILL", "--no-record", env=env)
    assert "00FF00 is not a fill of the style dictionary" in proc.stdout, proc.stdout[-3000:]


def test_a_refused_manifest_does_not_widen_the_fills(tf_built, tmp_path: Path) -> None:
    """R2-F1 case 4: a manifest refused for an unrelated key, and a rose fill on calc!D6."""
    import openpyxl
    from openpyxl.styles import PatternFill
    src = tmp_path / "m"
    shutil.copytree(tf_built["default"], src)
    mpath = src / "model.manifest.json"
    m = _manifest(mpath)
    m["layout"] = {"merge_headings": "yes"}          # not a boolean: the manifest is refused
    mpath.write_text(json.dumps(m, indent=1), encoding="utf-8")
    wb = openpyxl.load_workbook(src / "model.xlsx")
    wb["calc"]["D6"].fill = PatternFill(fill_type="solid", fgColor="FF" + PRESETS["rose"])
    wb.save(src / "model.xlsx")
    proc = _rotm("audit", str(src / "model.xlsx"), "--rules", "S-FILL", "--no-record", env=_env(tmp_path))
    assert "manifest not used" in proc.stdout, proc.stdout[-3000:]
    assert "calc!D6" in _sfill_cells(proc.stdout), proc.stdout[-3000:]


# ----------------------------------------------------------------------------- R2-F1b: master check follows check

BLUE_CHECK = '[Blue]"FAIL";[Blue]"FAIL";"OK"'
BLUE_MASTER = '[Magenta]"FAIL";[Magenta]"FAIL";"OK"'


def _override(path: Path, formats: dict[str, str]) -> Path:
    path.write_text(json.dumps({"rotm_dictionary_override": 1, "set": {"number_formats": {
        k: {"value": v, "source": "PLUGIN (test)"} for k, v in formats.items()}}}), encoding="utf-8")
    return path


@pytest.mark.parametrize("style, formats, check, master", (
    (None, {"check": BLUE_CHECK}, BLUE_CHECK, BLUE_CHECK),
    (None, {"check": BLUE_CHECK, "master_check": BLUE_MASTER}, BLUE_CHECK, BLUE_MASTER),
    ("bw", {}, '[Black]"FAIL";[Black]"FAIL";"OK"', '"FAIL";"FAIL";"OK"'),
    ("bw", {"check": BLUE_CHECK}, BLUE_CHECK, BLUE_CHECK)))
def test_the_master_check_follows_a_layers_check_format(style, formats, check, master, tmp_path: Path) -> None:
    ov = _override(tmp_path / "style_overrides.json", formats) if formats else None
    d = dictionary.load_dictionary(ov, style=style)
    assert d.style("check").number_format == check
    assert d.style("master_check").number_format == master


def test_a_check_only_override_reaches_the_master_check_cells(tmp_path: Path) -> None:
    dest = _copy_example(tmp_path, "ov")
    _override(dest / "style_overrides.json", {"check": BLUE_CHECK})
    proc = _build(dest)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    m = _manifest(dest / "model.manifest.json")
    for ct in ("check", "master_check"):
        looks = _cell_looks(dest / "model.xlsx", _typed(m, ct))
        assert {v[0] for v in looks.values()} == {BLUE_CHECK}, ct
    _audit_ok(dest, tmp_path)


def test_an_underlined_v11_check_style_is_kept(tmp_path: Path) -> None:
    """R2-F2b: a 'rotm check' the user underlined is not migrated: kept, underline included, and warned."""
    import openpyxl
    src = _v11_copy(tmp_path)
    wb = openpyxl.load_workbook(src / "model.xlsx")
    for ns in wb._named_styles:
        if ns.name == "rotm check":
            f = copy.copy(ns.font)
            f.u = "single"
            ns.font = f
    wb.save(src / "model.xlsx")
    out = src / "out.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), env=_env(tmp_path))
    assert "T-NAMED-STYLES-DIFFER" in proc.stdout and "rotm check" in proc.stdout, proc.stdout[-3000:]
    wb = openpyxl.load_workbook(out)
    ns = next(n for n in wb._named_styles if n.name == "rotm check")
    assert ns.font.u == "single" and not ns.font.i


def test_a_rotated_v11_check_style_is_kept(tmp_path: Path) -> None:
    """Q2: a 'rotm check' the user gave a text rotation is not migrated: kept, rotation included, and warned."""
    import openpyxl
    src = _v11_copy(tmp_path)
    wb = openpyxl.load_workbook(src / "model.xlsx")
    for ns in wb._named_styles:
        if ns.name == "rotm check":
            al = copy.copy(ns.alignment)
            al.textRotation = 45
            ns.alignment = al
    wb.save(src / "model.xlsx")
    out = src / "out.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), env=_env(tmp_path))
    assert "T-NAMED-STYLES-DIFFER" in proc.stdout and "rotm check" in proc.stdout, proc.stdout[-3000:]
    wb = openpyxl.load_workbook(out)
    ns = next(n for n in wb._named_styles if n.name == "rotm check")
    assert ns.alignment.textRotation == 45 and not ns.font.i


def test_an_unresolvable_recorded_mode_or_preset_is_named_with_the_nearest() -> None:
    from lib import audit
    d = dictionary.load_dictionary()
    assert "'rows'" in audit._total_fill_layout_problem({"layout": {"total_fill": "rows"}}, d)
    assert "nearest: 'row'" in audit._total_fill_layout_problem({"layout": {"total_fill": "rows"}}, d)
    msg = audit._total_fill_layout_problem({"layout": {"total_fill": "both", "total_fill_color": "roses"}}, d)
    assert "'roses'" in msg and "nearest: 'rose'" in msg
    assert audit._total_fill_layout_problem({"layout": {"total_fill": "both", "total_fill_color": "rose"}}, d) is None
    assert audit._total_fill_layout_problem({}, d) is None


@pytest.mark.parametrize("layout, word, near", (({"total_fill": "both", "total_fill_color": "roses"}, "roses",
                                                 "rose"),))
def test_an_unresolvable_recorded_layout_fails_strict(layout, word, near, tf_built, tmp_path: Path) -> None:
    """A mode outside off/row/col/both never reaches this rule: the manifest schema refuses it, and the reader then
    does not use the manifest (0.11.0's rule for any manifest that is not valid; an open point in the fix notes)."""
    src = tmp_path / "m"
    shutil.copytree(tf_built["both"], src)
    mpath = src / "model.manifest.json"
    m = _manifest(mpath)
    m["layout"] = layout
    mpath.write_text(json.dumps(m, indent=1), encoding="utf-8")
    proc = _rotm("audit", str(src / "model.xlsx"), "--strict", "--rules", "S-FILL", "--no-record",
                 env=_env(tmp_path))
    assert proc.returncode == 1, proc.stdout[-2000:]
    assert f"'{word}'" in proc.stdout and f"nearest: '{near}'" in proc.stdout, proc.stdout[-2000:]


# ----------------------------------------------------------------------------- F12a

def test_theme_help_for_no_total_fill_names_the_manifest() -> None:
    proc = _rotm("theme", "--help")
    text = " ".join(proc.stdout.split())
    assert "fill no total, also when the manifest records one" in text
    assert "row (the total row at the bottom of each block), col (the total column at the right)" in text
    proc = _rotm("build", "--help")
    text = " ".join(proc.stdout.split())
    assert "fill no total, also when the specification sets layout.total_fill" in text
