"""Static query-result reference and attachment proofs in saved OPC packages."""
import base64
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from lib import audit, check
from test_sheets_query_names import (
    AREA, CONNECTIONS, CT, DOC, MAIN, NAME, PART, PKG, RULE,
    _hits, _rel, _rels_part, model, query,
)


CHART = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
DRAW = "{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}"
X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
QUALIFIED = "'raw_lines'!ExternalData_1"


def _target(query, severity, *, part=None, phrase=None):
    return _target_report(query.report(), severity, part=part, phrase=phrase)


def _target_report(report, severity, *, part=None, phrase=None):
    finding, = [f for f in _hits(report) if f.data["name"] == NAME and f.data["scope"] == "raw_lines"]
    assert finding.severity == severity, [f.line() for f in report.findings]
    if severity == "error":
        assert report.exit_code == 1
    if part:
        assert finding.data["part"] == part
        assert part in finding.message
        assert part in finding.data["reason"]
    if phrase:
        assert phrase in finding.message
        assert phrase in finding.data["reason"]
    return finding


def _cell(query, sheet, expression=None, *, value=None):
    root = query.edit(query.worksheets[sheet])
    data = root.find(MAIN + "sheetData")
    n = 1 + max((int(row.get("r")) for row in data.findall(MAIN + "row")), default=0)
    row = ET.SubElement(data, MAIN + "row", r=str(n))
    address = f"A{n}"
    cell = ET.SubElement(row, MAIN + "c", r=address)
    if expression is None:
        cell.set("t", "inlineStr")
        ET.SubElement(ET.SubElement(cell, MAIN + "is"), MAIN + "t").text = value
    else:
        ET.SubElement(cell, MAIN + "f").text = expression
    return address


def _type(query, part, mime):
    ET.SubElement(query.types, CT + "Override", PartName="/" + part, ContentType=mime)


def _local(query, sheet):
    attrs = {"name": NAME}
    if sheet is not None:
        attrs["localSheetId"] = query.ids[sheet]
    ET.SubElement(query.names, MAIN + "definedName", attrs).text = "17"


def _linked_chart(query, site):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference

    # Transplant a complete drawing and chart so the normal strict entry
    # point opens a real chart without round-tripping the query workbook.
    donor = Workbook()
    ws = donor.active
    ws.append([1])
    chart = BarChart()
    chart.add_data(Reference(ws, min_col=1, min_row=1, max_row=1))
    ws.add_chart(chart, "D3")
    archive = BytesIO()
    donor.save(archive)
    drawing_part = "xl/drawings/drawing895.xml"
    chart_part = "xl/charts/chart895.xml"
    with ZipFile(archive) as z:
        drawing = ET.fromstring(z.read("xl/drawings/drawing1.xml"))
        chart = ET.fromstring(z.read("xl/charts/chart1.xml"))
    query.parts[drawing_part] = drawing
    query.parts[chart_part] = chart
    if site == "series":
        chart.find(".//" + CHART + "ser/" + CHART + "val//" + CHART + "f").text = QUALIFIED
    else:
        inner = chart.find(CHART + "chart")
        title = ET.Element(CHART + "title")
        inner.insert(0, title)
        tx = ET.SubElement(title, CHART + "tx")
        ET.SubElement(ET.SubElement(tx, CHART + "strRef"), CHART + "f").text = QUALIFIED
    sheet_part = query.worksheets["cover"]
    rels_part = _rels_part(sheet_part)
    if rels_part not in query.parts:
        query.parts[rels_part] = ET.Element(PKG + "Relationships")
    _rel(query.edit(rels_part), "queryUseDrawing", "drawing", "/" + drawing_part)
    ET.SubElement(query.edit(sheet_part), MAIN + "drawing", {f"{{{DOC}}}id": "queryUseDrawing"})
    rels = ET.Element(PKG + "Relationships")
    chart_id = drawing.find(".//" + CHART + "chart").get(f"{{{DOC}}}id")
    _rel(rels, chart_id, "chart", "/" + chart_part)
    query.parts[_rels_part(drawing_part)] = rels
    _type(query, drawing_part, "application/vnd.openxmlformats-officedocument.drawing+xml")
    _type(query, chart_part, "application/vnd.openxmlformats-officedocument.drawingml.chart+xml")
    return chart_part


@pytest.mark.parametrize("site", ["series", "title"])
def test_chart_is_the_only_use(query, site):
    _target(query, "error", part=_linked_chart(query, site), phrase="used at")


def _ordinary_table(query):
    part = "xl/tables/table895.xml"
    header = _cell(query, "cover", value="Lookup")
    last = _cell(query, "cover", value="value")
    table = ET.Element(MAIN + "table", id="895", name="tblLookup895",
                       displayName="tblLookup895", ref=f"{header}:{last}")
    columns = ET.SubElement(table, MAIN + "tableColumns", count="1")
    ET.SubElement(columns, MAIN + "tableColumn", id="1", name="Lookup")
    query.parts[part] = table
    _type(query, part, "application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml")

    owner = query.worksheets["cover"]
    sheet = query.edit(owner)
    tables = sheet.find(MAIN + "tableParts")
    if tables is None:
        tables = ET.SubElement(sheet, MAIN + "tableParts")
    rid = "ordinaryTable895"
    ET.SubElement(tables, MAIN + "tablePart", {f"{{{DOC}}}id": rid})
    tables.set("count", str(len(tables)))
    rels = _rels_part(owner)
    if rels not in query.parts:
        query.parts[rels] = ET.Element(PKG + "Relationships")
    _rel(query.edit(rels), rid, "table", "/" + part)
    return part


@pytest.mark.parametrize("field", ["calculatedColumnFormula", "totalsRowFormula"])
@pytest.mark.parametrize("owning", [True, False], ids=["query-table", "ordinary-table"])
def test_table_formula(query, field, owning):
    part = query.table_part if owning else _ordinary_table(query)
    column = query.edit(part).find(".//" + MAIN + "tableColumn")
    ET.SubElement(column, MAIN + field).text = NAME if owning else QUALIFIED
    _target(query, "error", part=part, phrase="used at")


def test_displayed_text(query):
    _cell(query, "raw_lines", value=NAME)
    _target(query, "info")


def test_other_local_binding(query):
    _local(query, "cover")
    _cell(query, "cover", NAME)
    _target(query, "error", part=query.worksheets["cover"], phrase="not verified")


@pytest.mark.parametrize(("sheet", "expression", "severity"), [
    ("cover", QUALIFIED, "error"),
    ("cover", "'RAW_LINES'!externaldata_1", "error"),
    ("raw_lines", 'INDIRECT("ExternalData_1")', "error"),
    ("cover", 'INDIRECT("raw_lines!ExternalData_1")', "error"),
    ("cover", 'HYPERLINK("#\'raw_lines\'!ExternalData_1","go")', "error"),
    ("cover", '_xlfn.IFNA(INDIRECT( "raw_lines!ExternalData_1" ),0)', "error"),
    ("cover", '_xlfn.IFNA(INDIRECT("raw_lines!ExternalData_1"&""),0)', "not verified"),
    ("raw_lines", '"ExternalData_1"', "not verified"),
    ("raw_lines", 'IF(TRUE,"ExternalData_1","")', "not verified"),
    ("raw_lines", 'INDIRECT("ExternalData_1"&"")', "not verified"),
    ("raw_lines", 'INDIRECT("A1","ExternalData_1")', "not verified"),
    ("raw_lines", 'HYPERLINK("#A1","#ExternalData_1")', "not verified"),
    ("raw_lines", "ExternalData_1(1)", "not verified"),
    ("raw_lines", "Table1[ExternalData_1]", "not verified"),
    ("raw_lines", "'cover'!ExternalData_1", "not verified"),
    ("raw_lines", "'[1]raw_lines'!ExternalData_1", "not verified"),
    ("raw_lines", "[2]!ExternalData_1", "not verified"),
])
def test_formula_operands(query, sheet, expression, severity):
    _cell(query, sheet, expression)
    if severity == "error":
        _target(query, "error", part=query.worksheets[sheet], phrase="used at")
    elif severity == "not verified":
        _target(query, "error", part=query.worksheets[sheet], phrase="not verified")
    else:
        _target(query, "info")


def test_doubled_quote_in_qualifier(query):
    query.sheets[int(query.ids["raw_lines"])].set("name", "Owner's data")
    query.entry.text = "'Owner''s data'!$A$1:$D$61"
    _cell(query, "cover", "'OWNER''S DATA'!ExternalData_1")
    finding, = [f for f in _hits(query.report()) if f.data["name"] == NAME]
    assert finding.severity == "error" and "used at" in finding.message


@pytest.mark.parametrize("global_name", [False, True])
def test_zero_workbook_index(query, global_name):
    if global_name:
        _local(query, None)
    _cell(query, "raw_lines", "[0]!ExternalData_1")
    _target(query, "error", part=query.worksheets["raw_lines"], phrase="not verified because")


@pytest.mark.parametrize("expression", ["'unknown sheet'!ExternalData_1", 'SUM("unfinished'])
def test_undecidable_formula_names_the_cell(query, expression):
    address = _cell(query, "cover", expression)
    finding = _target(query, "error", part=query.worksheets["cover"], phrase="not verified because")
    assert address in finding.data["place"]


@pytest.mark.parametrize("scope", [None, "raw_lines", "cover"])
def test_other_defined_name(query, scope):
    if scope == "cover":
        _local(query, scope)
    attrs = {"name": "another_definition"}
    if scope:
        attrs["localSheetId"] = query.ids[scope]
    ET.SubElement(query.names, MAIN + "definedName", attrs).text = NAME
    _target(query, "error", part=PART, phrase="used at" if scope == "raw_lines" else "not verified because")


@pytest.mark.parametrize(("tag", "attr"), [
    ("cfvo", "val"), ("hyperlink", "location"), ("dataRef", "name"),
    ("controlPr", "linkedCell"), ("controlPr", "listFillRange"), ("controlPr", "macro"),
    ("objectPr", "linkedCell"), ("objectPr", "listFillRange"), ("objectPr", "macro"),
    ("oleObject", "link"),
])
def test_sheet_attribute(query, tag, attr):
    part = query.worksheets["raw_lines"]
    extension = ET.SubElement(query.edit(part), MAIN + "extLst")
    ext = ET.SubElement(extension, MAIN + "ext", uri="query-name-test")
    ET.SubElement(ext, X14 + tag, {attr: NAME})
    _target(query, "error", part=part, phrase="used at")


@pytest.mark.parametrize(("parent", "wrapper"), [
    ("dataValidation", "formula1"), ("cfRule", "formula"), ("sparkline", None),
])
def test_extended_sheet_formula(query, parent, wrapper):
    part = query.worksheets["raw_lines"]
    ext = ET.SubElement(ET.SubElement(query.edit(part), MAIN + "extLst"), MAIN + "ext", uri="query-name-test")
    node = ET.SubElement(ext, X14 + parent)
    if wrapper:
        node = ET.SubElement(node, X14 + wrapper)
    ET.SubElement(node, XM + "f").text = NAME
    _target(query, "error", part=part, phrase="used at")


@pytest.mark.parametrize(("part", "root", "tag", "attr"), [
    ("xl/charts/chartEx91.xml", "chartSpace", "f", None),
    ("xl/drawings/userShapes91.xml", "userShapes", "f", None),
    ("xl/drawings/drawing91.xml", "wsDr", "sp", "textlink"),
    ("xl/drawings/drawing91.xml", "wsDr", "sp", "macro"),
    ("xl/drawings/drawing91.xml", "wsDr", "cameraTool", "cellRange"),
    *(("xl/drawings/form91.vml", "xml", tag, None)
      for tag in ("FmlaLink", "FmlaRange", "FmlaGroup", "FmlaTxbx", "FmlaPict", "FmlaMacro")),
    *(("xl/ctrlProps/ctrlProp91.xml", "formControlPr", None, attr)
      for attr in ("fmlaLink", "fmlaRange", "fmlaGroup", "fmlaTxbx", "macro")),
    ("xl/chartsheets/sheet91.xml", "chartsheet", "f", None),
    ("xl/dialogsheets/sheet91.xml", "dialogsheet", "formula", None),
    ("xl/macrosheets/sheet91.xml", "macrosheet", "formula2", None),
])
def test_unlisted_part_is_scanned(query, part, root, tag, attr):
    node = ET.Element(root)
    query.parts[part] = node
    if tag:
        node = ET.SubElement(node, tag)
    if attr:
        node.set(attr, QUALIFIED)
    else:
        node.text = QUALIFIED
    _target(query, "error", part=part, phrase="used at")


def test_chart_with_no_sheet_qualifier(query):
    part = "xl/charts/chart91.xml"
    root = ET.Element(CHART + "chartSpace")
    ET.SubElement(root, CHART + "f").text = NAME
    query.parts[part] = root
    _target(query, "error", part=part, phrase="not verified because")


@pytest.mark.parametrize("tag", ["worksheetSource", "rangeSet"])
@pytest.mark.parametrize("sheet", ["RAW_LINES", None, "cover"])
def test_pivot_source(query, tag, sheet):
    part = "xl/pivotCache/pivotCacheDefinition91.xml"
    root = ET.Element(MAIN + "pivotCacheDefinition")
    source = ET.SubElement(root, MAIN + tag, name=NAME)
    if sheet:
        source.set("sheet", sheet)
    query.parts[part] = root
    _target(query, "error", part=part, phrase="not verified" if sheet == "cover" else "used at")


@pytest.mark.parametrize(("tag", "attr"), [("parameter", "cell"), ("rangePr", "sourceName")])
def test_connection_source(query, tag, attr):
    ET.SubElement(query.connections[0], MAIN + tag, {attr: QUALIFIED})
    _target(query, "error", part=CONNECTIONS, phrase="used at")


@pytest.mark.parametrize("damage", ["detached", "nested", "duplicate-id", "second-owner", "orphan-owner"])
def test_attachment_requires_one_direct_declaration(query, damage):
    sheet = query.edit(query.worksheets["raw_lines"])
    tables = sheet.find(MAIN + "tableParts")
    if damage == "detached":
        sheet.remove(tables)
    elif damage == "nested":
        sheet.remove(tables)
        ET.SubElement(sheet, MAIN + "extLst").append(tables)
    elif damage == "duplicate-id":
        ET.SubElement(tables, MAIN + "tablePart", tables[0].attrib.copy())
    else:
        part = query.worksheets["cover"] if damage == "second-owner" else "xl/worksheets/unlisted.xml"
        if part not in query.parts:
            query.parts[part] = ET.Element(MAIN + "worksheet")
        other = query.edit(part)
        decl = other.find(MAIN + "tableParts")
        if decl is None:
            decl = ET.SubElement(other, MAIN + "tableParts")
        ET.SubElement(decl, MAIN + "tablePart", {f"{{{DOC}}}id": "secondOwner"})
        rels = _rels_part(part)
        if rels not in query.parts:
            query.parts[rels] = ET.Element(PKG + "Relationships")
        _rel(query.edit(rels), "secondOwner", "table", "/" + query.table_part)
    ambiguities = {
        "duplicate-id": (query.worksheets["raw_lines"], "ambiguous tablePart"),
        "second-owner": (query.table_part, "multiple table declarations"),
    }
    part, phrase = ambiguities.get(damage, (None, "not verified because"))
    report = query.report()
    if damage in ambiguities and not _hits(report):
        # openpyxl can reject duplicate tables while loading the workbook.
        # Exercise the saved-name rule on the same file and verify its diagnostic.
        from unittest.mock import Mock

        assert report.exit_code != 0
        ctx = Mock(path=query.path, product="sheets", product_source="manifest")
        audit._sheets_name_rules(ctx)
        hit, = [call for call in ctx.add.call_args_list
                if call.args[0] == RULE and call.kwargs.get("data", {}).get("name") == NAME
                and call.kwargs["data"]["scope"] == "raw_lines"]
        assert hit.args[1] == "error"
        data = hit.kwargs["data"]
        assert data["part"] == part
        assert data["reason"].startswith(f"not verified because {part}:")
        assert phrase in data["reason"] and data["reason"] in hit.args[2]
    else:
        _target_report(report, "error", part=part, phrase=phrase)
    if damage == "detached":
        assert check.query_tables(query.path) == {"raw_lines": "q_lines"}


def test_matching_scope_and_address_on_wrong_sheet(query):
    query.entry.set("localSheetId", query.ids["cover"])
    query.entry.text = "cover!$A$1:$D$61"
    finding, = [f for f in _hits(query.report()) if f.data["name"] == NAME]
    assert finding.severity == "error" and "not verified because" in finding.message


@pytest.mark.parametrize(("part", "payload", "reason"), [
    ("xl/charts/chart91.xml", b"<chartSpace", "not verified because"),
    ("xl/unknown91.xml", b"<unknown/>", "unrecognised part"),
    ("xl/vbaProject.bin", b"\x00\x01", "VBA"),
    ("xl/activeX/activeX91.bin", b"\x00", "ActiveX"),
    ("customXml/item91.xml", b"<DataMashup>!!</DataMashup>", "not verified because"),
])
def test_unverified_part_names_its_entry(query, part, payload, reason):
    query.parts[part] = payload
    _target(query, "error", part=part, phrase=reason)


@pytest.mark.parametrize("aggregate", [False, True])
def test_scan_limit_names_the_entry(query, monkeypatch, aggregate):
    query.save()
    with ZipFile(query.path) as package:
        sizes = [i.file_size for i in package.infolist()]
    limit = sum(sizes) + 32
    monkeypatch.setattr(audit, "XML_SCAN_LIMIT", limit)
    part = "xl/media/scan-limit.bin"
    query.parts[part] = b"A" * (33 if aggregate else limit + 1)
    _target(query, "error", part=part, phrase="package exceeds" if aggregate else "part exceeds")


@pytest.mark.parametrize(("form", "expression", "severity"), [
    ("xml", 'Excel.CurrentWorkbook(){[Name="ExternalData_1"]}[Content]', "error"),
    ("qdeff", 'Excel.CurrentWorkbook(){[Name="raw_lines!ExternalData_1"]}', "error"),
    ("zip", 'Excel.CurrentWorkbook(){[Name="ExternalData_1"]}', "error"),
    ("base64", 'Excel.CurrentWorkbook(){[Name="ExternalData_1"]}', "error"),
    ("xml", '/* "ExternalData_1" */ #"ExternalData_1" & "ExternalData_10"', "info"),
])
def test_power_query_m_strings(query, form, expression, severity):
    part = "customXml/item91.xml"
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("Formulas/Section1.m", "section Section1;\nshared Q = " + expression + ";")
    payload = buffer.getvalue()
    if form == "qdeff":
        payload = bytes(4) + len(payload).to_bytes(4, "little") + payload + bytes(4)
    if form in {"xml", "qdeff"}:
        payload = b'<DataMashup xmlns="http://schemas.microsoft.com/DataMashup">' + base64.b64encode(payload) + b"</DataMashup>"
    elif form == "base64":
        payload = base64.b64encode(payload)
    query.parts[part] = payload
    _target(query, severity, part=part if severity == "error" else None)


def test_shipped_workbooks_have_no_unrecognised_parts():
    root = Path(__file__).resolve().parents[2]
    tests = root / "scripts" / "tests"
    paths = sorted(path for path in root.rglob("*.xlsx") if not path.is_relative_to(tests))
    if not paths:
        pytest.skip("no shipped workbooks outside scripts/tests")
    for path in paths:
        report = audit.audit_workbook(path, strict=True, rules=[RULE])
        assert not [f.line() for f in _hits(report)
                    if "unrecognised part" in f.data.get("reason", "")], str(path)
        # Templates without candidate defined names still exercise the inventory.
        with ZipFile(path) as package:
            try:
                audit._query_part_kinds(package)
            except check._QueryPartError as exc:
                assert "unrecognised part" not in str(exc), f"{path}: {exc.part}: {exc}"
