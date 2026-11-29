#!/usr/bin/env python3
"""Check the locks on an HTML quiz page.

Usage: python check_quiz.py <page.html> [--json]

Only <style> elements supply CSS. Match the last compound selector by tag,
class, id and the data-locked attribute, ignoring pseudo-classes.
The model-answer check looks for the opener, response box and script read.

Exit codes: 0 all checks passed, 1 a check failed, 2 the file cannot be read.
Standard library only; Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser

MAX_SHOWN = 10
CSS_STRING = r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' '''
CSS_COMMENT = re.compile(CSS_STRING + r"|/\*.*?(?:\*/|\Z)", re.X | re.S)
CSS_TOKEN = re.compile(CSS_STRING + r"|\\.|[\[\](){};,>+~]|\s+", re.X | re.S)
CSS_GROUP = re.compile(r"@(?:media|supports|layer|container|scope)\b", re.I)
PRINT_TYPE = re.compile(r"^(?:only\s+)?print\b", re.I)
SELECTOR_PART = re.compile(
    r'''([.#])([\w-]+)|\[\s*data-locked\s*(?:=\s*("[^"]*"|'[^']*'|[\w-]+)\s*)?\]''',
    re.I)
NEEDS_READ = re.compile(
    r"""\bdataset\s*\.\s*needs\b|\bgetAttribute\s*\(\s*(['"])data-needs\1\s*\)""")


@dataclass
class Element:
    tag: str
    attrs: dict[str, str]
    line: int


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements: list[Element] = []
        self.styles: list[tuple[int, str]] = []
        self.scripts: list[str] = []
        self.capture = ""

    def handle_startendtag(self, tag, attrs):
        self.elements.append(Element(tag, {k: v or "" for k, v in attrs}, self.getpos()[0]))

    def handle_starttag(self, tag, attrs):
        self.handle_startendtag(tag, attrs)
        if tag in ("style", "script"):
            self.capture = tag

    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = ""

    def handle_data(self, data):
        if self.capture == "style":
            self.styles.append((self.getpos()[0], data))
        elif self.capture == "script":
            self.scripts.append(data)


def strip_comment(match):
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


@dataclass
class Rule:
    selector: str
    line: int
    media: tuple[str, ...]
    declarations: list[tuple[str, str]]


def style_rules(styles):
    for first_line, raw in styles:
        css = CSS_COMMENT.sub(strip_comment, raw)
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
                declarations = []
                for part in css_parts(css[body:mark.start()], ";"):
                    key, colon, value = part.partition(":")
                    value = re.sub(r"!\s*important\s*$", "", value, flags=re.I).strip().lower()
                    if colon and value:
                        declarations.append((key.strip().lower(), value))
                for selector in css_parts(head, ","):
                    yield Rule(selector, line, media, declarations)


def media_targets(media):
    """Identify screen rules and rules inside an explicit print query."""
    screen, printable, explicit_print = True, True, False
    for condition in media:
        queries = list(css_parts(condition.lower(), ","))
        explicit_print |= any(PRINT_TYPE.match(q) for q in queries)
        screen &= any(not PRINT_TYPE.match(q) for q in queries)
        printable &= any(not re.match(r"^(?:only\s+)?screen\b|^not\s+print$", q) for q in queries)
    return screen, printable and explicit_print


def matches(selector: str, element: Element) -> bool:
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
    tag = re.match(r"[\w-]+|\*", compound)
    if tag and tag[0].lower() not in ("*", element.tag):
        return False
    pos = tag.end() if tag else 0
    attrs = element.attrs
    while pos < len(compound):
        part = SELECTOR_PART.match(compound, pos)
        if not part:
            return False
        if part[1] == "#" and part[2] != attrs.get("id"):
            return False
        if part[1] == "." and part[2] not in attrs.get("class", "").split():
            return False
        if part[1] is None:
            value = part[3]
            if value and value[0] in ("'", '"'):
                value = value[1:-1]
            if "data-locked" not in attrs or (value is not None and attrs["data-locked"] != value):
                return False
        pos = part.end()
    return True


def check_locked_marked(page: PageParser) -> list[str]:
    if any("data-locked" in e.attrs for e in page.elements):
        return []
    return ["no element carries data-locked"]


def check_print_lock(rules: list[Rule]) -> list[str]:
    for rule in rules:
        if (media_targets(rule.media)[1] and ("display", "none") in rule.declarations
                and re.search(r"\[\s*data-locked\s*\]", rule.selector, re.I)):
            return []
    return ["no @media print rule sets display: none on a selector containing [data-locked]"]


def named_in_script(element: Element, scripts: list[str]) -> bool:
    names = element.attrs.get("class", "").split()
    if element.attrs.get("id"):
        names.append(element.attrs["id"])
    return any(re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", script)
               for name in names for script in scripts)


def check_print_reveal(page: PageParser, rules: list[Rule]) -> list[str]:
    hidden = [r.selector for r in rules if media_targets(r.media)[0]
              and (("display", "none") in r.declarations or ("visibility", "hidden") in r.declarations)]
    protected = [e for e in page.elements if "data-locked" in e.attrs or
                 (any(matches(s, e) for s in hidden) and named_in_script(e, page.scripts))]
    problems = []
    for rule in rules:
        if not media_targets(rule.media)[1]:
            continue
        for key, value in rule.declarations:
            if (key == "display" and value != "none") or (key, value) == ("visibility", "visible"):
                if any(matches(rule.selector, e) for e in protected):
                    problems.append(f"line {rule.line}: '{rule.selector}' sets {key}: {value} in print")
    return problems


def check_model_needs_response(page: PageParser) -> list[str]:
    models = [e for e in page.elements if e.attrs.get("data-locked") == "model"]
    if not models:
        return []
    boxes = {e.attrs["id"] for e in page.elements if e.attrs.get("id") and
             (e.tag == "textarea" or (e.tag == "input" and e.attrs.get("type", "text").lower() == "text"))}
    targets = {e.attrs["data-unlocks"] for e in page.elements if e.attrs.get("data-unlocks")
               and e.attrs.get("data-needs") in boxes}
    problems = []
    for model in models:
        model_id = model.attrs.get("id")
        if not model_id:
            problems.append(f"line {model.line}: model answer has no id")
        elif model_id not in targets:
            problems.append(f"line {model.line}: model '{model_id}' has no opener naming a text response box")
    if not any(NEEDS_READ.search(script) for script in page.scripts):
        problems.append("no script reads data-needs")
    return problems


def run(text: str) -> dict:
    page = PageParser()
    page.feed(text)
    page.close()
    rules = list(style_rules(page.styles))
    results = {
        "locked-marked": check_locked_marked(page),
        "print-lock": check_print_lock(rules),
        "print-reveal": check_print_reveal(page, rules),
        "model-needs-response": check_model_needs_response(page),
    }
    failed = [name for name, problems in results.items() if problems]
    return {
        "checks": [{"name": name, "status": "fail" if problems else "pass", "problems": problems}
                   for name, problems in results.items()],
        "failed": failed,
        "result": "fail" if failed else "pass",
    }


def format_text(report: dict) -> str:
    out = []
    for check in report["checks"]:
        problems = check["problems"]
        if problems:
            shown = "; ".join(problems[:MAX_SHOWN])
            if len(problems) > MAX_SHOWN:
                shown += f"; ... and {len(problems) - MAX_SHOWN} more ({len(problems)} total)"
            out.append(f"FAIL {check['name']}: {shown}")
        else:
            out.append(f"PASS {check['name']}")
    n = len(report["failed"])
    out.append("RESULT: pass" if n == 0 else f"RESULT: fail ({n} checks failed)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check the locks on an HTML quiz page.")
    ap.add_argument("file", metavar="page.html")
    ap.add_argument("--json", action="store_true", help="print a JSON object")
    args = ap.parse_args(argv)
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"cannot read {args.file}: {exc}"
        print(json.dumps({"error": msg, "exit_code": 2}, ensure_ascii=False)
              if args.json else f"ERROR: {msg}")
        return 2
    report = run(text)
    code = 1 if report["failed"] else 0
    report["exit_code"] = code
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else format_text(report))
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
