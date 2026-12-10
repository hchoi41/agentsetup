"""v12 (0.12.0): check cells in light grey italics in every style, and the layout option total fill.

The owner's instruction of 2026-12-10 (not shipped with the plugin), as the builder's brief states it:
R1 in every style the check cells (cell types check and alert) are light grey italics; the master check stays bold;
   a failing check stays visible (red through the check number format; bold black FAIL in bw).
R2 a layout option total fill, toggled like merge_headings: off (the default), row, col, both; the command line wins
   over the specification's layout; recorded in the manifest; theme and audit agree with build.
R3 five presettable mild fill colours (--total-fill-color PRESET).
R4 every style has a built-in total-fill colour that does not clash with its own fills.
The builds run without Excel (ROTM_NO_EXCEL=1).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SCRIPTS, SKILL
from lib import common, dictionary, styles

EXAMPLE = SKILL / "examples" / "sales_vs_target"
STYLES = ("maximus", "bw", "candy", "cfi", "mckinsey", "365career")
CHECK_GREY = "767676"
PRESETS = {"grey": "EDEDED", "blue": "D9E1F2", "green": "E2EFDA", "sand": "FCE4D6", "rose": "F2DCDB"}
BUILT_IN = {"maximus": "D9E1F2", "bw": "EDEDED", "candy": "EDEDED", "cfi": "EDEDED", "mckinsey": "EDEDED",
            "365career": "D9E1F2"}
# The example's total cells (calc: three grid blocks with a total row and a total column; summary: a measures block
# with a total row and no total column), read from a build of 0.12.0 and its manifest
CALC_ROW = {f"{c}{r}" for r in (10, 18, 26) for c in "DEFGHIJ"}
CALC_COL = {f"J{r}" for r in (6, 7, 8, 9, 10, 14, 15, 16, 17, 18, 22, 23, 24, 25, 26)}
SUMMARY_ROW = {"D11", "E11", "F11", "G11"}


def _rotm(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-P", "-X", "utf8", "-B", str(SCRIPTS / "rotm.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)


def _env(root: Path) -> dict[str, str]:
    return dict(os.environ, ROTM_EXAMPLE_ROOTS=str(root), ROTM_NO_EXCEL="1", PYTHONUTF8="1")


def _copy_example(root: Path, name: str = "m") -> Path:
    dest = root / name
    shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", "reports"))
    return dest


def _build(dest: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return _rotm("build", str(dest), "--force", "--no-power-query", "--quiet", *extra, env=_env(dest.parent))


def _manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _fills(xlsx: Path) -> dict[str, dict[str, str]]:
    """sheet -> {coord: RRGGBB} of every cell with a solid fill."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx)
    out: dict[str, dict[str, str]] = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.fill is not None and c.fill.fill_type == "solid":
                    out.setdefault(ws.title, {})[c.coordinate] = str(c.fill.fgColor.rgb)[-6:].upper()
    return out


def _with(fills: dict[str, dict[str, str]], hexv: str) -> dict[str, set[str]]:
    return {s: {k for k, v in cells.items() if v == hexv} for s, cells in fills.items()}


def _audit_ok(target: Path, root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    proc = _rotm("audit", str(target), "--strict", "--no-record", *extra, env=_env(root))
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-2000:]
    return proc


def _contrast(fg: str, bg: str) -> float:
    def lum(h: str) -> float:
        out = []
        for i in (0, 2, 4):
            c = int(h[i:i + 2], 16) / 255
            out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ----------------------------------------------------------------------------- R1: check cells

@pytest.mark.parametrize("name", STYLES)
def test_check_and_alert_cells_are_light_grey_italic_in_every_style(name: str) -> None:
    d = dictionary.load_dictionary(style=name)
    for ct in ("check", "alert"):
        st = d.style(ct)
        assert st.font_color == CHECK_GREY and st.italic is True, (name, ct)
        assert st.fill is None, (name, ct)
        assert d.source(f"cell_types.{ct}.font_color").startswith("MAXV12")
        assert d.source(f"cell_types.{ct}.italic").startswith("MAXV12")


@pytest.mark.parametrize("name", STYLES)
def test_the_master_check_stays_bold_and_black(name: str) -> None:
    st = dictionary.load_dictionary(style=name).style("master_check")
    assert st.bold is True and st.italic is False and st.font_color in (None, "000000")


@pytest.mark.parametrize("name", STYLES)
def test_a_failing_check_stays_legible_in_every_style(name: str) -> None:
    d = dictionary.load_dictionary(style=name)
    for key, word in (("check", "FAIL"), ("alert", "ALERT")):
        nf = d.number_format(key)
        tokens = styles.number_format_tokens(nf)
        colour = [t[1] for t in tokens[:tokens.index(("lit", word[0].lower()))] if t[0] == "[]"]
        if name == "bw":
            # bold black FAIL: [Black] in the format (not the grey of the cell), the cell bold, no red
            assert colour == ["black"] and "[Red]" not in nf, nf
            assert d.style(key).bold is True
            assert d.color("fail_text") == "000000"
        else:
            assert colour == ["red"], nf
            assert d.color("fail_text") == "FF0000"
    # FAIL is not drawn in the grey of a passing check: red FF0000 (3.998 to 1 on white, below AA 4.5, kept from
    # 0.11.0 as an open point for the owner) or black (21 to 1)
    assert d.color("fail_text") != CHECK_GREY and _contrast(d.color("fail_text"), "FFFFFF") > 3.99


def test_the_check_grey_meets_wcag_aa_for_small_text() -> None:
    d = dictionary.load_dictionary()
    assert d.color("check_text") == CHECK_GREY
    assert _contrast(CHECK_GREY, "FFFFFF") >= 4.5          # Arial 8 and 9 are text of normal size
    assert _contrast(CHECK_GREY, "FFFFFF") < _contrast(d.color("note_text"), "FFFFFF")   # checks lighter than notes


# ----------------------------------------------------------------------------- R3, R4: the colours

def test_the_five_presets_and_their_sources() -> None:
    d = dictionary.load_dictionary()
    assert list(d.total_fill_presets()) == list(PRESETS)
    for name, hexv in PRESETS.items():
        assert d.total_fill_hex(name) == hexv
        assert _contrast("000000", hexv) >= 7.0               # black Arial 8 text stays AAA on every preset
        leaf = d.data["colors"][f"total_fill_{name}"]
        assert "WEB/office-theme" in leaf["source"] or "PMV12" in leaf["source"]
    assert len(set(PRESETS.values())) == 5
    assert dictionary.source_problems(d.data) == []


@pytest.mark.parametrize("name", STYLES)
def test_every_style_has_a_built_in_total_fill(name: str) -> None:
    d = dictionary.load_dictionary(style=name)
    assert d.total_fill_hex() == BUILT_IN[name]
    st = (d.data["styles"][name]["set"].get("colors") or {}).get("total_fill")
    if name == "maximus":
        assert st is None and "MAXV12" in d.source("colors.total_fill")   # the plugin dictionary's own value
    else:
        assert st["value"] == BUILT_IN[name] and "MAXV12" in st["source"] and "PMV12" in st["source"]
    # the built-in is not one of the style's own fills
    own = {d.style(t).fill for t in d.cell_types()} - {None}
    assert BUILT_IN[name] not in own


def test_an_unknown_preset_is_refused_with_the_nearest_name() -> None:
    with pytest.raises(common.Refusal) as exc:
        dictionary.load_dictionary().total_fill_hex("rosee")
    assert "did you mean 'rose'" in exc.value.message


def test_a_preset_naming_a_missing_colour_is_refused_by_the_schema() -> None:
    from lib import schemas
    data = common.read_json(dictionary.default_path())
    data["total_fill_presets"]["blue"]["value"] = "total_fill_bleu"
    lines = [e.line() for e in schemas.validate(data, "dictionary")]
    assert any("total_fill_presets.blue.value" in x for x in lines), lines


def test_the_reference_tables_list_the_presets() -> None:
    md = (SKILL / "references" / "style-dictionary.md").read_text(encoding="utf-8")
    assert "### Total fill presets" in md and "## 3b. Check cells and the total fill (v12)" in md
    for name, hexv in PRESETS.items():
        assert f"| {name} | total_fill_{name} | {hexv} |" in md


# ----------------------------------------------------------------------------- the rule that picks the cells

def test_total_fill_cells_follow_the_mode() -> None:
    # one grid block D5:F7, total row 8, total column G; the cells build types
    types = {(r, c): "calc" for r in range(5, 8) for c in range(4, 7)}
    types.update({(r, 7): "calc" for r in range(5, 8)})
    types.update({(8, c): "total" for c in range(4, 8)})
    types.update({(8, 2): "row_header", (4, 7): "col_header"})
    b = [styles.TotalBlock(5, 7, 4, 6, 8, 7)]
    row = [(8, c) for c in range(4, 8)]
    col = [(5, 7), (6, 7), (7, 7), (8, 7)]
    assert styles.total_fill_cells(b, types, "row") == row
    assert styles.total_fill_cells(b, types, "col") == col
    assert styles.total_fill_cells(b, types, "both") == sorted(set(row) | set(col))
    assert styles.total_fill_cells(b, types, "off") == [] == styles.total_fill_cells(b, types, None)
    # a measures block: a total row with a gap (a measure without a total), no total column
    m = [styles.TotalBlock(5, 7, 4, 6, 8, None)]
    gap = {k: v for k, v in types.items() if k != (8, 5) and k[1] != 7}
    assert styles.total_fill_cells(m, gap, "both") == [(8, 4), (8, 6)]
    assert styles.total_fill_cells(m, gap, "col") == []


# ----------------------------------------------------------------------------- builds

@pytest.fixture(scope="module")
def built(tmp_path_factory) -> dict[str, Path]:
    """One build per variant, shared by the tests below (each a copy of the example)."""
    root = tmp_path_factory.mktemp("v12")
    variants = {"default": (), "row": ("--total-fill", "row"), "col": ("--total-fill", "col"),
                "both": ("--total-fill", "both")}
    out: dict[str, Path] = {}
    for key, extra in variants.items():
        dest = _copy_example(root, key)
        proc = _build(dest, *extra)
        assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
        out[key] = dest
    return out


def test_by_default_no_total_is_filled_and_the_manifest_has_no_layout(built) -> None:
    dest = built["default"]
    assert "layout" not in _manifest(dest / "model.manifest.json")
    fills = _fills(dest / "model.xlsx")
    for sheet, cells in (("calc", CALC_ROW | CALC_COL), ("summary", SUMMARY_ROW)):
        assert not cells & set(fills.get(sheet, {})), sheet
    for hexv in set(PRESETS.values()):
        assert not any(_with(fills, hexv).values()), hexv
    _audit_ok(dest, dest.parent)


@pytest.mark.parametrize("mode", ("row", "col", "both"))
def test_the_total_fill_colours_exactly_the_totals_of_its_mode(mode: str, built) -> None:
    dest = built[mode]
    assert _manifest(dest / "model.manifest.json")["layout"] == {"total_fill": mode, "total_fill_color": None}
    got = _with(_fills(dest / "model.xlsx"), BUILT_IN["maximus"])
    want_calc = {"row": CALC_ROW, "col": CALC_COL, "both": CALC_ROW | CALC_COL}[mode]
    want_summary = set() if mode == "col" else SUMMARY_ROW
    assert got.get("calc", set()) == want_calc
    assert got.get("summary", set()) == want_summary
    assert {s for s, v in got.items() if v} <= {"calc", "summary"}
    # the labels, units and the "Total" header keep their own look
    fills = _fills(dest / "model.xlsx")["calc"]
    assert fills.get("B10") == "F2F2F2" and fills.get("J5") == "D9D9D9"
    _audit_ok(dest, dest.parent)


def test_the_fill_replaces_only_the_fill(built) -> None:
    import openpyxl
    a = openpyxl.load_workbook(built["default"] / "model.xlsx")["calc"]
    b = openpyxl.load_workbook(built["both"] / "model.xlsx")["calc"]
    for coord in ("D10", "J6", "J10"):
        x, y = a[coord], b[coord]
        assert (x.font.b, x.font.i, x.font.color.rgb if x.font.color else None, x.number_format, x.border.top.style) \
            == (y.font.b, y.font.i, y.font.color.rgb if y.font.color else None, y.number_format, y.border.top.style)
        assert x.value == y.value


def test_audit_finds_a_missing_and_a_stray_total_fill(built, tmp_path: Path) -> None:
    import openpyxl
    from openpyxl.styles import PatternFill
    for key, coord, fill in (("both", "J6", PatternFill(fill_type=None)),
                             ("default", "D10", PatternFill(fill_type="solid", fgColor="FFD9E1F2"))):
        dest = tmp_path / key
        shutil.copytree(built[key], dest)
        wb = openpyxl.load_workbook(dest / "model.xlsx")
        wb["calc"][coord].fill = fill
        wb.save(dest / "model.xlsx")
        proc = _rotm("audit", str(dest / "model.xlsx"), "--strict", "--rules", "S-FILL", "--no-record",
                     env=_env(tmp_path))
        assert proc.returncode == 1, proc.stdout[-2000:]
        assert "S-FILL" in proc.stdout and f"calc!{coord}" in proc.stdout, proc.stdout[-2000:]


@pytest.mark.parametrize("preset", tuple(PRESETS))
def test_each_preset_fills_the_totals_in_its_colour(preset: str, tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    proc = _build(dest, "--total-fill", "both", "--total-fill-color", preset)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(dest / "model.manifest.json")["layout"] == {"total_fill": "both", "total_fill_color": preset}
    got = _with(_fills(dest / "model.xlsx"), PRESETS[preset])
    assert got["calc"] >= CALC_ROW | CALC_COL and got["summary"] >= SUMMARY_ROW
    _audit_ok(dest, tmp_path)


@pytest.mark.parametrize("name", STYLES)
def test_each_style_fills_totals_in_its_built_in_and_shows_checks_grey(name: str, tmp_path: Path) -> None:
    import openpyxl
    dest = _copy_example(tmp_path)
    proc = _build(dest, "--style", name, "--total-fill", "both")
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    got = _with(_fills(dest / "model.xlsx"), BUILT_IN[name])
    assert got["calc"] >= CALC_ROW | CALC_COL and got["summary"] == SUMMARY_ROW
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    man = _manifest(dest / "model.manifest.json")
    checks = wb["checks"]
    first = checks["I5"]
    assert first.font.i is True and str(first.font.color.rgb)[-6:] == CHECK_GREY
    assert bool(first.font.b) is (name == "bw")
    assert ("[Black]" in first.number_format) is (name == "bw") and ("[Red]" in first.number_format) is (name != "bw")
    master = checks["C2"]
    assert master.font.b is True and not master.font.i
    for sheet in ("calc", "summary", "inputs"):                     # the links to the master check
        link = wb[sheet]["C2"]
        assert link.font.b is True and not link.font.i
    assert man["style"] == name
    _audit_ok(dest, tmp_path)


# ----------------------------------------------------------------------------- the command line and the spec

def _spec_layout(dest: Path, layout: dict) -> None:
    p = dest / "model.spec.json"
    spec = json.loads(p.read_text(encoding="utf-8"))
    spec["layout"] = layout
    p.write_text(json.dumps(spec, indent=1), encoding="utf-8")


@pytest.mark.parametrize("extra, want, colour", (
    ((), {"total_fill": "row", "total_fill_color": "sand"}, PRESETS["sand"]),
    (("--total-fill", "col"), {"total_fill": "col", "total_fill_color": "sand"}, PRESETS["sand"]),
    (("--total-fill-color", "green"), {"total_fill": "row", "total_fill_color": "green"}, PRESETS["green"]),
    (("--no-total-fill",), {"total_fill": "off", "total_fill_color": "sand"}, None),
), ids=("spec", "cli-mode", "cli-colour", "cli-off"))
def test_the_command_line_wins_over_the_spec(extra, want, colour, tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    _spec_layout(dest, {"total_fill": "row", "total_fill_color": "sand"})
    proc = _build(dest, *extra)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(dest / "model.manifest.json")["layout"] == want
    fills = _fills(dest / "model.xlsx")
    if colour is None:
        assert not any(_with(fills, h).get("calc") for h in PRESETS.values())
    else:
        want_calc = CALC_COL if want["total_fill"] == "col" else CALC_ROW
        assert _with(fills, colour)["calc"] == want_calc
    _audit_ok(dest, tmp_path)


def test_an_unknown_mode_or_preset_in_the_spec_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    dest = _copy_example(tmp_path)
    before = (dest / "model.xlsx").read_bytes()
    _spec_layout(dest, {"total_fill": "rows"})
    proc = _build(dest)
    assert proc.returncode == 2 and "did you mean 'row'" in proc.stdout + proc.stderr
    _spec_layout(dest, {"total_fill": "row", "total_fill_color": "lavender"})
    proc = _build(dest)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 2 and "layout.total_fill_color" in out and "lavender" in out
    proc = _build(dest, "--total-fill-color", "bleu")
    assert proc.returncode == 2 and "did you mean 'blue'" in proc.stdout + proc.stderr
    assert (dest / "model.xlsx").read_bytes() == before


# ----------------------------------------------------------------------------- theme

def test_theme_turns_the_total_fill_off_and_on_again(built, tmp_path: Path) -> None:
    src = tmp_path / "m"
    shutil.copytree(built["both"], src)
    off, back, bw = src / "off.xlsx", src / "back.xlsx", src / "bw.xlsx"
    env = _env(tmp_path)
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(off), "--total-fill", "off", env=env)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(src / "off.manifest.json")["layout"]["total_fill"] == "off"
    assert not any(_with(_fills(off), BUILT_IN["maximus"]).values())
    _audit_ok(off, tmp_path)
    proc = _rotm("theme", str(off), "-o", str(back), "--total-fill", "both", "--total-fill-color", "rose", env=env)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _manifest(src / "back.manifest.json")["layout"] == {"total_fill": "both", "total_fill_color": "rose"}
    assert _with(_fills(back), PRESETS["rose"])["calc"] == CALC_ROW | CALC_COL
    _audit_ok(back, tmp_path)
    # a restyle keeps the recorded fill: the preset stays the preset
    proc = _rotm("theme", str(back), "-o", str(bw), "--style", "bw", env=env)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert _with(_fills(bw), PRESETS["rose"])["calc"] == CALC_ROW | CALC_COL
    _audit_ok(bw, tmp_path)


def test_theme_restyle_takes_the_built_in_of_the_new_style(built, tmp_path: Path) -> None:
    src = tmp_path / "m"
    shutil.copytree(built["row"], src)
    out = src / "candy.xlsx"
    proc = _rotm("theme", str(src / "model.xlsx"), "-o", str(out), "--style", "candy", env=_env(tmp_path))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    fills = _fills(out)
    assert _with(fills, BUILT_IN["candy"])["calc"] == CALC_ROW
    assert not _with(fills, BUILT_IN["maximus"]).get("calc")
    _audit_ok(out, tmp_path)


def test_theme_without_a_manifest_fills_no_total_and_warns(built, outside_tmp: Path) -> None:
    src = outside_tmp / "foreign.xlsx"
    shutil.copy2(built["default"] / "model.xlsx", src)
    out = outside_tmp / "foreign_theme.xlsx"
    proc = _rotm("theme", str(src), "-o", str(out), "--total-fill", "both",
                 env=dict(os.environ, ROTM_NO_EXCEL="1", PYTHONUTF8="1"))
    assert "T-TOTAL-FILL-NONE" in proc.stdout, proc.stdout[-2000:]
    assert not any(_with(_fills(out), BUILT_IN["maximus"]).values())


def test_document_names_the_total_fill(built, tmp_path: Path) -> None:
    out = tmp_path / "map.md"
    proc = _rotm("document", str(built["both"]), "-o", str(out), env=_env(built["both"].parent))
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    text = out.read_text(encoding="utf-8")
    assert "- Total fill: both (colour: the built-in colour of the style)" in text
