"""Audit the defined names in a built model and replay the first Stop after writing it."""
import shutil
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook
from openpyxl.workbook.defined_name import DefinedName

from lib import audit, build, common
from test_hooks import HOOKS, ROTM, assert_silent, bash, run_hook, stop
from test_v4_check import starter

RULE = "X-SHEETS-NAME"
PART = "xl/workbook.xml"
AREA = "raw_lines!$A$2:$D$61"
CELL_NAME = ("raw_line_cells", "workbook", AREA)


def _built(tmp_path, product, *, watch=False):
    root = starter(tmp_path / "model", spec_edit=lambda spec: spec.update(product=product))
    if watch:
        if not (HOOKS / "finish_check.py").is_file():
            pytest.skip("the Stop hook needs the plugin folder")
        # The pre-call records the model folder before the workbook exists.
        assert_silent(run_hook("raw_guard", bash(f"{ROTM} build model.spec.json", root, sid="names")))
    result = build.build(root / "model.spec.json", strict=True, power_query=False)
    assert result.exit_code == 0, [f.line() for f in result.findings]
    return root / "model.xlsx"


def _package_names(path):
    with ZipFile(path) as package:
        return ET.fromstring(package.read(PART)).findall("{*}definedNames/{*}definedName")


def _add_names(path, *entries):
    book = load_workbook(path)
    for name, scope, value in entries:
        owner = book if scope == "workbook" else book[scope]
        owner.defined_names.add(DefinedName(name, attr_text=value))
    book.save(path)
    book.close()


def _finish(path, *, blocked):
    payload = stop(path.parent, sid="names", last="The workbook was not recalculated.")
    out = run_hook("finish_check", payload)
    session = common.read_json(common.state_dir() / "sessions" / "names.json")
    assert session["write_seq"] == 1
    written, = session["written"].values()
    assert Path(written["path"]) == path
    if blocked:
        assert out.code == 0 and out.stderr == "", out
        decision = out.json()
        assert decision["decision"] == "block"
        assert "audit not passed: the strict audit of this version found" in decision["reason"]
    else:
        assert_silent(out)
        disclosure, = session["disclosed"].values()
        assert disclosure["sha256"] == common.file_sha256(path)


def _hits(report, rule=RULE):
    return [f for f in report.findings if f.rule == rule]


@pytest.mark.parametrize("product", ["sheets", "both"])
def test_build_keeps_the_table_and_writes_no_defined_names(tmp_path, product):
    path = _built(tmp_path, product, watch=True)
    assert _package_names(path) == []
    book = load_workbook(path)
    assert book["raw_lines"].tables["tbl_raw_lines"].ref == "A1:D61"
    book.close()
    report = audit.audit_workbook(path, strict=True)
    assert report.data["product"] == product
    assert report.exit_code == 0 and not _hits(report), [f.line() for f in report.findings]
    _finish(path, blocked=False)


def test_excel_keeps_the_named_range(tmp_path):
    path = _built(tmp_path, "excel", watch=True)
    _add_names(path, CELL_NAME)
    assert [(n.get("name"), n.text) for n in _package_names(path)] == [(CELL_NAME[0], AREA)]
    report = audit.audit_workbook(path, strict=True)
    assert report.data["product"] == "excel"
    assert report.exit_code == 0 and not _hits(report), [f.line() for f in report.findings]
    _finish(path, blocked=False)


def test_excel_formula_using_a_name_still_warns_and_blocks_stop(tmp_path):
    path = _built(tmp_path, "excel", watch=True)
    _add_names(path, CELL_NAME)
    book = load_workbook(path)
    book["cover"]["B5"] = "=SUM(raw_line_cells)"
    book.save(path)
    book.close()
    report = audit.audit_workbook(path, strict=True)
    assert report.exit_code == 1 and not _hits(report)
    assert report.counts()["errors"] == 0 and report.counts()["warnings"] == 1
    warning, = _hits(report, "F-NAME")
    assert (warning.severity, warning.sheet, warning.cell) == ("warning", "cover", "B5")
    assert CELL_NAME[0] in warning.message
    _finish(path, blocked=True)


def _expect(report, expected, *, product="sheets", source="manifest"):
    findings = _hits(report)
    actual = [(f.data["name"], f.data["scope"], f.data["value"], f.severity) for f in findings]
    assert sorted(actual) == sorted((*entry, severity) for entry, severity in expected.items()), actual
    assert report.exit_code == (1 if "error" in expected.values() else 0)
    for f in findings:
        assert f.data["product_source"] == source and f.data["product"] == product
        for text in (f.data["name"], f.data["scope"], f.data["value"], product, source):
            assert text in f.message, f.line()
        if f.severity == "error":
            assert "!" in f.fix and "delete" in f.fix.lower() and "product: excel" in f.fix


@pytest.mark.parametrize("product", ["sheets", "both"])
def test_raw_cell_name_blocks_stop(tmp_path, product):
    path = _built(tmp_path, product, watch=True)
    _add_names(path, CELL_NAME)
    report = audit.audit_workbook(path, strict=True)
    _expect(report, {CELL_NAME: "error"}, product=product)
    _finish(path, blocked=True)


def test_scoped_unused_and_shadowed_names(tmp_path):
    path = _built(tmp_path, "sheets")
    local = ("local_cells", "calc", AREA)
    shadowed = ("shadowed_cells", "workbook", AREA)
    _add_names(path, CELL_NAME, local, shadowed)
    # A later record with the same name and scope hides the range in openpyxl's dictionary.
    tmp = path.with_suffix(".tmp")
    with ZipFile(path) as src, ZipFile(tmp, "w") as dst:
        for part in src.infolist():
            data = src.read(part)
            if part.filename == PART:
                root = ET.fromstring(data)
                names = root.find("{*}definedNames")
                last = deepcopy(next(n for n in names if n.get("name") == shadowed[0]))
                last.text = "0"
                names.append(last)
                data = ET.tostring(root, encoding="utf-8")
            dst.writestr(part, data)
    tmp.replace(path)
    book = load_workbook(path)
    assert book.defined_names[shadowed[0]].value == "0"
    book.close()
    _expect(audit.audit_workbook(path, strict=True), {
        CELL_NAME: "error", local: "error", shadowed: "error", (shadowed[0], "workbook", "0"): "info",
    })


def test_literals_and_reserved_names_are_information(tmp_path):
    path = _built(tmp_path, "sheets")
    entries = [
        ("numeric_rate", "workbook", "=0.05"), ("signed_number", "workbook", "=-1.5E+2"),
        ("caption", "workbook", '"a ""quote"""'), ("yes_flag", "workbook", "TRUE"),
        ("no_flag", "calc", "=FALSE"), ("_xlnm.Print_Area", "raw_lines", AREA),
    ]
    _add_names(path, *entries)
    book = load_workbook(path)
    assert "_xlnm.Print_Area" not in book["raw_lines"].defined_names
    book.close()
    _expect(audit.audit_workbook(path, strict=True), dict.fromkeys(entries, "info"))


def test_unproved_values_fail_closed(tmp_path):
    path = _built(tmp_path, "sheets")
    values = {
        "offset_cells": "OFFSET(raw_lines!$A$1,0,0,10,1)", "indirect_cell": 'INDIRECT("A1")',
        "table_amount": "tbl_raw_lines[amount]", "broken_ref": "#REF!", "broken_in_text": '"#REF!"',
        "unfinished": "SUM(", "blank_value": "", "computed": "=1+1",
        "_XLNM.other": AREA,
    }
    entries = [(name, "workbook", value) for name, value in values.items()]
    _add_names(path, *entries)
    _expect(audit.audit_workbook(path, strict=True), dict.fromkeys(entries, "error"))


def test_loose_workbook_defaults_to_both(tmp_path):
    built = _built(tmp_path, "excel")
    path = tmp_path / "loose.xlsx"
    shutil.copyfile(built, path)
    _add_names(path, CELL_NAME)
    report = audit.audit_workbook(path, strict=True)
    assert report.data["mode"] == "inferred"
    _expect(report, {CELL_NAME: "error"}, product="both", source="default")
    assert "product: excel" in _hits(report)[0].message


def test_selected_rule_reports_override_spec_and_marker_sources(tmp_path):
    path = _built(tmp_path, "sheets")
    loose = path.with_name("without_manifest.xlsx")
    shutil.copyfile(path, loose)
    _add_names(loose, CELL_NAME)
    spec = path.parent / "model.spec.json"
    for options, product, source in [
        ({"spec": spec, "product": "both"}, "both", "--product"),
        ({"spec": spec}, "sheets", "spec"), ({}, "both", "marker"),
    ]:
        report = audit.audit_workbook(loose, strict=True, rules=[RULE], **options)
        assert {f.rule for f in report.findings} == {RULE}
        _expect(report, {CELL_NAME: "error"}, product=product, source=source)
