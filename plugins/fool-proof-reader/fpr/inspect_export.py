"""Verify all saved workbook cells and freeze/filter the native inspection tables."""
from io import BytesIO
from math import isclose
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .ab import _x
from .io import require


def _sheet(data, layout, shared):
    sheet = ET.fromstring(data)
    expected = layout["values"]
    formulas = layout["formulas"]
    seen = set()
    for cell in sheet.iter(_x("c")):
        addr, kind = cell.get("r"), cell.get("t", "n")
        expr = cell.findtext(_x("f"))
        value = cell.findtext(_x("v"))
        if kind == "inlineStr":
            value = "".join(cell.find(_x("is")).itertext())
        if value is None and expr is None:
            continue
        require(addr not in seen and kind in ("n", "s", "str", "inlineStr"),
                "Unexpected Excel value in " + layout["name"] + " " + addr)
        seen.add(addr)
        if expr is not None:
            require(addr in formulas and formulas[addr][0] == expr, "Unexpected workbook formula at " + addr)
            wanted = formulas[addr][1]
        else:
            require(addr in expected, "Unexpected workbook label at " + addr)
            wanted = expected[addr]
        if kind == "s":
            value = shared[int(value)]
        if kind == "n":
            equal = (type(wanted) in (int, float) and value is not None
                     and isclose(float(value), wanted, rel_tol=0, abs_tol=1e-13))
        else:
            equal = value == wanted
        require(equal, "Inspect saved value in " + layout["name"] + " " + addr)
    require(seen == set(formulas) | set(expected), "A workbook value is missing")
    views = sheet.find(_x("sheetViews"))
    if views is None:
        views = ET.Element(_x("sheetViews"))
        sheet.insert(0, views)
    view = views.find(_x("sheetView"))
    if view is None:
        view = ET.SubElement(views, _x("sheetView"), workbookViewId="0")
    view.set("showGridLines", "0")
    for e in list(view):
        if e.tag in (_x("pane"), _x("selection")):
            view.remove(e)
    n = layout["freeze"]
    first = "A" + str(n + 1)
    view.insert(0, ET.Element(_x("pane"), ySplit=str(n), topLeftCell=first,
                              activePane="bottomLeft", state="frozen"))
    view.insert(1, ET.Element(_x("selection"), pane="bottomLeft", activeCell=first, sqref=first))
    if layout["filter"]:
        where = list(sheet).index(sheet.find(_x("sheetData"))) + 1
        sheet.insert(where, ET.Element(_x("autoFilter"), ref=layout["filter"]))
    return ET.tostring(sheet, encoding="utf-8", xml_declaration=True)


def validated(raw, data, log):
    names = [s["name"] for s in data["sheets"]]
    require([m["name"] for m in log] == names and names[0] == "Decision", "Missing inspection pages")
    require(log[0]["values"]["F6"] == data["sheets"][0]["rows"][0][-1], "Missing decision")
    for i, fields in enumerate(data["checks"], 9):
        require(log[0]["values"]["C" + str(i)] == fields[1], "Missing condition result")
    if data["trial"]:
        trial = data["trial"]
        rows = trial["rows"]
        last = len(rows) + 7
        require(names[1] == "Experiment" and log[1]["formulas"]["H" + str(last)][1] == trial["verdict"],
                "Unexpected initial trial outcome")
        for i, row in enumerate(rows, 6):
            require(log[1]["formulas"]["H" + str(i)][1] == row[-1], "Incorrect initial member outcome")
    if data.get("money"):
        cash = data["money"]
        sheet = log[names.index("Recalculate")]
        for side in ("C", "D"):
            for row, k in ((12, "net"), (13, "unrounded"), (14, "payable"), (15, "gap"), (16, "result")):
                require(sheet["formulas"][side+str(row)][1] == cash[k], "Unexpected amount or result")
    buf = BytesIO()
    with ZipFile(raw) as src, ZipFile(buf, "w", compression=ZIP_DEFLATED) as dst:
        parts = src.namelist()
        require(len(parts) == len(set(parts)) and src.testzip() is None, "Invalid Excel container")
        require(not any("externalLinks" in x or "vbaProject" in x for x in parts), "Unexpected link or macro")
        wb = ET.fromstring(src.read("xl/workbook.xml"))
        require([x.get("name") for x in wb.iter(_x("sheet"))] == names, "Incorrect sheet sequence")
        positions = {"xl/worksheets/sheet" + str(i) + ".xml": m for i, m in enumerate(log, 1)}
        require(set(positions) == {x for x in parts if x.startswith("xl/worksheets/") and x.endswith(".xml")},
                "Unexpected workbook sheets")
        shared = []
        if "xl/sharedStrings.xml" in parts:
            shared = ["".join(e.itertext()) for e in ET.fromstring(src.read("xl/sharedStrings.xml"))]
        for x in src.infolist():
            raw = src.read(x)
            if x.filename.endswith(".rels"):
                require(not any(e.get("TargetMode") == "External" for e in ET.fromstring(raw)), "External target")
            if x.filename in positions:
                page = positions[x.filename]
                require(page["name"] in ("Experiment", "Recalculate") or not page["formulas"], "Unexpected formula sheet")
                raw = _sheet(raw, page, shared)
            dst.writestr(x, raw)
    return buf.getvalue()
