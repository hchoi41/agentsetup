"""Exercise the saved query-result name and its witnesses without starting Excel."""
from copy import deepcopy
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from lib import audit, check
from test_sheets_names import PART, RULE, _built, _expect, _hits

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
BOOK_RELS = "xl/_rels/workbook.xml.rels"
QT = "xl/queryTables/queryTable1.xml"
CONNECTIONS = "xl/connections.xml"
NAME = "ExternalData_1"
AREA = "raw_lines!$A$1:$D$61"


def _rels_part(part):
    folder, filename = part.rsplit("/", 1)
    return f"{folder}/_rels/{filename}.rels"


def _rel(root, rid, kind, target):
    return ET.SubElement(root, PKG + "Relationship", Id=rid, Type=f"{DOC}/{kind}", Target=target)


def _override(model, part, kind):
    ET.SubElement(model.types, CT + "Override", PartName="/" + part,
                  ContentType=f"application/vnd.openxmlformats-officedocument.spreadsheetml.{kind}+xml")


@pytest.fixture
def model(tmp_path):
    path = _built(tmp_path, "sheets")
    with ZipFile(path) as package:
        parts = {n: package.read(n) for n in package.namelist()}
        worksheets = audit._sheet_part_names(package)

    def edit(part):
        if isinstance(parts[part], bytes):
            parts[part] = ET.fromstring(parts[part])
        return parts[part]

    book = edit(PART)
    sheets = book.findall(MAIN + "sheets/" + MAIN + "sheet")
    ids = {s.get("name"): str(i) for i, s in enumerate(sheets)}
    names = book.find(MAIN + "definedNames")
    if names is None:
        names = ET.SubElement(book, MAIN + "definedNames")
    entry = ET.SubElement(names, MAIN + "definedName", name=NAME, localSheetId=ids["raw_lines"])
    entry.text = AREA
    table_part = next(n for n, data in parts.items()
                      if n.startswith("xl/tables/") and n.endswith(".xml")
                      and b'displayName="tbl_raw_lines"' in data)

    def save():
        with ZipFile(path, "w", ZIP_DEFLATED) as package:
            for part, data in parts.items():
                if isinstance(data, ET.Element):
                    data = ET.tostring(data, encoding="utf-8")
                package.writestr(part, data)

    def report():
        save()
        return audit.audit_workbook(path, strict=True, rules=[RULE])

    return SimpleNamespace(path=path, parts=parts, edit=edit, save=save, report=report, sheets=sheets,
                           ids=ids, names=names, entry=entry, worksheets=worksheets, table_part=table_part,
                           table=edit(table_part), types=edit("[Content_Types].xml"))


def _attach(model, *, direct=False):
    # Same table -> queryTable -> connection parts as an Excel load. Put the workbook
    # relationship in the fixture too, so the audit can identify the connections part.
    if direct:
        rels = model.edit(_rels_part(model.worksheets["raw_lines"]))
    else:
        model.table.set("tableType", "queryTable")
        rels = ET.Element(PKG + "Relationships")
        model.parts[_rels_part(model.table_part)] = rels
    model.qt_rel = _rel(rels, "queryResult", "queryTable", "../queryTables/queryTable1.xml")
    model.qt = ET.Element(MAIN + "queryTable", name=NAME, connectionId="1", autoFormatId="16")
    model.parts[QT] = model.qt
    model.connections = ET.Element(MAIN + "connections")
    model.parts[CONNECTIONS] = model.connections
    connection = ET.SubElement(model.connections, MAIN + "connection", id="1", name="Query - q_lines",
                               type="5", refreshedVersion="8", saveData="1")
    ET.SubElement(connection, MAIN + "dbPr", connection="Provider=Microsoft.Mashup.OleDb.1;Location=q_lines")
    model.conn_rel = _rel(model.edit(BOOK_RELS), "queryConnections", "connections", "connections.xml")
    _override(model, QT, "queryTable")
    _override(model, CONNECTIONS, "connections")
    return model


@pytest.fixture
def query(model):
    return _attach(model)


def _error(model):
    report = model.report()
    hits = _hits(report)
    assert report.exit_code == 1 and len(hits) == 1, [f.line() for f in report.findings]
    assert hits[0].severity == "error" and hits[0].data["name"] == model.entry.get("name")


def _formula(model, kind, expression):
    sheet = model.edit(model.worksheets["cover"])
    if kind == "cell":
        data = sheet.find(MAIN + "sheetData")
        index = 1 + max(int(row.get("r")) for row in data.findall(MAIN + "row"))
        row = ET.SubElement(data, MAIN + "row", r=str(index))
        cell = ET.SubElement(row, MAIN + "c", r=f"A{index}")
        formula = ET.SubElement(cell, MAIN + "f")
    elif kind == "validation":
        validations = sheet.find(MAIN + "dataValidations")
        if validations is None:
            validations = ET.SubElement(sheet, MAIN + "dataValidations")
        validation = ET.SubElement(validations, MAIN + "dataValidation", type="custom", sqref="A1")
        validations.set("count", str(len(validations)))
        formula = ET.SubElement(validation, MAIN + "formula1")
    elif kind == "conditional":
        formatting = ET.SubElement(sheet, MAIN + "conditionalFormatting", sqref="A1")
        rule = ET.SubElement(formatting, MAIN + "cfRule", type="expression", priority="1")
        formula = ET.SubElement(rule, MAIN + "formula")
    else:
        formula = ET.SubElement(model.names, MAIN + "definedName", name="uses_result")
    formula.text = expression


def test_query_result_is_info_with_witnesses(query):
    assert query.table.get("ref") == "A1:D61"
    report = query.report()
    _expect(report, {(NAME, "raw_lines", AREA): "info"})
    finding, = _hits(report)
    for witness in (query.table_part, f"query table {NAME!r}", "connection id '1'",
                    "(query result created by the application, allowed)"):
        assert witness in finding.message
    assert check.query_tables(query.path) == {"raw_lines": "q_lines"}


def test_non_a1_quoted_sheet_and_custom_name(query):
    sheet = query.sheets[int(query.ids["raw_lines"])]
    sheet.set("name", "Owner's data")
    query.entry.set("name", "Imported.Rows")
    query.qt.set("name", "Imported.Rows")
    query.table.set("ref", "B3:E63")
    query.entry.text = "'Owner''s data'!$b$3:$e$63"
    _expect(query.report(), {("Imported.Rows", "Owner's data", query.entry.text): "info"})
    assert check.query_tables(query.path) == {}


def test_longer_formula_tokens_are_distinct(query):
    _formula(query, "cell", "SUM(ExternalData_10,ExternalData_1.total,other_ExternalData_1)")
    _expect(query.report(), {(NAME, "raw_lines", AREA): "info"})


def test_hand_made_external_data_name(model):
    model.entry.set("name", "ExternalData_9")
    model.entry.set("hidden", "1")
    _error(model)


@pytest.mark.parametrize("value", [
    "raw_lines!$A$2:$D$61",
    "'cover'!$A$1:$D$61",
    "raw_lines!A1:$D$61",
    "#REF!",
    "raw_lines!$A$1:$D$61,raw_lines!$F$1",
    "raw_lines!$A$1:$D$61 raw_lines!$A$1:$D$61",
    "OFFSET(raw_lines!$A$1,0,0,61,4)",
], ids=["range-mismatch", "wrong-sheet-in-value", "relative", "broken", "union", "intersection", "function-value"])
def test_unproved_area(query, value):
    query.entry.text = value
    _error(query)


@pytest.mark.parametrize("scope", ["workbook", "cover"])
def test_wrong_scope(query, scope):
    if scope == "workbook":
        del query.entry.attrib["localSheetId"]
    else:
        query.entry.set("localSheetId", query.ids[scope])
    _error(query)


@pytest.mark.parametrize(("attribute", "value"), [
    ("connectionId", "2"), ("connectionId", None), ("name", "externaldata_1"),
], ids=["dangling-connection", "missing-connection-id", "case-different-query-name"])
def test_missing_query_witness(query, attribute, value):
    if value is None:
        del query.qt.attrib[attribute]
    else:
        query.qt.set(attribute, value)
    _error(query)


def test_ordinary_table_type(query):
    query.table.set("tableType", "worksheet")
    _error(query)


def test_two_defined_names_for_one_query_table(query):
    query.names.append(deepcopy(query.entry))
    report = query.report()
    assert report.exit_code == 1
    finding, = _hits(report)
    assert finding.data["name"] == NAME
    assert finding.severity == "error"
    assert finding.count == 2


def test_two_query_tables_with_the_same_name(query):
    other_table = "xl/tables/otherResult.xml"
    other_qt = "xl/queryTables/otherResult.xml"
    table = deepcopy(query.table)
    table.attrib.update(id="900", name="otherResult", displayName="otherResult", ref="G1:J61")
    query.parts[other_table] = table
    query.parts[other_qt] = deepcopy(query.qt)
    table_rels = ET.Element(PKG + "Relationships")
    _rel(table_rels, "queryResult", "queryTable", "/" + other_qt)
    query.parts[_rels_part(other_table)] = table_rels
    sheet_part = query.worksheets["raw_lines"]
    _rel(query.edit(_rels_part(sheet_part)), "otherResult", "table", "/" + other_table)
    tables = query.edit(sheet_part).find(MAIN + "tableParts")
    ET.SubElement(tables, MAIN + "tablePart", {f"{{{DOC}}}id": "otherResult"})
    tables.set("count", str(len(tables)))
    _override(query, other_table, "table")
    _override(query, other_qt, "queryTable")
    _error(query)


@pytest.mark.parametrize("kind", ["cell", "defined-name", "validation", "conditional"])
def test_formula_use_counts(query, kind):
    _formula(query, kind, "SUM('raw_lines'!eXternalData_1)")
    report = query.report()
    assert report.exit_code == 1
    target, = [f for f in _hits(report) if f.data["name"] == NAME]
    assert target.severity == "error"


@pytest.mark.parametrize("flag", ["function", "vbProcedure", "xlm"])
def test_function_flags(query, flag):
    query.entry.set(flag, "1")
    _error(query)


def test_child_element(query):
    ET.SubElement(query.entry, MAIN + "extLst")
    _error(query)


def test_legacy_direct_query(model):
    _attach(model, direct=True)
    _error(model)


@pytest.mark.parametrize("damage", ["missing-part", "malformed-xml", "external", "wrong-type",
                                    "orphan-connections", "duplicate-connection"])
def test_invalid_package_witness(query, damage):
    if damage == "missing-part":
        del query.parts[QT]
    elif damage == "malformed-xml":
        query.parts[QT] = b"<queryTable"
    elif damage == "external":
        query.qt_rel.set("TargetMode", "External")
    elif damage == "wrong-type":
        query.qt_rel.set("Type", "https://example.invalid/queryTable")
    elif damage == "orphan-connections":
        query.edit(BOOK_RELS).remove(query.conn_rel)
    else:
        query.connections.append(deepcopy(query.connections[0]))
    _error(query)


def test_scan_limit_counts_the_name(query, monkeypatch):
    monkeypatch.setattr(audit, "XML_SCAN_LIMIT", 1)
    _error(query)


def test_query_part_resolves_at_another_internal_path(query):
    part = "xl/imports/result.xml"
    query.parts[part] = query.parts.pop(QT)
    query.qt_rel.set("Target", "../imports/./result.xml")
    override, = [o for o in query.types if o.get("PartName") == "/" + QT]
    override.set("PartName", "/" + part)
    _expect(query.report(), {(NAME, "raw_lines", AREA): "info"})
