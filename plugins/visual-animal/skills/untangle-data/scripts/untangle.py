"""Trace definitions in SpreadsheetML and SQL. Read formulas, bindings, query text,
cell types and header labels. Never execute SQL, connect to a database, start
Excel, inspect pivot records or chart caches, or export cell observations.

Gaps are unresolved_reference, unparsed_construct, dynamic_reference,
external_reference and unreadable_file.
"""
# Deterministic choices where the contract leaves room: store absolute paths,
# show file names in trees and lists, use one-based statement numbers, and use
# exprN for unnamed expressions. Source columns cite their first reading statement
# in scan order. Final SELECT relations and their columns are outputs.
# Keep text runs separate from numeric runs so headers can label numeric blocks.
# An array's declared result rectangle is one block. Ignore links internal to a
# block. Relation nodes carry FROM and filter dependencies, projected fields
# carry expression dependencies. Only a complete projection supplies a star
# schema. A partial INSERT column list does not establish one. Reject a later
# file with a colliding basename rather than merging unrelated definitions.
# Direction limits the printed trees and touching gaps; counts give both sizes.
# In the page, members of a cycle share a column.

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
import difflib
import html
import json
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import sys
from urllib.parse import unquote
import xml.etree.ElementTree as ET
import zipfile


GROUPING = (
    "Adjacent formulas with the same relative (R1C1) pattern form a block, "
    "first down a column, then across a row. Shared formulas use their anchor's "
    "pattern. An array covers its declared range. Contiguous constants of the "
    "same type form vertical input blocks if read or numeric. Unread text is a "
    "label. Table data cells belong to their table column. A range reads every "
    "block, table column or defined range it overlaps."
)
UNRES = "unresolved_reference"
PARSE = "unparsed_construct"
DYNAMIC = "dynamic_reference"
EXTERNAL = "external_reference"
BADFILE = "unreadable_file"


class Problem(ValueError):
    def __init__(self, reason, kind=PARSE):
        super().__init__(reason)
        self.kind = kind


def folded(text):
    return text.casefold()


def file_label(path):
    """Display a saved Windows or POSIX location on either platform."""
    return PureWindowsPath(path).name


class Graph:
    def __init__(self):
        self.nodes = {}
        self.links = set()
        self.gaps = {}
        self.scanned = []

    def node(self, id_, label, kind, file, where, detail=""):
        if id_ not in self.nodes:
            self.nodes[id_] = dict(id=id_, label=label, kind=kind, file=file,
                                   where=where, status="unused", detail=detail)
        return id_

    def link(self, source, reader, via):
        if source != reader:
            self.links.add((source, reader, via))

    def gap(self, file, where, kind, text, reason):
        key = (file, where, kind, str(text)[:200], str(reason))
        self.gaps[key] = dict(zip(("file", "where", "kind", "text", "reason"), key))

    def result(self):
        used = {a for a, _, _ in self.links}
        for id_, n in self.nodes.items():
            if n["kind"] in {"chart", "pivot", "query", "output_column"}:
                n["status"] = "output"
            elif id_ in used:
                n["status"] = "used"
        return dict(version=1, tool="untangle-data", grouping_rule=GROUPING,
                    scanned=self.scanned,
                    nodes=[self.nodes[k] for k in sorted(self.nodes)],
                    links=[{"from": a, "to": b, "via": v}
                           for a, b, v in sorted(self.links)],
                    gaps=[self.gaps[k] for k in sorted(self.gaps)])


# Excel coordinates are represented as inclusive (row, column, row, column).
ROWS, COLS = 1048576, 16384
CELL = r"\$?[A-Za-z]{1,3}\$?[1-9]\d*"
COL = r"\$?[A-Za-z]{1,3}"
ROW = r"\$?[1-9]\d*"
AREA = rf"(?:{CELL}:{CELL}|{COL}:{COL}|{ROW}:{ROW}|{CELL})"
NAME = r"(?:[^\W\d]|\\)[\w.\\]*"
SHEET = rf"(?:'(?:[^']|'')+'|{NAME})"


def colnum(s):
    n = 0
    for c in s.upper():
        n = n * 26 + ord(c) - 64
    return n


def cellname(r, c):
    letters = ""
    while c:
        c, i = divmod(c - 1, 26)
        letters = chr(65 + i) + letters
    return letters + str(r)


def region_name(rect):
    r, c, end, last = rect
    a, b = cellname(r, c), cellname(end, last)
    return a if a == b else a + ":" + b


def checked(r, c, end, last):
    if not (1 <= r <= ROWS and 1 <= end <= ROWS and
            1 <= c <= COLS and 1 <= last <= COLS):
        raise Problem("Address outside the worksheet", UNRES)
    return min(r, end), min(c, last), max(r, end), max(c, last)


def area_pattern(s, origin):
    """Represent each coordinate as an absolute index or an offset."""
    def endpoint(word):
        m = re.fullmatch(r"(\$?)([A-Za-z]{1,3})?(\$?)([1-9]\d*)?", word)
        if not m or not (m[2] or m[4]):
            raise Problem("Invalid cell address", UNRES)
        def axis(value, fixed, base):
            return ("abs", value) if fixed else ("rel", value - base)
        col = axis(colnum(m[2]), m[1], origin[1]) if m[2] else None
        row = (axis(int(m[4]), m[3] or (not m[2] and m[1]), origin[0])
               if m[4] else None)
        return row, col

    words = s.split(":")
    return endpoint(words[0]), endpoint(words[-1])


def materialize(pattern, origin):
    def value(axis, base, default):
        if axis is None:
            return default
        mode, n = axis
        return n if mode == "abs" else base + n

    (r, c), (end, last) = pattern
    return checked(value(r, origin[0], 1), value(c, origin[1], 1),
                   value(end, origin[0], ROWS), value(last, origin[1], COLS))


def rectof(s):
    if not re.fullmatch(AREA, s):
        raise Problem("Invalid worksheet range " + s, UNRES)
    return materialize(area_pattern(s, (1, 1)), (1, 1))


def overlaps(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def sheetname(s):
    return s[1:-1].replace("''", "'") if s.startswith("'") else s


def text_nodes(el):
    if el is None:
        return ""
    return "".join(t.text or "" for t in el.findall(".//{*}t"))


def rid(el):
    return next((v for k, v in el.attrib.items() if k.endswith("}id")), "")


def related_part(base, target):
    path = unquote(target).replace("\\", "/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(base), path)).lstrip("/")


def local(el):
    return el.tag.rsplit("}", 1)[-1]


# Formula lexing is anchored. An unsupported suffix invalidates the expression.
FLEX = re.compile(
    rf'(?P<string>"(?:[^"]|"")*")|'
    rf'(?P<function>{NAME})(?=\s*\()|'
    rf'(?P<structured>(?:{NAME})?\[(?:\[[^\[\]]+\](?:[:,]\[[^\[\]]+\])*|[^\[\]]+)\])|'
    rf'(?P<address>(?:(?P<sheet>{SHEET})!)?(?P<area>{AREA}))(?![\w.!\\])|'
    rf'(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?)|'
    rf'(?P<symbol>(?:(?P<scope>{SHEET})!)?(?P<name>{NAME}))|'
    rf'(?P<operator><=|>=|<>|[-+*/^&=<>%,()])|(?P<space>\s+)'
)


def formula_tokens(text, origin):
    src = text.strip().removeprefix("=")
    plain = re.sub(r'"(?:[^"]|"")*"', '""', src)
    if re.search(r"\[[^\]]+\][^!+\-*/(),]*!", plain):
        raise Problem("Reference to a different workbook", EXTERNAL)
    if re.search(rf"(?:{SHEET}:{SHEET}|'(?:[^']|'')*:(?:[^']|'')*')!", plain):
        raise Problem("Three-dimensional sheet reference")
    if re.search(rf"{SHEET}!(?=\s*(?:$|[,)]))", plain):
        raise Problem("Whole-sheet reference")
    result = []
    i = 0
    while i < len(src):
        m = FLEX.match(src, i)
        if not m:
            raise Problem("Unrecognized formula token at " + src[i:i + 24])
        i = m.end()
        if m["space"]:
            continue
        if m["address"]:
            pat = area_pattern(m["area"], origin)
            materialize(pat, origin)
            sheet = folded(sheetname(m["sheet"])) if m["sheet"] else ""
            result.append(("ref", sheet, pat))
        elif m["structured"]:
            result.append(("table", folded(m[0])))
        elif m["symbol"]:
            scope = folded(sheetname(m["scope"])) if m["scope"] else ""
            result.append(("name", scope, folded(m["name"])))
        elif m["function"]:
            fn = folded(m[0]).split(".")[-1]
            if fn in {"indirect", "offset"}:
                raise Problem("Reference is computed by " + fn.upper(), DYNAMIC)
            result.append(("fn", fn))
        elif m["operator"]:
            result.append(("op", m[0]))
        else:
            result.append(("literal", m[0]))
    validate_formula(result)
    return tuple(result)


def validate_formula(tokens):
    pos = 0

    def at(op):
        return pos < len(tokens) and tokens[pos] == ("op", op)

    def expression():
        nonlocal pos
        while at("+") or at("-"):
            pos += 1
        if pos == len(tokens):
            raise Problem("Missing formula operand")
        token = tokens[pos]
        pos += 1
        if token[0] == "fn":
            if not at("("):
                raise Problem("Missing opening parenthesis")
            pos += 1
            args = []
            if not at(")"):
                while True:
                    start = pos
                    if not at(",") and not at(")"):
                        chain()
                    args.append(tokens[start:pos])
                    if not at(","):
                        break
                    pos += 1
            if token[1] == "index":
                if (not args or len(args[0]) != 1 or
                    args[0][0][0] not in {"ref", "table", "name"} or
                    (len(args) >= 4 and (len(args[3]) != 1 or
                                         args[3][0][0] != "literal"))):
                    raise Problem("INDEX has a computed area", DYNAMIC)
            close()
        elif token == ("op", "("):
            chain()
            close()
        elif token[0] == "op":
            raise Problem("Unexpected formula operator")
        while at("%"):
            pos += 1

    def close():
        nonlocal pos
        if not at(")"):
            raise Problem("Unclosed or unsupported formula argument")
        pos += 1

    def chain():
        nonlocal pos
        expression()
        while (pos < len(tokens) and tokens[pos][0] == "op" and
               tokens[pos][1] in {"+", "-", "/", "*", "^", "&", "=", "<",
                                  ">", "<=", ">=", "<>"}):
            pos += 1
            expression()

    chain()
    if pos != len(tokens):
        raise Problem("Could not finish parsing the formula")


@dataclass
class Cell:
    pos: tuple
    typ: str
    xml: object
    formula: object


@dataclass
class Region:
    rect: tuple
    id: str
    # Unread text blocks have no graph node until a definition reads them.
    pending: tuple = ()


class Book:
    def __init__(self, graph, path, archive):
        self.g = graph
        self.file = str(path)
        self.prefix = path.name + "|"
        self.z = archive
        self.sheets = {}
        self.sheet_order = []
        self.sheet_parts = {}
        self.cells = defaultdict(dict)
        self.regions = defaultdict(list)
        self.tables = {}
        self.table_ranges = defaultdict(list)
        self.names = {}
        self.tasks = []
        self.caches = {}
        self.strings = []
        self.xml_cache = {}
        self.rel_cache = {}

    def gap(self, where, kind, text, reason):
        self.g.gap(self.file, where, kind, text, reason)

    def xml(self, part, where=""):
        if part not in self.xml_cache:
            try:
                root = ET.fromstring(self.z.read(part))
            except (KeyError, OSError, ValueError, RuntimeError, ET.ParseError,
                    zipfile.BadZipFile, EOFError) as e:
                self.gap(where or part, BADFILE, part, e)
                root = None
            self.xml_cache[part] = root
        return self.xml_cache[part]

    def rels(self, base):
        if base in self.rel_cache:
            return self.rel_cache[base]
        part = posixpath.join(posixpath.dirname(base), "_rels",
                              posixpath.basename(base) + ".rels")
        result = {}
        if part in self.z.namelist():
            root = self.xml(part)
            if root is not None:
                for el in root:
                    target = el.get("Target")
                    key = el.get("Id")
                    if not key or not target:
                        self.gap(part, PARSE, key or "", "Incomplete relationship")
                        continue
                    outside = el.get("TargetMode") == "External"
                    result[key] = (el.get("Type", "").rsplit("/", 1)[-1],
                                   target if outside else related_part(base, target),
                                   outside)
        self.rel_cache[base] = result
        return result

    def target(self, part, key, where):
        rel = self.rels(part).get(key)
        if rel is None:
            self.gap(where, UNRES, key, "Missing part relationship in " + part)
        elif rel[2]:
            self.gap(where, EXTERNAL, rel[1], "External part relationship")
        else:
            return rel[1]
        return None

    def parts(self, base, root, element, kind, sheet):
        keys = [rid(el) for el in root.findall(".//{*}" + element) if rid(el)]
        keys.extend(k for k, v in self.rels(base).items() if v[0] == kind)
        for key in dict.fromkeys(keys):
            part = self.target(base, key, sheet)
            if part:
                yield part

    def node(self, suffix, label, kind, where, detail=""):
        return self.g.node(self.prefix + suffix, label, kind, self.file, where, detail)

    def guarded(self, where, text, fn, *args):
        try:
            return fn(*args)
        except (ValueError, KeyError, IndexError, RecursionError, OverflowError) as e:
            self.gap(where, getattr(e, "kind", PARSE), text, str(e))

    def read(self):
        main = "xl/workbook.xml"
        root = self.xml(main)
        if root is None:
            return
        for el in root.findall("./{*}sheets/{*}sheet"):
            sheet = el.get("name", "")
            self.sheet_order.append(sheet)
            if not sheet or folded(sheet) in self.sheets:
                self.gap(main, PARSE, sheet, "Missing or duplicate worksheet name")
                continue
            self.sheets[folded(sheet)] = sheet
            part = self.target(main, rid(el), sheet)
            if part:
                self.sheet_parts[sheet] = part
        for key, (kind, _, _) in self.rels(main).items():
            if kind == "sharedStrings":
                part = self.target(main, key, main)
                ss = self.xml(part) if part else None
                if ss is not None:
                    self.strings = ss.findall("{*}si")
        for el in root.findall("./{*}pivotCaches/{*}pivotCache"):
            self.caches[el.get("cacheId")] = self.target(main, rid(el), main)
        for sheet, part in self.sheet_parts.items():
            xml = self.xml(part, sheet)
            if xml is None:
                continue
            for tp in self.parts(part, xml, "tablePart", "table", sheet):
                self.guarded(sheet, tp, self.table, sheet, tp)
            self.read_cells(sheet, xml)
        for el in root.findall("./{*}definedNames/{*}definedName"):
            self.guarded(main, el.get("name", ""), self.defined, el)
        for sheet in self.sheet_parts:
            self.guarded(sheet, sheet, self.blocks, sheet)
        for sheet, part in self.sheet_parts.items():
            xml = self.xml(part, sheet)
            if xml is None:
                continue
            n = 0
            for drawing in self.parts(part, xml, "drawing", "drawing", sheet):
                dx = self.xml(drawing, sheet)
                if dx is not None:
                    for el in dx.findall(".//{*}chart"):
                        n += 1
                        cp = self.target(drawing, rid(el), sheet)
                        if cp:
                            self.guarded(sheet, cp, self.chart, sheet, cp, n)
            for pp in self.parts(part, xml, "pivotTablePart", "pivotTable", sheet):
                self.guarded(sheet, pp, self.pivot, sheet, pp)
        for task in self.tasks:
            id_, sheet, origin, tokens, via, table, raw = task
            self.resolve_tokens(id_, sheet, origin, tokens, via, table, raw)

    def schedule(self, id_, sheet, pos, raw, via, table=""):
        where = self.g.nodes[id_]["where"]
        tokens = self.guarded(where, raw, formula_tokens, raw, pos)
        if tokens:
            self.tasks.append((id_, sheet, pos, tokens, via, table, raw))
        return tokens

    def table(self, sheet, part):
        xml = self.xml(part, sheet)
        if xml is None:
            return
        name = xml.get("displayName") or xml.attrib["name"]
        key = folded(name)
        if key in self.tables:
            raise Problem("Duplicate table name")
        r, c, end, last = rectof(xml.attrib["ref"])
        cols = xml.findall("./{*}tableColumns/{*}tableColumn")
        if len(cols) != last - c + 1:
            raise Problem("Column count disagrees with table range")
        start = r + int(xml.get("headerRowCount", 1))
        stop = end - int(xml.get("totalsRowCount", 0))
        fields = {}
        self.tables[key] = fields
        for j, col in enumerate(cols, c):
            label = col.get("name")
            if not label or folded(label) in fields:
                self.gap(sheet, PARSE, name, "Missing or duplicate table column")
                continue
            rect = (start, j, stop, j)
            where = sheet + "!" + region_name(rect if start <= stop else (r, j, r, j))
            suffix = name + "[" + label + "]"
            formula = col.find("{*}calculatedColumnFormula")
            raw = (formula.text or "") if formula is not None else ""
            id_ = self.node(suffix, suffix, "table_column", where, raw)
            fields[folded(label)] = id_
            if start <= stop:
                self.regions[sheet].append(Region(rect, id_))
                self.table_ranges[sheet].append((rect, key, id_))
            if formula is not None:
                self.schedule(id_, sheet, (start, j), raw, "table formula", key)

    def read_cells(self, sheet, xml):
        for row in xml.findall("./{*}sheetData/{*}row"):
            for el in row.findall("{*}c"):
                addr = el.get("r", "")
                try:
                    if not re.fullmatch(CELL, addr):
                        raise Problem("Missing or invalid cell coordinate")
                    r, c, _, _ = rectof(addr)
                    typ = el.get("t", "n")
                    f = el.find("{*}f")
                    if f is None and el.find("{*}v") is None and el.find("{*}is") is None:
                        continue
                    self.cells[sheet][r, c] = Cell((r, c), typ, el, f)
                except ValueError as e:
                    self.gap(sheet, PARSE, addr, str(e))

    def defined(self, el):
        name = el.attrib["name"]
        sheet = ""
        if "localSheetId" in el.attrib:
            i = int(el.attrib["localSheetId"])
            if not 0 <= i < len(self.sheet_order):
                raise Problem("Unknown local sheet index")
            sheet = self.sheet_order[i]
        suffix = "name:" + (sheet + "!" if sheet else "") + name
        raw = el.text or ""
        origin = (1, 1)
        tokens = self.guarded(suffix, raw, formula_tokens, raw, origin)
        target = None
        if tokens and len(tokens) == 1 and tokens[0][0] == "ref":
            _, qualifier, pat = tokens[0]
            owner = self.sheets.get(qualifier, "") if qualifier else sheet
            if owner:
                target = owner, materialize(pat, origin)
        where = (target[0] + "!" + region_name(target[1]) if target else
                 (sheet or "workbook") + "!" + name)
        id_ = self.node(suffix, name, "defined_name", where, raw)
        self.names[folded(sheet), folded(name)] = id_
        if target:
            self.regions[target[0]].append(Region(target[1], id_))
        if tokens:
            self.tasks.append((id_, sheet, origin, tokens, "defined name", "", raw))
        elif raw:
            # Parse errors need the same location as the node for trace reporting.
            for key, gap in list(self.g.gaps.items()):
                if gap["file"] == self.file and gap["where"] == suffix:
                    del self.g.gaps[key]
                    self.gap(where, gap["kind"], gap["text"], gap["reason"])

    def header(self, sheet, pos):
        cell = self.cells[sheet].get(pos)
        if cell is None or cell.formula is not None:
            return ""
        if cell.typ == "s":
            try:
                i = int(cell.xml.findtext("{*}v", ""))
                if i < 0:
                    raise IndexError
                return text_nodes(self.strings[i])
            except (ValueError, IndexError):
                self.gap(sheet + "!" + cellname(*pos), UNRES, "shared string",
                         "Header index missing from shared strings")
        if cell.typ == "inlineStr":
            return text_nodes(cell.xml.find("{*}is"))
        if cell.typ == "str":
            return cell.xml.findtext("{*}v", "")
        return ""

    def block(self, sheet, rect, kind, detail="", pending=False):
        loc = sheet + "!" + region_name(rect)
        r, c, end, last = rect
        labelpos = (r, c - 1) if r == end and c < last else (r - 1, c)
        header = self.header(sheet, labelpos)
        label = loc + (" (" + header + ")" if header else "")
        args = (self.prefix + loc, label, kind, self.file, loc, detail)
        if not pending:
            self.g.node(*args)
        self.regions[sheet].append(Region(rect, args[0], args if pending else ()))
        return args[0]

    def blocks(self, sheet):
        cells = self.cells[sheet]
        anchors = {}
        arrays = []
        for pos, cell in cells.items():
            f = cell.formula
            if f is None:
                continue
            typ = f.get("t", "normal")
            if typ == "shared" and f.text:
                anchors[f.get("si")] = (pos, f.text, f.get("ref", ""))
            if typ == "array":
                rect = self.guarded(sheet + "!" + cellname(*pos), f.get("ref", ""),
                                    rectof, f.get("ref", cellname(*pos)))
                if rect and rect[:2] == pos:
                    arrays.append((rect, pos))
                elif rect:
                    self.gap(sheet + "!" + cellname(*pos), PARSE, f.get("ref", ""),
                             "Array anchor disagrees with its range")
        patterns, formulas, constants = {}, {}, {}
        token_cache = {}

        def unpack(cell):
            pos, f = cell.pos, cell.formula
            origin, raw = pos, f.text or ""
            typ = f.get("t", "normal")
            if typ == "shared":
                key = f.get("si")
                if key is None or key not in anchors:
                    raise Problem("Missing shared formula anchor", UNRES)
                origin, raw, ref = anchors[key]
                if ref and not overlaps(rectof(ref), (*pos, *pos)):
                    raise Problem("Follower outside shared formula range", UNRES)
            elif typ not in {"normal", "array"}:
                raise Problem("Unsupported formula type " + typ)
            cache_key = (origin, raw)
            if cache_key not in token_cache:
                token_cache[cache_key] = formula_tokens(raw, origin)
            return token_cache[cache_key], raw

        for pos, cell in sorted(cells.items()):
            point = (*pos, *pos)
            table = next(((t, id_) for rect, t, id_ in self.table_ranges[sheet]
                          if overlaps(rect, point)), None)
            array = next((a for a, _ in arrays if overlaps(a, point)), None)
            if array and pos != array[:2]:
                continue
            if cell.formula is None:
                if not table:
                    typ = "text" if cell.typ in {"inlineStr", "str", "s"} else cell.typ
                    constants[pos] = typ
                continue
            try:
                tokens, raw = unpack(cell)
                problem = None
            except (ValueError, RecursionError) as e:
                tokens, raw, problem = (), cell.formula.text or "", e
            if table or array:
                if table:
                    t, id_ = table
                    via = "table formula"
                else:
                    id_ = self.block(sheet, array, "formula_block", raw)
                    t, via = "", "formula"
                if problem:
                    self.gap(self.g.nodes[id_]["where"], getattr(problem, "kind", PARSE),
                             raw, str(problem))
                else:
                    self.tasks.append((id_, sheet, pos, tokens, via, t, raw))
            else:
                patterns[pos] = tokens if not problem else ("error", raw)
                formulas[pos] = tokens, raw, problem

        def runs(items, horizontal=False, singles=True):
            dr, dc = (0, 1) if horizontal else (1, 0)
            for start in sorted(list(items)):
                if start not in items:
                    continue
                r, c = start
                pattern = items[start]
                if not singles and items.get((r + dr, c + dc)) != pattern:
                    continue
                positions = []
                while items.get((r, c)) == pattern:
                    positions.append((r, c))
                    del items[r, c]
                    r, c = r + dr, c + dc
                yield (*start, *positions[-1]), positions, pattern

        for horizontal in (False, True):
            for rect, positions, _ in runs(patterns, horizontal, horizontal):
                id_ = self.block(sheet, rect, "formula_block", formulas[positions[0]][1])
                for pos in positions:
                    tokens, raw, problem = formulas[pos]
                    if problem:
                        self.gap(self.g.nodes[id_]["where"], getattr(problem, "kind", PARSE),
                                 raw, str(problem))
                    else:
                        self.tasks.append((id_, sheet, pos, tokens, "formula", "", raw))
        for rect, _, typ in runs(constants):
            self.block(sheet, rect, "input_block", pending=typ != "n")

    def range_links(self, id_, owner, rect, via):
        if owner not in self.sheets.values():
            raise Problem("Unknown or unspecified worksheet", UNRES)
        found = False
        for reg in self.regions[owner]:
            if overlaps(rect, reg.rect) and (reg.id != id_ or
                    self.g.nodes.get(id_, {}).get("kind") != "defined_name"):
                if reg.pending:
                    self.g.node(*reg.pending)
                self.g.link(reg.id, id_, via)
                found = True
        if not found:
            raise Problem("No field covers " + owner + "!" + region_name(rect), UNRES)

    def structured(self, raw, table):
        prefix, tail = raw.split("[", 1)
        fields = self.tables.get(prefix or table)
        if fields is None:
            raise Problem("Unknown table or missing row context", UNRES)
        parts = re.findall(r"\[([^\[\]]+)\]", "[" + tail)
        if parts and parts[0] == "#this row":
            parts.pop(0)
        if len(parts) == 1:
            key = parts[0].removeprefix("@")
            if key in fields:
                return [fields[key]]
        if len(parts) == 2 and "]:[" in tail and all(k in fields for k in parts):
            keys = list(fields)
            a, b = sorted(keys.index(k) for k in parts)
            return [fields[k] for k in keys[a:b + 1]]
        raise Problem("Unknown or unsupported structured column selector", UNRES)

    def resolve_tokens(self, id_, sheet, pos, tokens, via, table, raw):
        for tok in tokens:
            try:
                if tok[0] == "ref":
                    owner = self.sheets.get(tok[1]) if tok[1] else sheet
                    self.range_links(id_, owner, materialize(tok[2], pos), via)
                elif tok[0] == "table":
                    for source in self.structured(tok[1], table):
                        self.g.link(source, id_, via)
                elif tok[0] == "name":
                    scope, name = tok[1:]
                    if name in {"true", "false"} and not scope:
                        continue
                    source = self.names.get((scope or folded(sheet), name))
                    if source is None and not scope:
                        source = self.names.get(("", name))
                    if source:
                        self.g.link(source, id_, via)
                    elif not scope and name in self.tables:
                        for source in self.tables[name].values():
                            self.g.link(source, id_, via)
                    else:
                        raise Problem("Unknown name " + name, UNRES)
            except ValueError as e:
                self.gap(self.g.nodes[id_]["where"], getattr(e, "kind", PARSE),
                         raw, str(e))

    def chart(self, sheet, part, n):
        root = self.xml(part, sheet)
        if root is None:
            return
        title = text_nodes(root.find(".//{*}chart/{*}title")).strip() or f"Chart {n}"
        suffix = "chart:" + sheet + "/" + title
        if self.prefix + suffix in self.g.nodes:
            raise Problem("Duplicate chart title on worksheet")
        id_ = self.node(suffix, title, "chart", sheet + "!" + title)
        for ser in root.findall(".//{*}ser"):
            for section in ser:
                tag = local(section)
                if tag not in {"cat", "val", "tx", "xVal", "yVal", "bubbleSize"}:
                    continue
                via = "chart category" if tag in {"cat", "xVal"} else "chart series"
                for f in section.findall(".//{*}f"):
                    self.schedule(id_, sheet, (1, 1), f.text or "", via)

    def pivot(self, sheet, part):
        root = self.xml(part, sheet)
        if root is None:
            return
        name = root.attrib["name"]
        where = sheet + "!" + name
        id_ = self.node("pivot:" + name, name, "pivot", where)
        cache = self.caches.get(root.get("cacheId"))
        if not cache:
            cache = next(self.parts(part, root, "pivotCacheDefinition",
                                    "pivotCacheDefinition", sheet), None)
        if not cache:
            self.gap(where, UNRES, name, "Missing pivot cache definition")
            return
        definition = self.xml(cache, where)
        if definition is None:
            return
        src = definition.find(".//{*}worksheetSource")
        if src is None:
            self.gap(where, PARSE, name, "Cache has no worksheet source")
        elif rid(src):
            self.gap(where, EXTERNAL, rid(src), "External pivot worksheet source")
        elif src.get("name"):
            self.schedule(id_, src.get("sheet", sheet), (1, 1), src.get("name"),
                          "pivot source")
        elif src.get("sheet") and src.get("ref"):
            q = "'" + src.get("sheet").replace("'", "''") + "'!"
            self.schedule(id_, sheet, (1, 1), q + src.get("ref"), "pivot source")
        else:
            self.gap(where, UNRES, name, "Incomplete pivot worksheet source")


# SQL lexer and recursive reader. Quoted identifiers remain distinguishable
# from keywords. Punctuation inside a literal or comment never ends a statement.
SQL_LEX = re.compile(
    r"(?P<space>\s+)|(?P<comment>--[^\r\n]*|/\*[\s\S]*?(?:\*/|\Z))|"
    r"""(?P<quote>'(?:''|[^'])*(?:'|\Z)|"(?:""|[^"])*(?:"|\Z)|"""
    r"`(?:``|[^`])*(?:`|\Z)|\[(?:\]\]|[^\]])*(?:\]|\Z))|"
    r"(?P<num>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)|"
    r"(?P<word>[^\W\d][\w$]*)|(?P<op><>|!=|<=|>=|\|\||.)"
)
RESERVED = set("""
select distinct all from where join on left right full outer inner cross group
by having as with recursive union intersect except order limit offset fetch
case when then else end and or not is null in like between true false
create table view insert into exec execute pivot unpivot lateral apply using
over window qualify top natural asc desc exists
""".split())


def statements(source):
    tokens = []
    for m in SQL_LEX.finditer(source):
        t = m[0]
        if m.lastgroup == "space":
            continue
        if m.lastgroup == "comment":
            if t.startswith("/*") and not t.endswith("*/"):
                tokens.append("/*unclosed")
            continue
        if t == ";":
            if tokens:
                yield tokens
                tokens = []
        else:
            tokens.append(t)
    if tokens:
        yield tokens


def identifier(t):
    if re.fullmatch(r"[^\W\d][\w$]*", t) and folded(t) not in RESERVED:
        return t
    if len(t) >= 2 and t[0] in '["`':
        close = "]" if t[0] == "[" else t[0]
        if re.fullmatch(re.escape(t[0]) + "(?:" + re.escape(close * 2) +
                        "|[^" + re.escape(close) + "])*" + re.escape(close), t):
            return t[1:-1].replace(close * 2, close)
    return None


class Cursor:
    def __init__(self, tokens):
        self.ts = tokens
        self.i = 0

    def peek(self):
        return self.ts[self.i] if self.i < len(self.ts) else ""

    def word(self):
        return folded(self.peek())

    def take(self, word):
        if self.word() == word:
            self.i += 1
            return True
        return False

    def need(self, word):
        if not self.take(word):
            raise Problem("Expected " + word + ", found " + (self.peek() or "end"))

    def name(self):
        name = identifier(self.peek())
        if name is None:
            raise Problem("Expected an identifier, found " + (self.peek() or "end"))
        self.i += 1
        return name

    def names(self):
        result = [self.name()]
        while self.take("."):
            result.append(self.name())
        return result

    def columns(self):
        if not self.take("("):
            return []
        names = [self.name()]
        while self.take(","):
            names.append(self.name())
        self.need(")")
        return names

    def segment(self, stops):
        start = self.i
        depth = 0
        while self.peek():
            t = self.word()
            if not depth and (t in stops or t == ")"):
                break
            depth += (t == "(") - (t == ")")
            self.i += 1
        if depth:
            raise Problem("Unclosed parenthesis in SQL")
        if self.i == start:
            raise Problem("Missing SQL expression")
        return self.ts[start:self.i]

    def finish(self):
        if self.peek():
            raise Problem("Unsupported SQL near " + self.peek())


class SqlExpression(Cursor):
    """Consume a scalar expression completely before committing any reads."""
    binary = {"+", "-", "*", "/", "%", "||", "=", "<", ">", "<=", ">=",
              "!=", "<>", "and", "or", "like", "between"}

    def __init__(self, tokens):
        super().__init__(tokens)
        self.refs = []

    def expr(self):
        self.atom()
        while self.peek():
            if self.word() in self.binary:
                self.i += 1
                self.atom()
            elif self.take("is"):
                self.take("not")
                if self.word() not in {"null", "true", "false"}:
                    raise Problem("Unsupported IS predicate")
                self.i += 1
            elif self.take("in"):
                self.need("(")
                self.expr()
                while self.take(","):
                    self.expr()
                self.need(")")
            else:
                break

    def atom(self):
        if self.word() in {"+", "-", "not"}:
            self.i += 1
            self.atom()
        elif self.take("("):
            self.expr()
            self.need(")")
        elif self.take("case"):
            if self.word() != "when":
                self.expr()
            self.need("when")
            while True:
                self.expr()
                self.need("then")
                self.expr()
                if not self.take("when"):
                    break
            if self.take("else"):
                self.expr()
            self.need("end")
        elif (self.word() in {"null", "false", "true"} or
              re.fullmatch(r"'(?:[^']|'')*'", self.peek()) or
              re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", self.peek())):
            self.i += 1
        else:
            parts = self.names()
            if not self.take("("):
                self.refs.append(tuple(parts))
                return
            if self.take("*"):
                if folded(parts[-1]) != "count":
                    raise Problem("Unsupported function with a star argument")
                self.refs.append(("*rows*",))
            elif self.word() != ")":
                self.take("distinct")
                self.expr()
                while self.take(","):
                    self.expr()
            self.need(")")

    def read(self):
        self.expr()
        self.finish()
        return self.refs


JOINS = {"join", "inner", "left", "right", "full", "cross"}
CLAUSES = {"from", "where", "group", "having", "union", "order", "limit",
           "except", "intersect", "qualify", "fetch", "offset", "window"}


@dataclass
class Select:
    ctes: list = field(default_factory=list)
    items: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    filters: list = field(default_factory=list)


def alias(c, fallback=None):
    if c.take("as"):
        return c.name()
    if identifier(c.peek()) is not None:
        return c.name()
    return fallback


def query(c):
    ast = Select()
    if c.take("with"):
        while True:
            name, cols = c.name(), c.columns()
            c.need("as")
            c.need("(")
            inner = query(c)
            c.need(")")
            ast.ctes.append((name, cols, inner))
            if not c.take(","):
                break
    c.need("select")
    if not c.take("distinct"):
        c.take("all")
    while True:
        ast.items.append(c.segment(CLAUSES | {","}))
        if not c.take(","):
            break
    if c.take("from"):
        while True:
            if c.take("("):
                sub = query(c)
                c.need(")")
                name = alias(c)
                if name is None:
                    raise Problem("A derived table needs an alias", UNRES)
                ast.sources.append((name, sub, name))
            else:
                parts = c.names()
                name = ".".join(parts)
                ast.sources.append((name, None, alias(c, parts[-1])))
            if c.take("on"):
                ast.filters.append(c.segment(CLAUSES | JOINS | {","}))
            if c.take(","):
                continue
            if c.word() not in JOINS:
                break
            if c.word() != "join":
                c.i += 1
                c.take("outer")
            c.need("join")
    if c.take("where"):
        ast.filters.append(c.segment(CLAUSES))
    if c.take("group"):
        c.need("by")
        while True:
            ast.filters.append(c.segment(CLAUSES | {","}))
            if not c.take(","):
                break
    if c.take("having"):
        ast.filters.append(c.segment(CLAUSES))
    if c.word() == "union":
        raise Problem("UNION branches are not traced")
    if c.peek() and c.peek() != ")":
        raise Problem("Unsupported query clause " + c.peek())
    return ast


@dataclass
class Statement:
    file: str
    n: int
    mode: str
    target: str
    cols: list
    ast: Select

    @property
    def loc(self):
        return f"statement {self.n}"

    @property
    def prefix(self):
        return f"sql:{Path(self.file).name}#{self.n}/"


@dataclass
class Relation:
    id: str
    name: str
    kind: str
    file: str
    where: str
    columns: dict = field(default_factory=dict)
    complete: bool = False


def parsed_statement(file, n, ts):
    words = [folded(t) for t in ts]
    if words[0] in {"exec", "execute", "sp_executesql", "prepare"} or "sp_executesql" in words:
        raise Problem("Dynamically executed SQL", DYNAMIC)
    if any(w in {"pivot", "unpivot", "apply", "lateral"} for w in words):
        raise Problem("Unsupported relation operator")
    c = Cursor(ts)
    mode, target, cols = "final", "", []
    if c.take("create"):
        if c.word() not in {"view", "table"}:
            raise Problem("Unsupported CREATE statement")
        mode = c.word()
        c.i += 1
        target = ".".join(c.names())
        cols = c.columns()
        c.need("as")
    elif c.take("insert"):
        c.need("into")
        mode, target = "insert", ".".join(c.names())
        cols = c.columns()
    ast = query(c)
    c.finish()
    return Statement(file, n, mode, target, cols, ast)


def projection(ts, index):
    """Split an alias only at the end. Validate the remaining expression."""
    expr = ts
    name = None
    if len(ts) >= 2 and folded(ts[-2]) == "as":
        name = identifier(ts[-1])
        if name is None:
            raise Problem("Invalid SELECT alias")
        expr = ts[:-2]
    elif len(ts) > 1 and identifier(ts[-1]) is not None and ts[-2] != ".":
        prev = ts[-2]
        if (identifier(prev) is not None or prev in {")", "*"} or
            folded(prev) in {"end", "null", "true", "false"} or
            prev.startswith("'") or prev[:1].isdigit()):
            # a * b is an expression; the star here is not an alias boundary.
            if prev != "*":
                name, expr = identifier(ts[-1]), ts[:-1]
    if expr == ["*"]:
        return name, expr, (), ""
    if len(expr) >= 3 and expr[-2:] == [".", "*"]:
        p = Cursor(expr[:-2])
        qualifier = ".".join(p.names())
        p.finish()
        return name, expr, (), qualifier
    if name is None:
        p = Cursor(expr)
        try:
            parts = p.names()
            p.finish()
            name = parts[-1]
        except Problem:
            name = f"expr{index}"
    return name, expr, None, None


class SqlSet:
    def __init__(self, graph):
        self.g = graph
        self.stmts = []
        self.defs = {}
        self.global_rels = {}
        self.first_reads = {}
        self.active = set()
        self.done = set()

    def add(self, file, source):
        # Without a dialect-specific procedure delimiter, the remainder may
        # still belong to a body. Resume after a standalone batch delimiter.
        n = 0
        in_body = False
        for ts in statements(source):
            if in_body:
                if not ts or folded(ts[0]) != "go":
                    continue
                ts = ts[1:]
                in_body = False
                if not ts:
                    continue
            n += 1
            text = " ".join(ts)
            if re.match(r"(?i)^(?:create(?:\s+or\s+(?:alter|replace))?|alter)\s+"
                        r"(?:procedure|proc|function)\b", text):
                in_body = True
                self.g.gap(file, f"statement {n}", PARSE, text,
                           "Stored program body is not traced")
                continue
            try:
                st = parsed_statement(file, n, ts)
                self.stmts.append(st)
                if st.mode in {"view", "table"}:
                    key = folded(st.target)
                    if key in self.defs:
                        self.g.gap(file, st.loc, UNRES, st.target,
                                   "Multiple definitions for a stored relation")
                        self.stmts.pop()
                    else:
                        self.defs[key] = st
            except (Problem, RecursionError) as e:
                self.g.gap(file, f"statement {n}", getattr(e, "kind", PARSE), text, e)
                # Preserve a failed definition as an incomplete schema. Later
                # readers must not silently promote its fields to source data.
                c = Cursor(ts)
                if c.take("create") and (c.take("view") or c.take("table")):
                    try:
                        name = ".".join(c.names())
                        self.global_relation(name, file, f"statement {n}", "view")
                    except Problem:
                        pass

    def global_relation(self, name, file, where, kind):
        key = folded(name)
        if key not in self.global_rels:
            id_ = self.g.node("sql:" + key, name, kind, file, where)
            self.global_rels[key] = Relation(id_, name, kind, file, where)
        return self.global_rels[key]

    def local_relation(self, st, name, kind):
        id_ = st.prefix + folded(name)
        if id_ in self.g.nodes:
            raise Problem("Scopes collide at " + id_, UNRES)
        where = st.loc + " / " + name
        label = f"{Path(st.file).name} query {st.n}" if kind == "query" else name
        self.g.node(id_, label, kind, st.file, where)
        return Relation(id_, name, kind, st.file, where)

    def column(self, rel, name, st, detail=""):
        key = folded(name)
        where = f"{st.loc} / {rel.name}.{name}"
        if key not in rel.columns:
            kind = {"view": "view_column", "source_table": "source_column",
                    "cte": "cte_column", "subquery": "subquery_column",
                    "query": "output_column"}[rel.kind]
            base = self.g.nodes[rel.id]["label"]
            label = base + (": " if rel.kind == "query" else ".") + name
            id_ = self.g.node(rel.id + "." + key, label, kind, st.file, where, detail)
            rel.columns[key] = (name, id_)
        id_ = rel.columns[key][1]
        if rel.kind == "source_table":
            # A forward view reference can build later statements first.
            position = (Path(st.file), st.n)
            if id_ not in self.first_reads or position < self.first_reads[id_]:
                self.first_reads[id_] = position
                self.g.nodes[id_].update(file=st.file, where=where)
        return id_

    def lookup(self, name, scope, st):
        key = folded(name)
        if key in scope:
            return scope[key]
        if key in self.defs:
            self.build(self.defs[key])
        return self.global_relation(name, st.file, st.loc, "source_table")

    def build(self, st):
        key = (st.file, st.n)
        if key in self.done:
            return
        if key in self.active:
            raise Problem("Cyclic SQL definition " + st.target, UNRES)
        self.active.add(key)
        try:
            if st.target:
                rel = self.global_relation(st.target, st.file, st.loc, "view")
            else:
                rel = self.local_relation(st, "output", "query")
            cols = st.cols
            if st.mode == "insert" and not cols:
                if not rel.complete:
                    raise Problem("INSERT target column order is unknown", UNRES)
                cols = [name for name, _ in rel.columns.values()]
            self.select(st, st.ast, rel, {}, cols, st.mode == "insert")
        except (Problem, RecursionError) as e:
            self.g.gap(st.file, st.loc, getattr(e, "kind", PARSE), st.target, e)
        finally:
            self.active.remove(key)
            self.done.add(key)

    def finish(self):
        for st in self.defs.values():
            self.global_relation(st.target, st.file, st.loc, "view")
        for st in self.stmts:
            if st.mode == "insert":
                self.global_relation(st.target, st.file, st.loc, "view")
        for st in self.defs.values():
            self.build(st)
        # Register named INSERT destinations before reading any final query.
        for st in self.stmts:
            if st.mode == "insert":
                rel = self.global_rels[folded(st.target)]
                for col in st.cols:
                    self.column(rel, col, st=st)
        for st in self.stmts:
            self.build(st)

    @staticmethod
    def bound(bindings, prefix):
        k = folded(prefix)
        return [r for a, name, r in bindings if k in {a, name}]

    def resolve(self, ref, bindings, st):
        if ref == ("*rows*",):
            return [r.id for _, _, r in bindings]
        name = ref[-1]
        key = folded(name)
        if len(ref) > 1:
            candidates = self.bound(bindings, ".".join(ref[:-1]))
        else:
            candidates = [r for _, _, r in bindings if key in r.columns or not r.complete]
        if len(candidates) != 1:
            raise Problem("Unknown or ambiguous column " + ".".join(ref), UNRES)
        rel = candidates[0]
        if rel.kind == "source_table":
            return [self.column(rel, name, st)]
        if key in rel.columns:
            return [rel.columns[key][1]]
        raise Problem("Unknown projected column " + ".".join(ref), UNRES)

    def dependencies(self, st, dest, ts, bindings, via):
        where = st.loc + " / " + self.g.nodes[dest]["label"]
        # For a definition's own file use its canonical node location.
        node = self.g.nodes[dest]
        if node["file"] == st.file and node["where"].split(" / ")[0] == st.loc:
            where = node["where"]
        text = " ".join(ts)
        try:
            refs = SqlExpression(ts).read()
        except (Problem, RecursionError) as e:
            self.g.gap(st.file, where, getattr(e, "kind", PARSE), text, e)
            return
        for ref in refs:
            try:
                for source in self.resolve(ref, bindings, st):
                    self.g.link(source, dest, via)
            except Problem as e:
                self.g.gap(st.file, where, e.kind, text, e)

    def select(self, st, ast, rel, inherited, target_names, inserting=False):
        scope = inherited.copy()
        bindings = []
        for name, names, inner in ast.ctes:
            child = self.local_relation(st, name, "cte")
            self.select(st, inner, child, scope, names)
            scope[folded(name)] = child
        for name, inner, a in ast.sources:
            if inner:
                source = self.local_relation(st, a, "subquery")
                self.select(st, inner, source, scope, [])
            else:
                source = self.lookup(name, scope, st)
            full = folded(name) if folded(a) == folded(name.split(".")[-1]) else folded(a)
            bindings.append((folded(a), full, source))
            self.g.link(source.id, rel.id, "from/join")
        for expr in ast.filters:
            self.dependencies(st, rel.id, expr, bindings, "where/join/group by")

        items = []
        complete = True
        for i, ts in enumerate(ast.items, 1):
            try:
                name, expr, _, star = projection(ts, i)
                if star is None:
                    items.append((name, expr, None))
                else:
                    matches = self.bound(bindings, star) if star else [r for _, _, r in bindings]
                    if (name or not matches or (star and len(matches) != 1) or
                            any(not r.complete for r in matches)):
                        raise Problem("Cannot expand star without a complete schema", UNRES)
                    for r in matches:
                        items.extend((n, expr, id_) for n, id_ in r.columns.values())
            except Problem as e:
                complete = False
                self.g.gap(st.file, rel.where, e.kind, " ".join(ts), e)
        if target_names and (not complete or len(target_names) != len(items)):
            raise Problem("Cannot match target and SELECT columns by position", UNRES)
        seen = set()
        via = "create/insert" if inserting else "select expression"
        for i, (name, expr, source) in enumerate(items):
            col = target_names[i] if target_names else name
            if folded(col) in seen:
                complete = False
                self.g.gap(st.file, rel.where, UNRES, col, "Duplicate projected column")
                continue
            seen.add(folded(col))
            dest = self.column(rel, col, st, " ".join(expr))
            if source:
                self.g.link(source, dest, via)
            else:
                self.dependencies(st, dest, expr, bindings, via)
        if not inserting:
            rel.complete = complete


def files_at(path, g):
    supported = {".xlsx", ".xlsm", ".sql"}
    if not path.exists():
        raise Problem("Path does not exist")
    if path.is_file():
        if path.suffix.lower() not in supported or path.name.startswith("~$"):
            raise Problem("Unsupported input file")
        return [path]
    if not path.is_dir():
        raise Problem("Unsupported input path")

    def onerror(e):
        g.gap(str(e.filename), "", BADFILE, e.filename, e)

    return sorted(Path(base) / name for base, _, names in os.walk(path, onerror=onerror)
                  for name in names if not name.startswith("~$") and
                  Path(name).suffix.lower() in supported)


def scan(path):
    g = Graph()
    sql = SqlSet(g)
    seen = set()
    read = 0
    for p in files_at(path.resolve(), g):
        file = str(p)
        sql_file = p.suffix.lower() == ".sql"
        rec = dict(path=file, kind="sql" if sql_file else "xlsx", status="failed", note="")
        g.scanned.append(rec)
        try:
            if p.name in seen:
                raise Problem("Basename collides with another file's graph ids", UNRES)
            if sql_file:
                raw = p.read_bytes()
                codec = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                sql.add(file, raw.decode(codec))
            else:
                with zipfile.ZipFile(p) as z:
                    Book(g, p, z).read()
            seen.add(p.name)
            rec["status"] = "read"
            read += 1
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, EOFError) as e:
            rec["note"] = str(e)
            g.gap(file, "", getattr(e, "kind", BADFILE), p.name, str(e))
    if not read:
        for gap in g.gaps.values():
            print(gap_line(gap))
        raise Problem("No supported file could be read")
    sql.finish()
    return g.result()


def neighbors(data):
    up, down = defaultdict(set), defaultdict(set)
    for edge in data["links"]:
        a, b = edge["from"], edge["to"]
        up[b].add(a)
        down[a].add(b)
    return up, down


def tree(nodes, adj, start):
    seen, lines = set(), []
    stack = [(start, 0)]
    while stack:
        key, depth = stack.pop()
        n = nodes[key]
        line = ("  " * depth + f'{n["label"]} [{n["kind"]}] '
                f'{file_label(n["file"])} | {n["where"]}')
        if key in seen:
            lines.append(line + " (see above)")
            continue
        seen.add(key)
        lines.append(line)
        stack.extend((child, depth + 1) for child in sorted(adj[key], reverse=True))
    return seen - {start}, lines


def matches(nodes, name):
    if name in nodes:
        return [name]
    q = folded(name)
    def find(pred):
        return sorted(k for k, n in nodes.items() if pred(n))
    result = find(lambda n: folded(n["label"]) == q)
    if result:
        return result
    m = re.fullmatch(rf"({SHEET})!({CELL})", name)
    if m:
        owner, rect = folded(sheetname(m[1])), rectof(m[2])
        def contains(n):
            if n["kind"] not in {"table_column", "formula_block", "input_block"}:
                return False
            sheet, _, ref = n["where"].rpartition("!")
            return folded(sheet) == owner and overlaps(rect, rectof(ref))
        return find(contains)
    def sqlcol(n):
        return n["id"].startswith("sql:") and n["kind"].endswith("_column")
    if "." in q:
        return find(lambda n: sqlcol(n) and (
            folded(n["id"][4:]).endswith("." + q) or
            folded(n["id"].split("/")[-1]) == q))
    return find(lambda n: sqlcol(n) and folded(n["id"].rsplit(".", 1)[-1]) == q)


def choose(data, name, command):
    nodes = {n["id"]: n for n in data["nodes"]}
    result = matches(nodes, name)
    if len(result) == 1:
        return result[0], 0
    if result:
        print(*result, sep="\n")
        print(f"UNTANGLE {command}: ambiguous field={name} candidates={len(result)}")
        return None, 4
    labels = sorted({n["label"] for n in nodes.values()})
    suggestions = sorted(labels, key=lambda s: (
        -difflib.SequenceMatcher(None, folded(name), folded(s)).ratio(), s))[:5]
    if suggestions:
        print("Closest names:", ", ".join(suggestions))
    print(f"UNTANGLE {command}: not found field={name}")
    return None, 3


def gap_line(g):
    return " | ".join((g["kind"], file_label(g["file"]), g["where"],
                       g["text"], g["reason"]))


def trace(data, id_, direction):
    nodes = {n["id"]: n for n in data["nodes"]}
    up, down = neighbors(data)
    ancestors, above = tree(nodes, up, id_)
    descendants, below = tree(nodes, down, id_)
    label = nodes[id_]["label"]
    touched = {id_}
    if direction != "down":
        print(f"Upstream (what {label} is built from, back to the sources)", *above, sep="\n")
        touched.update(ancestors)
    if direction != "up":
        print(f"Downstream (what reads {label}: what breaks if it is renamed or removed)",
              *below, sep="\n")
        touched.update(descendants)
    locations = defaultdict(set)
    for k in touched:
        n = nodes[k]
        where = n["where"]
        locations[n["file"]].update(("", where, where.split(" / ")[0],
                                     where.rpartition("!")[0]))
    gaps = [g for g in data["gaps"] if g["where"] in locations[g["file"]]]
    print("Gaps that touch this trace:")
    print("\n".join(map(gap_line, gaps)) or "none")
    print("Gaps elsewhere in the scan:", len(data["gaps"]) - len(gaps))
    print(f"UNTANGLE trace: field={id_} up={len(ancestors)} down={len(descendants)} gaps={len(gaps)}")


def ranks(data):
    """Longest distances on the component DAG, including isolated cycles."""
    up, down = neighbors(data)
    order, visited = [], set()
    for n in data["nodes"]:
        stack = [(n["id"], False)]
        while stack:
            k, returning = stack.pop()
            if returning:
                order.append(k)
            elif k not in visited:
                visited.add(k)
                stack.append((k, True))
                stack.extend((v, False) for v in down[k] if v not in visited)
    component = {}
    for k in reversed(order):
        if k in component:
            continue
        stack = [k]
        while stack:
            v = stack.pop()
            if v not in component:
                component[v] = k
                stack.extend(up[v])
    edges, indegree, level = defaultdict(set), Counter(), Counter()
    for e in data["links"]:
        a, b = component[e["from"]], component[e["to"]]
        if a != b and b not in edges[a]:
            edges[a].add(b)
            indegree[b] += 1
    todo = deque(k for k in set(component.values()) if not indegree[k])
    while todo:
        k = todo.popleft()
        for b in edges[k]:
            level[b] = max(level[b], level[k] + 1)
            indegree[b] -= 1
            if not indegree[b]:
                todo.append(b)
    return {k: level[c] for k, c in component.items()}


PATH_JS = """function lineagePath(data, id) {
  function walk(reverse) {
    const adj = new Map();
    for (const e of data.links) {
      const a = reverse ? e.to : e.from, b = reverse ? e.from : e.to;
      if (!adj.has(a)) adj.set(a, []);
      adj.get(a).push(b);
    }
    const seen = new Set([id]), stack = [id];
    while (stack.length) {
      for (const b of adj.get(stack.pop()) || []) {
        if (!seen.has(b)) { seen.add(b); stack.push(b); }
      }
    }
    seen.delete(id);
    return Array.from(seen).sort();
  }
  return {up: walk(true), down: walk(false)};
}"""

# The initializer is the body's load handler. The two script elements thus
# contain only the machine-readable payload and the independently runnable path.
PAGE_INIT = """
const byId = id => document.getElementById(id);
const data = JSON.parse(byId('lineage-data').textContent);
const nodes = new Map(data.nodes.map(n => [n.id,n]));
const buttons = new Map(Array.from(document.querySelectorAll('button[data-id]'),
                                    b => [b.dataset.id,b]));
const svg = byId('wires'), graph = byId('graph'), search = byId('search');
const lines = [], parents = new Map(), children = new Map();
function add(map,a,b) {
  if (!map.has(a)) map.set(a,new Set());
  map.get(a).add(b);
}
for (const e of data.links) {
  add(parents,e.to,e.from); add(children,e.from,e.to);
  const line = byId('prototype').cloneNode(false);
  line.removeAttribute('id'); svg.appendChild(line); lines.push(line);
}
function draw() {
  const origin = graph.getBoundingClientRect();
  const box = new Map(Array.from(buttons, ([k,b]) => [k,b.getBoundingClientRect()]));
  data.links.forEach((e,i) => {
    const a = box.get(e.from), b = box.get(e.to), line = lines[i];
    line.setAttribute('x1',a.right-origin.left);
    line.setAttribute('x2',b.left-origin.left);
    line.setAttribute('y1',a.top+a.height/2-origin.top);
    line.setAttribute('y2',b.top+b.height/2-origin.top);
  });
}
function treeText(map,id) {
  const stack = [[id,0]], seen = new Set(), out = [];
  while (stack.length) {
    const [k,d] = stack.pop(), n = nodes.get(k);
    const file = n.file.split('/').pop().split('\\\\').pop();
    out.push('  '.repeat(d)+n.label+' ['+n.kind+'] '+file+' | '+n.where+
             (seen.has(k) ? ' (see above)' : ''));
    if (seen.has(k)) continue;
    seen.add(k);
    for (const child of [...(map.get(k)||[])].sort().reverse()) stack.push([child,d+1]);
  }
  return out.join('\\n');
}
function choose(id,scroll) {
  const n = nodes.get(id);
  if (!n) return;
  const path = lineagePath(data,id), lit = new Set([id,...path.up,...path.down]);
  for (const [k,b] of buttons) {
    b.classList.toggle('fade',!lit.has(k)); b.setAttribute('aria-pressed',String(k===id));
  }
  data.links.forEach((e,i) => lines[i].setAttribute('class',
    lit.has(e.from) && lit.has(e.to) ? 'lit' : 'fade'));
  byId('tree').textContent = 'Upstream (what '+n.label+' is built from, back to the sources)\\n'+
    treeText(parents,id)+'\\n\\nDownstream (what reads '+n.label+
    ': what breaks if it is renamed or removed)\\n'+treeText(children,id);
  if (scroll) buttons.get(id).scrollIntoView({block:'nearest',inline:'center'});
}
for (const [id,b] of buttons) b.onclick = () => choose(id,false);
function find() {
  const q = search.value.trim().toLowerCase();
  if (!q) return;
  const match = data.nodes.find(n => [n.id,n.label].some(s => s.toLowerCase()===q)) ||
                data.nodes.find(n => [n.id,n.label].some(s => s.toLowerCase().includes(q)));
  byId('message').textContent = match ? '' : 'No matching field';
  if (match) choose(match.id,true);
}
search.oninput = find;
draw(); window.addEventListener('resize',draw);
if (window.ResizeObserver) new ResizeObserver(draw).observe(graph);
choose(document.body.dataset.focus,false);
"""

CSS = """
:root{color-scheme:light dark;--paper:#fff;--ink:#182c32;--wire:#80969e;--accent:#086c72}
@media(prefers-color-scheme:dark){:root{--paper:#172429;--ink:#eef5f4;--wire:#91a4ae;--accent:#66d5cb}}
*{box-sizing:border-box}body{margin:1rem auto;padding:0 1rem;max-width:90rem;
background:var(--paper);color:var(--ink);font:1rem/1.4 system-ui,sans-serif;overflow-wrap:anywhere}
input{padding:.55rem;max-width:100%}.scroll{overflow:auto;max-height:72vh;border:1px solid var(--wire)}
#graph{position:relative;display:flex;align-items:flex-start;gap:4rem;padding:1rem;width:max-content;min-width:100%}
.col{width:15rem;z-index:1;pointer-events:none}.col h3{font-size:.85rem;margin:1rem 0 .3rem}
button{display:block;width:100%;margin:.4rem 0;padding:.6rem;text-align:left;border:1px solid var(--wire);
background:var(--paper);color:var(--ink);border-radius:.3rem;pointer-events:auto;cursor:pointer}
button small{display:block}button[aria-pressed=true]{outline:3px solid var(--accent)}
.fade{opacity:.22}#wires{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
line{stroke:var(--wire);stroke-width:1.3}line.lit{stroke:var(--accent);stroke-width:2}
#prototype{display:none}pre{white-space:pre-wrap;overflow-wrap:anywhere}li{margin:.3rem 0}
"""


def page(data, focus):
    esc = html.escape
    levels = ranks(data)
    groups = defaultdict(lambda: defaultdict(list))
    for n in data["nodes"]:
        sheet = "" if n["id"].startswith("sql:") else n["where"].rpartition("!")[0]
        groups[levels[n["id"]]][n["file"], sheet].append(n)
    columns = []
    marks = dict(output="◆", used="●", unused="○")
    for i, groups_at_level in sorted(groups.items()):
        boxes = [f'<section class="col" aria-label="Distance {i}">']
        for (file, sheet), ns in sorted(groups_at_level.items()):
            title = file_label(file) + (" | " + sheet if sheet else "")
            boxes.append(f'<h3 title="{esc(file)}">{esc(title)}</h3>')
            for n in ns:
                status = n["status"]
                boxes.append(f'<button data-id="{esc(n["id"])}" aria-pressed="false" '
                             f'title="{esc(n["where"])}">{esc(n["label"])}<small>'
                             f'{marks[status]} {status} | {esc(n["kind"])}</small></button>')
        columns.append("".join(boxes) + "</section>")
    payload = json.dumps({k: data[k] for k in ("nodes", "links")}, ensure_ascii=True)
    payload = payload.replace("</", "<\\/").replace("<!", "\\u003c!")
    def list_html(items):
        return "<ul>" + "".join("<li>" + esc(s) + "</li>" for s in items) + "</ul>"
    gaps = list_html(map(gap_line, data["gaps"])) if data["gaps"] else "<p>No gaps found</p>"
    scanned = list_html(file_label(r["path"]) + " | " + r["status"] +
                        (" | " + r["note"] if r["note"] else "") for r in data["scanned"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Field lineage</title><style>{CSS}</style></head>
<body data-focus="{esc(focus or '')}" onload="{esc(PAGE_INIT)}"><main><h1>Field lineage</h1>
<p><label>Find a field <input id="search" type="search" placeholder="Name or id"></label>
<span id="message" role="status"></span></p>
<div class="scroll" tabindex="0" aria-label="Scrollable lineage graph"><div id="graph">
<svg id="wires" aria-hidden="true"><line id="prototype"></line></svg>{''.join(columns)}</div></div>
<h2>Selected path</h2><pre id="tree">Choose a field to see its path.</pre>
<h2>Gaps</h2>{gaps}<h2>How cells are grouped</h2><p>{esc(data["grouping_rule"])}</p>
<h2>Files scanned</h2>{scanned}</main>
<script type="application/json" id="lineage-data">{payload}</script>
<script id="lineage-path">{PATH_JS}</script></body></html>"""


def summary(data):
    for r in data["scanned"]:
        print(r["status"], r["path"], r["note"])
    print("Nodes by kind:")
    for k, n in sorted(Counter(n["kind"] for n in data["nodes"]).items()):
        print(f"  {k}: {n}")
    nodes = data["nodes"]
    unused = [n for n in nodes if n["status"] == "unused"]
    def formulas(n):
        return n["kind"] == "formula_block" or (n["kind"] == "table_column" and n["detail"])
    for heading, group in (
        ("Outputs", [n for n in nodes if n["status"] == "output"]),
        ("Sources and inputs nothing reads", [n for n in unused if not formulas(n)]),
        ("Formulas nothing reads (often the figures a reader looks at)",
         [n for n in unused if formulas(n)]),
    ):
        print(heading + ":")
        print("\n".join("  " + n["id"] for n in group) or "  none")
    if any(n["kind"] in {"view", "view_column"} for n in unused):
        print("A reader outside the scanned set may use these stored fields or relations.")
    print("Gaps:")
    print("\n".join(map(gap_line, data["gaps"])) or "none")
    return len(unused)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="cmd", required=True)
    s = cmds.add_parser("scan")
    s.add_argument("path", type=Path)
    s.add_argument("--out", type=Path, required=True)
    t = cmds.add_parser("trace")
    t.add_argument("path", type=Path)
    t.add_argument("--field", required=True)
    t.add_argument("--direction", choices=("up", "down", "both"), default="both")
    p = cmds.add_parser("page")
    p.add_argument("path", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--focus")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "scan":
            data = scan(args.path)
            out = (args.out / "lineage.json").resolve()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            unused = summary(data)
            print(f'UNTANGLE scan: nodes={len(data["nodes"])} links={len(data["links"])} '
                  f'unused={unused} gaps={len(data["gaps"])} out={out}')
            return 0
        data = json.loads(args.path.read_text(encoding="utf-8"))
        if data["version"] != 1 or data["tool"] != "untangle-data":
            raise Problem("Unsupported lineage document")
        focus = None
        name = args.field if args.cmd == "trace" else args.focus
        if name is not None:
            focus, code = choose(data, name, args.cmd)
            if code:
                return code
        if args.cmd == "trace":
            trace(data, focus, args.direction)
        else:
            out = args.out.resolve()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(page(data, focus), encoding="utf-8")
            print(f'UNTANGLE page: nodes={len(data["nodes"])} links={len(data["links"])} '
                  f'focus={focus or "none"} out={out}')
        return 0
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"UNTANGLE {args.cmd}: error {' '.join(str(e).splitlines())}")
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
