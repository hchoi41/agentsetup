"""v11 (0.11.0) with Excel: a styled build with merged headings and one without pass `check --strict` after Excel
recalculates them (the build's acceptance point 3; the build's ten samples, not shipped with the plugin, ran all ten), and the merged cells
survive Excel's save. Skipped without Excel (ROTM_NO_EXCEL=1 or no Excel on the machine)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import SCRIPTS, SKILL

EXAMPLE = SKILL / "examples" / "sales_vs_target"


def _rotm(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-P", "-X", "utf8", "-B", str(SCRIPTS / "rotm.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=1200)


@pytest.mark.excel
@pytest.mark.slow
@pytest.mark.parametrize("style,merge", [("bw", True), ("candy", False), ("365career", True)],
                         ids=("bw-merge", "candy-no-merge", "365career-merge"))   # v11b: 365career added
def test_a_styled_build_passes_check_strict_after_recalculation(style: str, merge: bool, tmp_path: Path) -> None:
    import openpyxl
    dest = tmp_path / "m"
    shutil.copytree(EXAMPLE, dest, ignore=shutil.ignore_patterns("__pycache__", "reports"))
    env = dict(os.environ, ROTM_EXAMPLE_ROOTS=str(tmp_path), PYTHONUTF8="1")
    env.pop("ROTM_NO_EXCEL", None)
    build = _rotm(env, "build", str(dest), "--strict", "--force", "--no-power-query", "--style", style,
                  "--merge-headings" if merge else "--no-merge-headings")
    assert build.returncode == 0, build.stdout[-2000:]
    check = _rotm(env, "check", str(dest), "--strict")
    assert check.returncode == 0, check.stdout[-3000:]
    audit = _rotm(env, "audit", str(dest), "--strict")
    assert audit.returncode == 0, audit.stdout[-3000:]
    man = json.loads((dest / "model.manifest.json").read_text(encoding="utf-8"))
    wb = openpyxl.load_workbook(dest / "model.xlsx")
    written = {ws.title: sorted(str(r) for r in ws.merged_cells.ranges) for ws in wb.worksheets
               if ws.merged_cells.ranges}
    assert written == {k: sorted(v) for k, v in man["layout"]["merged"].items()}
    assert bool(written) is merge


@pytest.mark.excel
@pytest.mark.slow
def test_theme_through_excel_gives_the_named_styles_and_cover_of_a_fresh_build(tmp_path: Path) -> None:
    """v11b fix pass (F1, F2) with Excel: a cfi build with one rich-text cell (which makes theme write through
    Excel) is restyled to bw; every "rotm" named style then has the definition of a fresh bw build, the cover and
    the manifest name bw, and the strict audit passes. The line two cells share is held by one of them in Excel;
    theme's check reads the visible line."""
    import openpyxl
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    from lib import styles
    dest, direct = tmp_path / "pq", tmp_path / "plain"
    for d in (dest, direct):
        shutil.copytree(EXAMPLE, d, ignore=shutil.ignore_patterns("__pycache__", "reports"))
    env = dict(os.environ, ROTM_EXAMPLE_ROOTS=str(tmp_path), PYTHONUTF8="1")
    env.pop("ROTM_NO_EXCEL", None)
    assert _rotm(env, "build", str(dest), "--force", "--no-power-query", "--style", "cfi").returncode == 0
    assert _rotm(env, "build", str(direct), "--force", "--no-power-query", "--style", "bw").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx", rich_text=True)
    wb["notes"]["H40"] = CellRichText(["plain ", TextBlock(InlineFont(b=True), "bold")])
    wb.save(dest / "model.xlsx")
    theme = _rotm(env, "theme", str(dest / "model.xlsx"), "--in-place", "--style", "bw", "--json", "-")
    assert theme.returncode == 0, theme.stdout[-3000:]
    assert json.loads(theme.stdout)["data"]["writer"] == "excel"

    def read(path: Path) -> tuple[dict, dict]:
        wb = openpyxl.load_workbook(path)
        named = {ns.name: styles.named_style_signature(ns) for ns in wb._named_styles if ns.name.startswith("rotm ")}
        texts = {c.coordinate: c.value for c in wb["cover"]._cells.values()
                 if isinstance(c.value, str) and ("Cell types" in c.value or "overrides applied" in c.value)}
        return named, texts

    (named, texts), (want_named, want_texts) = read(dest / "model.xlsx"), read(direct / "model.xlsx")
    assert len(want_named) >= 18 and named == want_named
    assert texts == want_texts and "Cell types (style bw)" in texts.values()
    assert json.loads((dest / "model.manifest.json").read_text(encoding="utf-8"))["style"] == "bw"
    audit = _rotm(env, "audit", str(dest), "--strict")
    assert audit.returncode == 0, audit.stdout[-3000:]


@pytest.mark.excel
@pytest.mark.slow
def test_theme_through_excel_adds_the_band_of_a_fresh_candy_build(tmp_path: Path) -> None:
    """v11c slice 2: the Excel writer follows the band rule too. A maximus build with one rich-text cell (which makes
    theme write through Excel) is restyled to candy; every heading row then has the band cells of a fresh candy
    build, with the same font, size, boldness and fill, and the manifest records them. (v11c T2: candy's
    column-header rule and input box now share one colour, rule_line, so the edge they share has one line, as
    Excel keeps it.)"""
    import openpyxl
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    from test_v11_styles import _all_cells_look, _band_cells_of, _typed
    dest, direct = tmp_path / "pq", tmp_path / "plain"
    for d in (dest, direct):
        shutil.copytree(EXAMPLE, d, ignore=shutil.ignore_patterns("__pycache__", "reports"))
    env = dict(os.environ, ROTM_EXAMPLE_ROOTS=str(tmp_path), PYTHONUTF8="1")
    env.pop("ROTM_NO_EXCEL", None)
    for d, style in ((dest, "maximus"), (direct, "candy")):
        assert _rotm(env, "build", str(d), "--force", "--no-power-query", "--style", style,
                     "--no-merge-headings").returncode == 0
    wb = openpyxl.load_workbook(dest / "model.xlsx", rich_text=True)
    wb["notes"]["H40"] = CellRichText(["plain ", TextBlock(InlineFont(b=True), "bold")])
    wb.save(dest / "model.xlsx")
    theme = _rotm(env, "theme", str(dest / "model.xlsx"), "--in-place", "--style", "candy", "--json", "-")
    assert theme.returncode == 0, theme.stdout[-3000:]
    assert json.loads(theme.stdout)["data"]["writer"] == "excel"
    band = _band_cells_of(direct)
    assert band and _band_cells_of(dest) == band and _typed(dest) == _typed(direct)
    got, want = _all_cells_look(dest / "model.xlsx"), _all_cells_look(direct / "model.xlsx")
    from lib import common
    keys = [f"{s}!{common.col_letter(c)}{r}" for s, r, c in band] + \
           [f"{s}!B{r}" for s, r in sorted({(s, r) for s, r, _c in band})]
    # font name, size, bold and fill of each band and heading cell (colour kinds may differ after Excel saves)
    assert [(k, got[k][:2] + got[k][3:4] + (got[k][5],)) for k in keys] == \
           [(k, want[k][:2] + want[k][3:4] + (want[k][5],)) for k in keys]
