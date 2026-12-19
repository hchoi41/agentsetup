"""Validate paired observations and assemble a grouped, editable workbook."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tempfile
from decimal import Decimal
from importlib.resources import files
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from .io import dump, json_only, require, valid_keys, visible
from .workbook_check import precision_fix, verify_export

HEADER = 8
INDEX_HEADER = 6
RESERVED = {"unknown", "n/a"}
REQUIRED = ("id", "groups", "metric", "kind", "unit", "definition",
            "a", "b", "source_a", "source_b", "basis")


def _text(s, label):
    require(visible(s) and s == s.strip(),
            f"{label} needs text without outer spaces")
    require(not re.search(r"[\x00-\x1f\ud800-\udfff\ufffe\uffff]", s),
            f"{label} contains a control character or invalid Unicode")
    require(len(s.encode("utf-16-le")) // 2 <= 32767, f"{label} exceeds one Excel cell")
    return s


def _key(s):
    return " ".join(s.casefold().split())


def _value(v, kind, label):
    if v is None or v in ("Unknown", "N/A"):
        return "Unknown" if v is None else v
    if kind == "text":
        _text(v, label)
        require(_key(v) not in RESERVED, f"{label} uses a reserved marker. Use Unknown or N/A")
        return v
    require(type(v) in (int, float), f"{label} needs a number, null or N/A")
    dec = Decimal(str(v))
    # normalize() would round long integer tokens to the current Decimal context first.
    significant = "".join(map(str, dec.as_tuple().digits)).rstrip("0")
    top = 304 if kind == "rate" else 306  # two opposite signs, then x100 for pp
    require(len(significant) <= 15 and (dec.is_zero() or -307 <= dec.adjusted() <= top),
            f"{label} exceeds Excel precision. Rescale the unit or use text for an identifier")
    return v


def prepare(packet):
    """Validate the union first. Coalesce paths in order of first appearance."""
    json_only(packet)
    valid_keys(packet, ("a", "b", "question", "scope", "metrics"), ("coverage",))
    meta = {k: _text(packet[k], k) for k in packet if k != "metrics"}
    require(_key(meta["a"]) != _key(meta["b"]), "Distinguish A and B by name, date or version")
    require(type(packet["metrics"]) is list and packet["metrics"], "Supply at least one metric")
    tree, ids, leaves, spellings = {}, set(), set(), {}
    for i, m in enumerate(packet["metrics"], 1):
        valid_keys(m, REQUIRED, ("note",))
        for k in m.keys() - {"groups", "a", "b"}:
            _text(m[k], f"metric {i} / {k}")
        mid = m["id"]
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", mid), f"Use a stable ID for metric {i}")
        require(_key(mid) not in ids, f"Duplicate metric ID {mid}")
        ids.add(_key(mid))
        path = m["groups"]
        require(type(path) is list and 1 <= len(path) <= 5, f"{mid} needs 1 to 5 consecutive groups")
        for s in path:
            _text(s, f"{mid} group")
        keys = tuple(map(_key, path))
        require(all(x != y for x, y in zip(keys, keys[1:])), f"{mid} repeats an adjacent group")
        leaf = (keys, _key(m["metric"]))
        require(leaf not in leaves, f"{mid} repeats a metric on the same path. Qualify its definition")
        leaves.add(leaf)
        require(m["kind"] in ("number", "rate", "text"), f"{mid} has an unsupported kind")
        require(m["basis"] in ("Aligned", "Review"), f"{mid} needs Aligned or Review")
        values = {k: _value(m[k], m["kind"], f"{mid} / {k}") for k in ("a", "b")}
        if m["basis"] == "Aligned" and all(type(v) in (float, int) for v in values.values()):
            gap = Decimal(str(values["b"])) - Decimal(str(values["a"]))
            require(gap.is_zero() or abs(gap) >= Decimal("2.2250738585072014e-308"),
                    f"{mid} gap is too small for Excel. Rescale both values to a common unit")
        for side in ("a", "b"):
            require(_key(m["source_" + side]) not in RESERVED | {"-", "none", "?"},
                    f"{mid} needs a source or specific evidence gap for side {side}")
        if "N/A" in values.values() or m["basis"] == "Review":
            require("note" in m, f"{mid} needs a note explaining N/A or the basis mismatch")
        node = tree
        for depth, name in enumerate(path, 1):
            prefix = keys[:depth]
            require(spellings.setdefault(prefix, name) == name,
                    f"{mid} has inconsistent spelling of group {name}")
            node = node.setdefault(name, {})
        node.setdefault(None, []).append({**m, **values})

    rows = []

    def visit(branch, depth):
        for name, child in branch.items():
            if name is None:
                for metric in child:
                    row = {"level": depth, "r": HEADER + len(rows) + 1, "item": metric}
                    scale = precision_fix(metric)
                    if scale is not None:
                        row["scale"] = scale
                    rows.append(row)
            else:
                info = {"group": name, "level": depth, "r": HEADER + len(rows) + 1}
                rows.append(info)
                visit(child, depth + 1)
                info["end"] = HEADER + len(rows)

    visit(tree, 0)
    require(len(rows) + HEADER <= 1048576, "Split at a top-level category to fit Excel's row limit")
    return {**meta, "rows": rows, "header": HEADER, "indexHeader": INDEX_HEADER,
            "count": len(ids), "depth": max(x["level"] for x in rows)}


def runtime():
    base = Path(os.environ.get("FPR_DEPS", Path.home() / ".cache" / "codex-runtimes" /
                               "codex-primary-runtime" / "dependencies")).expanduser().resolve()
    root = base / "node"
    exe = root / "bin" / ("node.exe" if os.name == "nt" else "node")
    require(exe.is_file() and (root / "node_modules" / "@oai" / "artifact-tool").is_dir(),
            "Workbook export needs the Codex workspace runtime. Set FPR_DEPS to its dependencies folder")
    return exe, root


_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
ET.register_namespace("", _NS)
ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")


def _x(tag):
    return "{" + _NS + "}" + tag


def _native(data, spec, index):
    """Add native Excel outline, index navigation and missing view settings after export."""
    sheet = ET.fromstring(data)
    top = spec["indexHeader"] if index else spec["header"]
    props = sheet.find(_x("sheetPr"))
    if props is None:
        props = ET.Element(_x("sheetPr"))
        sheet.insert(0, props)
    if not index:
        outline = props.find(_x("outlinePr"))
        if outline is None:
            outline = ET.SubElement(props, _x("outlinePr"))
        outline.set("summaryBelow", "0")
        outline.set("showOutlineSymbols", "1")
        levels = {r["r"]: r["level"] for r in spec["rows"]}
        sf = sheet.find(_x("sheetFormatPr"))
        if sf is not None:
            sf.set("outlineLevelRow", str(spec["depth"]))
        for row in sheet.find(_x("sheetData")):
            level = levels.get(int(row.get("r")), 0)
            if level:
                row.set("outlineLevel", str(level))

    views = sheet.find(_x("sheetViews"))
    if views is None:
        views = ET.Element(_x("sheetViews"))
        sheet.insert(1 + int(sheet.find(_x("dimension")) is not None), views)
    view = views.find(_x("sheetView"))
    if view is None:
        view = ET.SubElement(views, _x("sheetView"), workbookViewId="0")
    for element in list(view):
        if element.tag in (_x("pane"), _x("selection")):
            view.remove(element)
    view.set("showGridLines", "0")
    col, split = ("C", "2") if index else ("B", "1")
    anchor = f"{col}{top+1}"
    view.insert(0, ET.Element(_x("pane"), xSplit=split, ySplit=str(top), topLeftCell=anchor,
                              state="frozen", activePane="bottomRight"))
    for i, (pane, ref) in enumerate((("topRight", col+"1"), ("bottomLeft", f"A{top+1}"),
                                     ("bottomRight", anchor)), 1):
        view.insert(i, ET.Element(_x("selection"), pane=pane, activeCell=ref, sqref=ref))
    if index:
        after_data = list(sheet).index(sheet.find(_x("sheetData"))) + 1
        sheet.insert(after_data, ET.Element(_x("autoFilter"), ref=f"A{top}:I{top+spec['count']}"))
        links = ET.Element(_x("hyperlinks"))
        for i, row in enumerate((r for r in spec["rows"] if "item" in r), top + 1):
            ET.SubElement(links, _x("hyperlink"), ref=f"A{i}", location=f"'Compare'!A{row['r']}",
                          tooltip="Open the comparison row")
        sheet.insert(after_data + 1, links)
    return ET.tostring(sheet, encoding="utf-8", xml_declaration=True)


def augment(raw, spec):
    buf = io.BytesIO()
    names = {"xl/worksheets/sheet1.xml": False, "xl/worksheets/sheet2.xml": True}
    with ZipFile(raw) as src, ZipFile(buf, "w", compression=ZIP_DEFLATED) as dst:
        require(names.keys() <= set(src.namelist()), "Missing comparison or index sheet")
        for item in src.infolist():
            data = src.read(item)
            if item.filename in names:
                data = _native(data, spec, names[item.filename])
            dst.writestr(item, data)
    return buf.getvalue()


def export(packet, target, previews=None):
    """A new workbook only. Neither the input nor an existing target is modified."""
    spec = prepare(packet)
    dest = Path(target)
    require(dest.suffix.casefold() == ".xlsx", "Choose an .xlsx file")
    require(not dest.exists(), "Output already exists. Choose a new version")
    require(dest.parent.is_dir(), "Create the output directory first")
    preview_root = Path(previews).resolve() if previews is not None else None
    names = ("compare.png", "evidence.png", "index.png", "inspection.txt")
    if preview_root is not None:
        require(not preview_root.exists() or preview_root.is_dir(), "Choose a directory for previews")
        require(not any((preview_root / name).exists() for name in names), "Preview file already exists")
    exe, root = runtime()
    builder = files("fpr").joinpath("ab_xlsx.mjs").read_bytes()
    with tempfile.TemporaryDirectory(prefix="fpr-ab-") as tmp:
        folder = Path(tmp)
        source, raw = folder / "packet.json", folder / "report.xlsx"
        source.write_text(dump(spec), encoding="utf-8")
        cmd = [str(exe), "--input-type=module", "-", str(source), str(raw)]
        staging = folder / "previews"
        if preview_root is not None:
            cmd.append(str(staging))
        # Module resolution is anchored to the bundled runtime, never to input paths.
        proc = subprocess.run(cmd, cwd=root, input=builder, capture_output=True, shell=False)
        if proc.returncode:
            raise ValueError("Workbook export failed. " + proc.stderr.decode("utf-8", "replace")[-1200:])
        result = json.loads(proc.stdout.decode("utf-8").strip().splitlines()[-1])
        binary = augment(raw, spec)
        result["python_check"] = verify_export(binary, spec)
        images = {k:(staging / k).read_bytes() for k in names} if preview_root is not None else {}
    with dest.open("xb") as output:
        output.write(binary)
    if preview_root is not None:
        preview_root.mkdir(parents=True, exist_ok=True)
        for name, payload in images.items():
            with (preview_root / name).open("xb") as output:
                output.write(payload)
    return {"workbook": str(dest), "metrics": spec["count"], "levels": spec["depth"], **result}
