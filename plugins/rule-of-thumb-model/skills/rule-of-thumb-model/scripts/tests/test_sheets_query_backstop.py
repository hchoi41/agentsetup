"""Whole-token backstop for the saved query-result name exemption."""
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from test_sheets_query_names import (
    BOOK_RELS, DOC, MAIN, NAME, PART, PKG, _rel, _rels_part, model, query,
)
from test_sheets_query_uses import _cell, _local, _target


@pytest.mark.parametrize(("sheet", "expression"), [
    ("raw_lines", 'INDIRECT("ExternalData_1"&"")'),
    ("cover", '_xlfn.IFNA(INDIRECT("raw_lines!ExternalData_1"&""),0)'),
    ("raw_lines", 'N("ExternalData_1")'),
    ("cover", 'INDIRECT("[Book1.xlsx]raw_lines!ExternalData_1")'),
])
def test_unresolved_cell_text(query, sheet, expression):
    address = _cell(query, sheet, expression)
    finding = _target(query, "error", part=query.worksheets[sheet], phrase="not verified")
    assert finding.data["place"].endswith(f"cell {address}")
    assert "Keep the name" in finding.fix and "delete the name" not in finding.fix.lower()


@pytest.mark.parametrize("mixed", [False, True])
def test_other_definition_text(query, mixed):
    other = ET.SubElement(query.names, MAIN + "definedName", name="lookup_label")
    if mixed:
        other.text = "External"
        child = ET.SubElement(other, MAIN + "ext")
        child.text, child.tail = "Data_", "1"
    else:
        other.text = '"externaldata_1"'
    finding = _target(query, "error", part=PART, phrase="not verified")
    assert "lookup_label" in finding.data["place"]


def test_worksheet_relationship_with_mixed_formula_text(query):
    part = "docProps/import.xml"
    rid = "extraWorksheet"
    _rel(query.edit(BOOK_RELS), rid, "worksheet", "/" + part)
    sheets = query.edit(PART).find(MAIN + "sheets")
    ET.SubElement(sheets, MAIN + "sheet", name="extra", sheetId="895", attrib={f"{{{DOC}}}id": rid})
    sheet = query.parts[part] = ET.Element(MAIN + "worksheet")
    data = ET.SubElement(sheet, MAIN + "sheetData")
    cell = ET.SubElement(ET.SubElement(data, MAIN + "row", r="1"), MAIN + "c", r="A1")
    formula = ET.SubElement(cell, MAIN + "f")
    formula.text = "External"
    child = ET.SubElement(formula, MAIN + "ext")
    child.text, child.tail = "Data_", "1"
    finding = _target(query, "error", part=part, phrase="not verified")
    assert finding.data["place"].endswith("cell A1")


@pytest.mark.parametrize(("source_sheet", "external", "phrase"), [
    ("RAW_LINES", False, "used at"),
    ("cover", False, "not verified"),
    ("raw_lines", True, "not verified"),
])
def test_consolidation_source(query, source_sheet, external, phrase):
    _local(query, "cover")
    part = query.worksheets["cover"]
    consolidation = ET.SubElement(query.edit(part), MAIN + "dataConsolidate")
    refs = ET.SubElement(consolidation, MAIN + "dataRefs", count="1")
    ref = ET.SubElement(refs, MAIN + "dataRef", sheet=source_sheet, name=NAME)
    if external:
        rels = _rels_part(part)
        if rels not in query.parts:
            query.parts[rels] = ET.Element(PKG + "Relationships")
        ref.set(f"{{{DOC}}}id", "otherWorkbook")
        _rel(query.edit(rels), "otherWorkbook", "externalLinkPath", "other.xlsx").set("TargetMode", "External")
    finding = _target(query, "error", part=part, phrase=phrase)
    assert finding.data["place"].endswith("dataRef@name")


@pytest.mark.parametrize(("value", "phrase"), [(NAME, "used at"), (f"label: {NAME}", "not verified")])
def test_m_string(query, value, phrase):
    part = "customXml/item91.xml"
    payload = BytesIO()
    with ZipFile(payload, "w") as archive:
        archive.writestr("Formulas/Section1.m", f'section Section1; shared Label = "{value}";')
    query.parts[part] = payload.getvalue()
    _target(query, "error", part=part, phrase=phrase)


def test_clean_query_name(query):
    finding = _target(query, "info")
    assert "query result created by the application" in finding.message
