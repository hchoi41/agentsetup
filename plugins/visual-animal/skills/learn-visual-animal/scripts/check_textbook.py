#!/usr/bin/env python3
"""Check a Markdown "textbook outline" against the addressable-unit form.

Usage: python check_textbook.py <file.md> [--json] [--html <page.html>]

Exit codes: 0 no check failed (warnings allowed), 1 a check failed,
2 the file cannot be read or has no chapters.
For html-contents-sticky, match the last compound selector by tag, class
and id, ignoring pseudo-classes.
Standard library only; Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

MAX_SHOWN = 10
CHECKS = ["parts", "numbering", "no-only-child", "contents", "split-by",
          "glossary", "index"]
WARNINGS = ["concept-first"]
# English and Korean section names are equivalent; values are canonical keys.
SPECIAL = {"contents": "contents", "목차": "contents",
           "glossary": "glossary", "용어집": "glossary",
           "index": "index", "색인": "index"}
SPECIAL_AREAS = {"contents", "glossary", "index"}
SPLIT_RE = re.compile(r"(?:Split by:|나누는 기준:)\s*\S")
GLOSSARY_HEADERS = (["term", "meaning", "defined at"], ["용어", "뜻", "정의된 곳"])
CONTENTS_TAIL = ({"Glossary", "용어집"}, {"Index", "색인"})
KIND_NAMES = {1: "lower-case letter (a)", 2: "digit (1)",
              3: "upper-case letter (A)", 4: "lower-case roman (i)"}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
NUMBERED_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.+)$")
LABEL_ITEM_RE = re.compile(r"^(\s*)[-*+]\s+\(([A-Za-z0-9]+)\)\s*(.*)$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


# ---------------------------------------------------------------- labels
def to_roman(n: int) -> str:
    vals = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"),
            (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"),
            (5, "v"), (4, "iv"), (1, "i")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def to_letters(n: int) -> str:
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


def expected_label(depth: int, n: int) -> str:
    if depth == 1:
        return to_letters(n)
    if depth == 2:
        return str(n)
    if depth == 3:
        return to_letters(n).upper()
    return to_roman(n)


def label_matches_kind(depth: int, label: str) -> bool:
    if depth == 1:
        return bool(re.fullmatch(r"[a-z]+", label))
    if depth == 2:
        return bool(re.fullmatch(r"\d+", label))
    if depth == 3:
        return bool(re.fullmatch(r"[A-Z]+", label))
    if depth == 4:
        return bool(re.fullmatch(r"[ivxlcdm]+", label))
    return False


# ---------------------------------------------------------------- model
@dataclass
class Unit:
    kind: str            # chapter | section | subsection | item
    level: int           # heading level 1..3, or list depth 1..4 for items
    number: str          # heading number text, or label for items
    title: str
    line: int
    address: str = ""
    parent: "Unit | None" = None
    children: list = field(default_factory=list)
    own_text: list = field(default_factory=list)  # (line, text) before first child

    def has_children(self) -> bool:
        return bool(self.children)


@dataclass
class Doc:
    chapters: list = field(default_factory=list)
    units: list = field(default_factory=list)
    special: dict = field(default_factory=dict)        # name -> list[(line, raw)]
    special_line: dict = field(default_factory=dict)
    chapter_lines: list = field(default_factory=list)  # raw lines in chapters
    problems_numbering: list = field(default_factory=list)


def strip_fences(lines: list[str]) -> list[tuple[int, str]]:
    out, fence = [], None
    for i, raw in enumerate(lines, 1):
        m = FENCE_RE.match(raw)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append((i, raw.expandtabs(4).rstrip("\n").rstrip("\r")))
    return out


def parse(text: str) -> Doc:
    doc = Doc()
    lines = strip_fences(text.splitlines())
    area = None              # None | "chapter" | special name
    current: Unit | None = None     # current heading unit
    stack: list[tuple[int, Unit]] = []   # (indent, item) for list nesting
    last_chapter = last_section = None

    def add_numbering(msg):
        doc.problems_numbering.append(msg)

    for ln, raw in lines:
        hm = HEADING_RE.match(raw)
        if hm:
            hashes, htext = len(hm.group(1)), hm.group(2).strip()
            stack = []
            if hashes == 1:
                area, current = None, None
                continue
            if hashes == 2 and htext.casefold() in SPECIAL:
                area, current = SPECIAL[htext.casefold()], None
                doc.special.setdefault(area, [])
                doc.special_line.setdefault(area, ln)
                continue
            if area in SPECIAL_AREAS and hashes > 2:
                doc.special[area].append((ln, raw))
                continue
            if hashes > 4:
                if area == "chapter":
                    doc.chapter_lines.append((ln, raw))
                    if current is not None and not current.children:
                        current.own_text.append((ln, raw))
                continue
            nm = NUMBERED_RE.match(htext)
            if not nm:
                add_numbering(f"line {ln}: heading '{htext}' has no number")
                if hashes == 2:
                    area, current = "chapter", None
                continue
            number, title = nm.group(1), nm.group(2).strip()
            level = hashes - 1
            kind = {1: "chapter", 2: "section", 3: "subsection"}[level]
            unit = Unit(kind, level, number, title, ln, address=number)
            parent = {1: None, 2: last_chapter, 3: last_section}[level]
            if level > 1 and parent is None:
                add_numbering(f"line {ln}: {kind} {number} has no enclosing "
                              f"{'chapter' if level == 2 else 'section'}")
                if level == 3 and last_chapter is not None:
                    parent = last_chapter
            area = "chapter"
            if level == 1:
                doc.chapters.append(unit)
                last_chapter, last_section = unit, None
            elif level == 2:
                last_section = unit
            if parent is not None:
                unit.parent = parent
                parent.children.append(unit)
            doc.units.append(unit)
            doc.chapter_lines.append((ln, raw))
            current = unit
            continue

        if area in SPECIAL_AREAS:
            doc.special[area].append((ln, raw))
            continue
        if area != "chapter":
            continue
        doc.chapter_lines.append((ln, raw))
        if current is None:
            continue
        im = LABEL_ITEM_RE.match(raw)
        if im:
            indent, label, body = len(im.group(1)), im.group(2), im.group(3).strip()
            while stack and stack[-1][0] > indent:
                stack.pop()
            if stack and stack[-1][0] == indent:
                stack.pop()
            depth = len(stack) + 1
            parent = stack[-1][1] if stack else current
            item = Unit("item", depth, label, body, ln)
            item.own_text.append((ln, body))
            item.parent = parent
            parent.children.append(item)
            prefix = parent.address
            item.address = f"{prefix}({label})"
            doc.units.append(item)
            stack.append((indent, item))
            continue
        if not raw.strip():
            continue
        if not current.children and not stack:
            current.own_text.append((ln, raw))
    return doc


# ---------------------------------------------------------------- checks
def check_parts(doc: Doc) -> list[str]:
    p = []
    for name in ("Contents", "Glossary", "Index"):
        if name.casefold() not in doc.special:
            p.append(f"missing '## {name}' section")
    if not doc.chapters:
        p.append("no chapter found")
    return p


def check_numbering(doc: Doc) -> list[str]:
    p = list(doc.problems_numbering)
    # chapters
    for i, ch in enumerate(doc.chapters, 1):
        if ch.number != str(i):
            p.append(f"line {ch.line}: chapter '{ch.number}' should be '{i}'")
    for unit in doc.units:
        heading_kids = [c for c in unit.children if c.kind != "item"]
        item_kids = [c for c in unit.children if c.kind == "item"]
        for i, c in enumerate(heading_kids, 1):
            want = f"{unit.number}.{i}"
            parts = c.number.split(".")
            if len(parts) != c.level:
                p.append(f"line {c.line}: {c.kind} '{c.number}' should have "
                         f"{c.level} number parts (expected '{want}')")
            elif c.number != want:
                p.append(f"line {c.line}: {c.kind} '{c.number}' should be '{want}'")
        for i, c in enumerate(item_kids, 1):
            if c.level > 4:
                p.append(f"line {c.line}: {c.address} is nested deeper than 4 list levels")
                continue
            if not label_matches_kind(c.level, c.number):
                p.append(f"line {c.line}: {c.address} at list depth {c.level} "
                         f"needs a {KIND_NAMES[c.level]} label")
                continue
            want = expected_label(c.level, i)
            if c.number != want:
                p.append(f"line {c.line}: {c.address} should be labelled ({want})")
    # heading-level children of a chapter that are subsections (skipped level)
    for unit in doc.units:
        if unit.kind == "chapter":
            for c in unit.children:
                if c.kind == "subsection":
                    p.append(f"line {c.line}: subsection {c.number} sits directly under chapter")
    return p


def check_only_child(doc: Doc) -> list[str]:
    p = []
    if len(doc.chapters) == 1:
        p.append("the file has a single chapter")
    for u in doc.units:
        if len(u.children) == 1:
            p.append(f"line {u.line}: {u.address} has exactly one child "
                     f"({u.children[0].address})")
    return p


def list_entries(rows: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """Return (line, depth, text) for bullet lines, depth from relative indent."""
    out, stack = [], []
    for ln, raw in rows:
        m = BULLET_RE.match(raw)
        if not m:
            continue
        indent = len(m.group(1))
        while stack and stack[-1] > indent:
            stack.pop()
        if not stack or stack[-1] < indent:
            stack.append(indent)
        out.append((ln, len(stack), m.group(2).strip()))
    return out


def check_contents(doc: Doc) -> list[str]:
    if "contents" not in doc.special:
        return []  # absence is reported by 'parts'
    expected = []
    for u in doc.units:
        if u.kind != "item":
            expected.append((u.level, f"{u.number} {u.title}"))
    n_units = len(expected)
    expected += [(1, "Glossary"), (1, "Index")]
    actual = list_entries(doc.special["contents"])
    p = []
    for i in range(max(len(expected), len(actual))):
        if i >= len(actual):
            d, t = expected[i]
            p.append(f"Contents is missing '{t}' (depth {d})")
            continue
        ln, ad, at = actual[i]
        if i >= len(expected):
            p.append(f"line {ln}: extra Contents entry '{at}'")
            continue
        d, t = expected[i]
        ok = (at in CONTENTS_TAIL[i - n_units]) if i >= n_units else (at == t)
        if not ok:
            p.append(f"line {ln}: Contents has '{at}', expected '{t}'")
        elif ad != d:
            p.append(f"line {ln}: Contents entry '{at}' is at depth {ad}, expected {d}")
    return p


def check_split_by(doc: Doc) -> list[str]:
    p = []
    for u in doc.units:
        if u.kind == "item" or not u.has_children():
            continue
        text = " ".join(t for _, t in u.own_text)
        if not SPLIT_RE.search(text):
            p.append(f"line {u.line}: {u.address} has children but no 'Split by: <axis>' "
                     "(or '나누는 기준:') before its first child")
    return p


def split_row(raw: str) -> list[str]:
    s = raw.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_glossary(doc: Doc):
    rows = [(ln, r) for ln, r in doc.special.get("glossary", []) if r.strip().startswith("|")]
    return rows


def glossary_terms(doc: Doc) -> list[tuple[int, str, str, str]]:
    rows = parse_glossary(doc)
    out = []
    for ln, r in rows[2:]:
        cells = split_row(r)
        while len(cells) < 3:
            cells.append("")
        out.append((ln, cells[0], cells[1], cells[2]))
    return out


def check_glossary(doc: Doc, addresses: set[str]) -> list[str]:
    if "glossary" not in doc.special:
        return []  # absence is reported by 'parts'
    p = []
    rows = parse_glossary(doc)
    if len(rows) < 2:
        return ["glossary has no table"]
    header = [c.casefold() for c in split_row(rows[0][1])]
    if header not in GLOSSARY_HEADERS:
        p.append(f"line {rows[0][0]}: glossary header must be 'Term | Meaning | Defined at' "
                 "or '용어 | 뜻 | 정의된 곳'")
    if not re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?", rows[1][1].strip()):
        p.append(f"line {rows[1][0]}: glossary separator row is malformed")
    terms = glossary_terms(doc)
    if not terms:
        p.append("glossary has no rows")
    keys = [t[1].casefold() for t in terms]
    for i in range(1, len(terms)):
        if keys[i] < keys[i - 1]:
            p.append(f"line {terms[i][0]}: '{terms[i][1]}' is out of alphabetical order")
    body = "\n".join(r for _, r in doc.chapter_lines).casefold()
    for ln, term, meaning, at in terms:
        if not term:
            p.append(f"line {ln}: empty term")
            continue
        if f"**{term.casefold()}**" not in body:
            p.append(f"line {ln}: term '{term}' is never in bold in the chapters")
        refs = [a.strip() for a in at.split(",") if a.strip()]
        if not refs:
            p.append(f"line {ln}: term '{term}' has no 'Defined at' address")
        for a in refs:
            if a not in addresses:
                p.append(f"line {ln}: term '{term}' Defined at '{a}' does not exist")
    return p


INDEX_SEP_RE = re.compile(r"^(.+?)\s*[—–]\s*(.+)$")
INDEX_HYPHEN_RE = re.compile(r"^(.+)\s-\s(.+)$")


def parse_index(doc: Doc):
    """Entries are the bullet lines under the Index heading. Non-bullet text after
    the last bullet, separated from it by a blank line, is closing text and is not
    checked; any other non-bullet line is a malformed entry."""
    entries, bad = [], []
    rows = doc.special.get("index", [])
    bullet_pos = [i for i, (_, r) in enumerate(rows) if re.match(r"^\s*-\s+", r)]
    last = bullet_pos[-1] if bullet_pos else -1
    for i, (ln, raw) in enumerate(rows):
        if not raw.strip():
            continue
        if i > last and any(not r.strip() for _, r in rows[last + 1:i]):
            break  # closing text after the index: accepted, not checked
        m = re.match(r"^\s*-\s+(.*)$", raw)
        if not m:
            bad.append(f"line {ln}: index line is not '- <entry> — <address>'")
            continue
        rest = m.group(1).strip()
        sm = INDEX_SEP_RE.match(rest) or INDEX_HYPHEN_RE.match(rest)
        if not sm:
            bad.append(f"line {ln}: index line has no dash separator")
            continue
        addrs = [a.strip() for a in sm.group(2).split(",")]
        entries.append((ln, sm.group(1).strip(), addrs))
    return entries, bad


def check_index(doc: Doc, addresses: set[str]) -> list[str]:
    if "index" not in doc.special:
        return []  # absence is reported by 'parts'
    entries, p = parse_index(doc)
    for i in range(1, len(entries)):
        if entries[i][1].casefold() < entries[i - 1][1].casefold():
            p.append(f"line {entries[i][0]}: '{entries[i][1]}' is out of alphabetical order")
    for ln, entry, addrs in entries:
        for a in addrs:
            if not a:
                p.append(f"line {ln}: '{entry}' has an empty address")
            elif a not in addresses:
                p.append(f"line {ln}: '{entry}' points to '{a}', which does not exist")
    names = {e[1].casefold() for e in entries}
    for ln, term, _, _ in glossary_terms(doc):
        if term and term.casefold() not in names:
            p.append(f"glossary term '{term}' (line {ln}) is not an index entry")
    return p


def check_concept_first(doc: Doc) -> list[str]:
    p = []
    for u in doc.units:
        first = next((t.strip() for _, t in u.own_text if t.strip()), "")
        if first.startswith("**"):
            p.append(f"line {u.line}: {u.address} begins with a bold term; state the idea first")
    return p


# ---------------------------------------------------------------- driver
def shape(doc: Doc, terms: int, entries: int) -> dict:
    items = {}
    deepest, deepest_score = "", -1
    for u in doc.units:
        if u.kind == "item":
            items[u.level] = items.get(u.level, 0) + 1
            hl = u
            while hl.kind == "item":
                hl = hl.parent
            score = hl.level + u.level
        else:
            score = u.level
        if score > deepest_score:
            deepest, deepest_score = u.address, score
    return {
        "chapters": len(doc.chapters),
        "sections": sum(1 for u in doc.units if u.kind == "section"),
        "subsections": sum(1 for u in doc.units if u.kind == "subsection"),
        "list_items_by_depth": {str(k): items[k] for k in sorted(items)},
        "glossary_terms": terms,
        "index_entries": entries,
        "deepest_address": deepest,
    }


# ---------------------------------------------------------------- HTML page
HTML_CHECKS = ["html-ids", "html-links", "html-contents", "html-contents-sticky",
               "html-backmatter", "html-address", "html-folded"]
HTML_WARNINGS = ["html-bare"]
DISPLAY_ADDRESS_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)*(?:\([A-Za-z0-9]+\))*")
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
             "meta", "param", "source", "track", "wbr"}
FONT_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}
# The page skeleton every drawing starts from loads this one script for its PNG-export menu.
# It is part of the skeleton, not decoration, so html-bare does not list it.
SKELETON_SCRIPTS = ("html-to-image",)


@dataclass
class Node:
    tag: str
    attrs: dict
    line: int
    ancestors: list          # indexes into PageParser.nodes, outermost first
    text: list = field(default_factory=list)
    address_text: list[str] = field(default_factory=list)


class PageParser(HTMLParser):
    def __init__(self, unit_addresses=()):
        super().__init__(convert_charrefs=True)
        self.nodes: list[Node] = []
        self.stack: list[int] = []
        self.styles: list[tuple[int, str]] = []
        self.unit_addresses = unit_addresses
        self.last_unit: int | None = None

    def handle_starttag(self, tag, attrs):
        self.handle_startendtag(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.append(len(self.nodes) - 1)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, self.getpos()[0], list(self.stack))
        self.nodes.append(node)
        if node.attrs.get("id") in self.unit_addresses:
            self.last_unit = len(self.nodes) - 1

    def handle_endtag(self, tag):
        for pos in range(len(self.stack) - 1, -1, -1):
            if self.nodes[self.stack[pos]].tag == tag:
                del self.stack[pos:]
                return

    def handle_data(self, data):
        if self.stack and self.nodes[self.stack[-1]].tag == "style":
            self.styles.append((self.getpos()[0], data))
        visible = True
        for i in self.stack:
            node = self.nodes[i]
            node.text.append(data)
            if node.tag in ("script", "style", "template") or "hidden" in node.attrs:
                visible = False
        # A nested unit takes over at its start tag. Its parent never resumes
        # collecting address text, even after that nested element closes.
        if visible and self.last_unit in self.stack:
            self.nodes[self.last_unit].address_text.append(data)


def norm(s: str) -> str:
    return " ".join(s.split()).casefold()


def fragment(node: Node) -> str | None:
    href = node.attrs.get("href")
    if node.tag != "a" or href is None or not href.startswith("#"):
        return None
    return unquote(href[1:])


def link_context(page: PageParser, i: int) -> str:
    """Text of the link plus its nearest enclosing table row or list item."""
    node = page.nodes[i]
    texts = ["".join(node.text)]
    for a in reversed(node.ancestors):
        if page.nodes[a].tag in ("tr", "li"):
            texts.append("".join(page.nodes[a].text))
            break
    return norm(" ".join(texts))


CSS_STRING = r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' '''
CSS_COMMENT = re.compile(CSS_STRING + r"|/\*.*?(?:\*/|\Z)", re.X | re.S)
CSS_TOKEN = re.compile(CSS_STRING + r"|\\.|[\[\](){};,>+~]|\s+", re.X | re.S)
CSS_GROUP = re.compile(r"@(?:media|supports|layer|container|scope)\b", re.I)


def strip_css_comment(match):
    token = match[0]
    return " " + "\n" * token.count("\n") if token.startswith("/*") else token


def css_marks(text, marks):
    """Yield delimiters outside strings, attribute selectors and parentheses."""
    depth = 0
    for token in CSS_TOKEN.finditer(text):
        value = token[0]
        if value in ("(", "["):
            depth += 1
        elif value in (")", "]"):
            depth = max(0, depth - 1)
        elif not depth and (value in marks or (" " in marks and value.isspace())):
            yield token


def css_parts(text, marks):
    start = 0
    for token in css_marks(text, marks):
        part = text[start:token.start()].strip()
        if part:
            yield part
        start = token.end()
    part = text[start:].strip()
    if part:
        yield part


def position_rules(styles):
    """Yield position declarations with their selector, line and enclosing media."""
    for first_line, raw in styles:
        css = CSS_COMMENT.sub(strip_css_comment, raw)
        stack = []
        start = 0
        for mark in css_marks(css, "{};"):
            previous, start = start, mark.end()
            if mark[0] == "{":
                head = css[previous:mark.start()]
                offset = previous + len(head) - len(head.lstrip())
                stack.append((head.strip(), first_line + css.count("\n", 0, offset), start))
            elif mark[0] == "}" and stack:
                head, line, body = stack.pop()
                if not head or head.startswith("@") or any(not CSS_GROUP.match(h) for h, _, _ in stack):
                    continue
                media = tuple(h[6:].strip() for h, _, _ in stack if re.match(r"@media\b", h, re.I))
                for part in css_parts(css[body:mark.start()], ";"):
                    key, colon, value = part.partition(":")
                    if colon and key.strip().lower() == "position":
                        value = re.sub(r"!\s*important\s*$", "", value, flags=re.I).strip().lower()
                        if value:
                            for selector in css_parts(head, ","):
                                yield selector, line, media, value


def position_selector_matches(selector: str, node: Node) -> bool:
    compounds = list(css_parts(selector, " >+~"))
    if not compounds:
        return False
    compound = compounds[-1]
    while "(" in compound:
        compound, count = re.subn(r"\([^()]*\)", "", compound)
        if not count:
            return False
    if "::" in compound:
        return False
    compound = re.sub(r":[\w-]+", "", compound)
    parts = re.fullmatch(r"([\w-]+|\*)?((?:[.#][\w-]+)*)", compound)
    if not parts or (parts[1] and parts[1].lower() not in ("*", node.tag)):
        return False
    for prefix, name in re.findall(r"([.#])([\w-]+)", parts[2]):
        if prefix == "#" and node.attrs.get("id") != name:
            return False
        if prefix == "." and name not in node.attrs.get("class", "").split():
            return False
    return True


def screen_media(media) -> bool:
    return all(any(not re.match(r"^(?:only\s+)?print\b", q, re.I) for q in css_parts(condition, ","))
               for condition in media)


def every_screen_width(media) -> bool:
    unconditional = {"all", "only all", "screen", "only screen", "not print"}
    return all(any(" ".join(q.lower().split()) in unconditional for q in css_parts(condition, ","))
               for condition in media)


def check_html_contents_sticky(page: PageParser, blocks: set[int]) -> list[str]:
    if not blocks:
        return []
    rules = list(position_rules(page.styles))
    problems = []
    pinned = {"sticky", "fixed"}
    for block in sorted(blocks):
        contents = page.nodes[block]
        resets = []
        for i in [block, *reversed(contents.ancestors)]:
            node = page.nodes[i]
            matching = [r for r in rules if position_selector_matches(r[0], node)]
            if not any(every_screen_width(media) and value in pinned for _, _, media, value in matching):
                continue
            overrides = []
            for selector, line, media, value in matching:
                if media and screen_media(media) and value not in pinned:
                    condition = " / ".join(f"@media {q}" for q in media)
                    overrides.append(f"line {line}: {condition}: '{selector}' sets position: {value}")
            if not overrides:
                break
            resets.extend(overrides)
        else:
            problems.extend(resets or [f"line {contents.line}: no position: sticky or fixed on the "
                                       "contents block or an ancestor outside width-dependent media"])
    return list(dict.fromkeys(problems))


def check_html(doc: Doc, html_text: str) -> tuple[dict, dict]:
    unit_kinds = {u.address: u.kind for u in doc.units}
    page = PageParser(unit_kinds.keys())
    page.feed(html_text)
    page.close()
    nodes = page.nodes
    ids: dict[str, list[int]] = {}
    for n in nodes:
        if "id" in n.attrs:
            ids.setdefault(n.attrs["id"], []).append(n.line)
    links = [(i, fragment(n)) for i, n in enumerate(nodes) if fragment(n) is not None]

    p_ids = []
    for u in doc.units:
        if u.address not in ids:
            p_ids.append(f"no element has id '{u.address}'")
    for k, lines in ids.items():
        if len(lines) > 1:
            p_ids.append(f"id '{k}' is used {len(lines)} times (lines "
                         f"{', '.join(map(str, lines))})")

    p_links = [f"line {nodes[i].line}: link '#{f}' points to no id"
               for i, f in links if f not in ids]

    p_address = [f"no element with id '{a}' displays its address"
                 for a in unit_kinds if a not in ids]
    for n in nodes:
        addr = n.attrs.get("id")
        if addr in unit_kinds:
            shown = DISPLAY_ADDRESS_RE.findall("".join(n.address_text))
            if addr not in shown:
                p_address.append(f"line {n.line}: element '{addr}' does not show its full address")

    blocks = {i for i, n in enumerate(nodes)
              if n.tag == "nav" or n.attrs.get("id") in ("contents", "목차")}
    contents_links = [(i, f) for i, f in links if blocks & set(nodes[i].ancestors) or i in blocks]
    p_contents = []
    if not blocks:
        p_contents.append("no contents block (<nav>, or id 'contents' / '목차')")
    else:
        in_block = {f for i, f in contents_links}
        for u in doc.units:
            if u.address not in in_block:
                p_contents.append(f"contents block has no link to '{u.address}'")

    # Only the first direct summary of a closed details remains visible.
    summaries = {}
    for i, n in enumerate(nodes):
        if n.tag == "summary" and n.ancestors:
            parent = n.ancestors[-1]
            if nodes[parent].tag == "details":
                summaries.setdefault(parent, i)

    p_folded = []
    for i, addr in contents_links:
        if addr not in unit_kinds:
            continue
        ancestors = nodes[i].ancestors
        folded = any(nodes[a].tag == "details" and "open" not in nodes[a].attrs
                     and summaries.get(a) not in ancestors for a in ancestors)
        if unit_kinds[addr] == "item" and not folded:
            p_folded.append(f"line {nodes[i].line}: contents item link '{addr}' is unfolded")
        elif unit_kinds[addr] != "item" and folded:
            p_folded.append(f"line {nodes[i].line}: contents heading link '{addr}' is folded")

    # Links inside the contents block do not count: its titles would otherwise
    # satisfy any index entry that repeats a heading title.
    back_links = [(i, f) for i, f in links
                  if not (blocks & set(nodes[i].ancestors) or i in blocks)]

    def linked_with(addr: str, text: str) -> bool:
        t = norm(text)
        return any(f == addr and t in link_context(page, i) for i, f in back_links)

    p_back = []
    if "glossary" in doc.special:
        for ln, term, _, at in glossary_terms(doc):
            for a in [x.strip() for x in at.split(",") if x.strip()]:
                if term and not linked_with(a, term):
                    p_back.append(f"glossary '{term}': no link to '#{a}' beside the term")
    for ln, entry, addrs in parse_index(doc)[0]:
        for a in addrs:
            if a and not linked_with(a, entry):
                p_back.append(f"index '{entry}': no link to '#{a}' beside the entry")

    p_bare = []
    for n in nodes:
        src = None
        if n.tag == "script" and n.attrs.get("src"):
            src = n.attrs["src"]
        elif n.tag == "link" and "stylesheet" in n.attrs.get("rel", "").lower().split():
            src = n.attrs.get("href", "")
        if src:
            host = urlsplit(src if not src.startswith("//") else "https:" + src).hostname
            if host and host.lower() not in FONT_HOSTS and not any(s in src for s in SKELETON_SCRIPTS):
                p_bare.append(f"line {n.line}: <{n.tag}> loads from {host}")
        if n.tag == "canvas":
            p_bare.append(f"line {n.line}: <canvas> element")

    return ({"html-ids": p_ids, "html-links": p_links, "html-contents": p_contents,
             "html-contents-sticky": check_html_contents_sticky(page, blocks),
             "html-backmatter": p_back, "html-address": p_address,
             "html-folded": p_folded}, {"html-bare": p_bare})


def run(text: str, html_text: str | None = None) -> dict:
    doc = parse(text)
    addresses = {u.address for u in doc.units}
    results = {
        "parts": check_parts(doc),
        "numbering": check_numbering(doc),
        "no-only-child": check_only_child(doc),
        "contents": check_contents(doc),
        "split-by": check_split_by(doc),
        "glossary": check_glossary(doc, addresses),
        "index": check_index(doc, addresses),
    }
    warns = {"concept-first": check_concept_first(doc)}
    names, wnames = list(CHECKS), list(WARNINGS)
    if html_text is not None:
        h_res, h_warn = check_html(doc, html_text)
        results.update(h_res)
        warns.update(h_warn)
        names += HTML_CHECKS
        wnames += HTML_WARNINGS
    failed = [n for n in names if results[n]]
    return {
        "has_chapters": bool(doc.chapters),
        "shape": shape(doc, len(glossary_terms(doc)) if "glossary" in doc.special else 0,
                       len(parse_index(doc)[0])),
        "checks": [{"name": n, "status": "fail" if results[n] else "pass",
                    "problems": results[n]} for n in names],
        "warnings": [{"name": n, "problems": warns[n]} for n in wnames if warns[n]],
        "failed": failed,
        "result": "fail" if failed else "pass",
    }


def format_text(report: dict) -> str:
    out = []
    s = report["shape"]
    depths = ", ".join(f"d{k}={v}" for k, v in s["list_items_by_depth"].items()) or "none"
    out.append(f"SHAPE: {s['chapters']} chapters, {s['sections']} sections, "
               f"{s['subsections']} subsections, list items {depths}, "
               f"{s['glossary_terms']} glossary terms, {s['index_entries']} index entries, "
               f"deepest {s['deepest_address'] or '-'}")

    def joined(probs):
        shown = "; ".join(probs[:MAX_SHOWN])
        if len(probs) > MAX_SHOWN:
            shown += f"; ... and {len(probs) - MAX_SHOWN} more ({len(probs)} total)"
        return shown

    for c in report["checks"]:
        out.append(f"PASS {c['name']}" if c["status"] == "pass"
                   else f"FAIL {c['name']}: {joined(c['problems'])}")
    for w in report["warnings"]:
        out.append(f"WARN {w['name']}: {joined(w['problems'])}")
    n = len(report["failed"])
    out.append("RESULT: pass" if n == 0 else f"RESULT: fail ({n} checks failed)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Check a textbook-outline Markdown file. English and Korean labels are "
                    "equivalent anywhere: Contents/목차, Glossary/용어집, Index/색인, "
                    "'Split by:'/'나누는 기준:', 'Term | Meaning | Defined at'/"
                    "'용어 | 뜻 | 정의된 곳'.",
        epilog="Alphabetical order (glossary, index) is plain Unicode code-point order "
               "after case-folding, so Korean terms sort by code point and after Latin ones.")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true", help="print a JSON object")
    ap.add_argument("--html", metavar="PAGE",
                    help="also check the HTML page drawn from the outline")
    args = ap.parse_args(argv)
    texts = []
    for path in [args.file] + ([args.html] if args.html else []):
        try:
            with open(path, encoding="utf-8") as fh:
                texts.append(fh.read())
        except (OSError, UnicodeDecodeError) as exc:
            msg = f"cannot read {path}: {exc}"
            if args.json:
                print(json.dumps({"error": msg, "exit_code": 2}, ensure_ascii=False))
            else:
                print(f"ERROR: {msg}")
            return 2
    report = run(texts[0], texts[1] if args.html else None)
    if not report["has_chapters"]:
        code = 2
    else:
        code = 1 if report["failed"] else 0
    report["exit_code"] = code
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if code == 2:
            print(f"ERROR: {args.file} has no chapters")
        print(format_text(report))
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
