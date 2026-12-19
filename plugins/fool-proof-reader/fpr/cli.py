"""Verify an analysis or build a new paired comparison workbook."""
import argparse
import csv
import sys
import unittest
from collections import Counter
from decimal import Decimal

from pathlib import Path

from .compute import calculate, digest, snapshot
from .example import make_trace
from .io import EXIT, content, dump, parse, raw_resource, require, resource
from .match import compare
from .replay import diagnose
from .review import grade


def demo():
    a, b = (compare(resource("source.csv"), resource(name)) for name in ("report.csv", "control.csv"))
    packet = parse(resource("review.json"))
    review = grade(packet, raw_resource("source.csv"))
    packet["claim"]["reported"] = "121"
    wrong = grade(packet, raw_resource("source.csv"))
    trace = make_trace()
    diag = diagnose(trace)
    rows = [x for x in trace["replays"] if x["step"] == "receipt" and x["attempt"].startswith("seed-")]
    original = trace["steps"][-1]
    varied = [original] + rows
    failed = sum(x["actual"] != x["expected"] for x in varied)
    counts = Counter((x["id"], x["issue"]) for x in a["issues"])
    in_scope = Counter(r["id"] for line in a["alignment"] for r in line["source"]
                       if not r.get("exclude_reason"))
    reported = Counter(r["id"] for line in a["alignment"] for r in line["report"])
    repeats = [i["repeatability"] for i in diag["issues"]]
    tables = [c for result in (a, b) for c in result["counts_and_amounts"].values()]
    def check_r1(t):
        v = t["totals"]
        return t["rows"] == 4 and v is not None and set(v) == {"USD"} and Decimal(v["USD"]) == 120

    def summary(t):
        return f'{t["rows"]} rows, USD ' + (t["totals"] or {}).get("USD", "unknown")

    source_ok = (check_r1(tables[0]) and in_scope == Counter(["A", "B", "C", "D"])
                 and [x["id"] for x in a["excluded"]] == ["E"])
    net = review["verdict"] if source_ok else "HOLD" if tables[0]["totals"] is None else "FAIL"
    ok = (source_ok and all(map(check_r1, tables)) and
          a["verdict"] == "FAIL" and a["totals_agree"] is True and
          reported == Counter(["A", "B", "B", "C"]) and
          counts == {("D", "missing_id"): 1, ("B", "duplicate_report_key"): 1} and
          b["verdict"] == "PASS" and review["verdict"] == "PASS" and
          wrong["verdict"] == "FAIL" and wrong["arithmetic"].get("computed") == "120.00" and
          diag["first_observed_failure"] == "convert" and
          [i["step"] for i in diag["issues"]] == ["convert", "receipt"] and
          all((r["exact"], r["comparable"]) == (12, 12) for r in repeats) and
          0 < failed < len(varied) == 100)
    print("Fool-proof-reader | Synthetic checks")
    print(f'Net value claim   {net}   Source {summary(tables[0])}   R1 requires 4 rows, USD 120')
    print("    ", "Included IDs", sorted(in_scope.elements()))
    print(f'Changed claim     {wrong["verdict"]}   Reported USD 121, Python computed USD '
          + wrong["arithmetic"].get("computed", "unknown"))
    print(f'Row mapping       {a["verdict"]}   Report {summary(tables[1])}')
    for row in a["issues"]:
        print("    ", row["id"], row["issue"], "source lines", row["source_lines"],
              "report lines", row["report_lines"])
    print("    ", "Explicit exclusions", [r["id"] for r in a["excluded"]])
    print(f'Control mapping   {b["verdict"]}   Control {summary(tables[3])}')
    print(f'Order trace       {diag["verdict"]}   First observed failure at {diag["first_observed_failure"]}')
    for item in diag["steps"]:
        print("    ", item["step"], item["local"],
              "with earlier failure" if item["earlier_failure"] else "")
    for item in diag["issues"]:
        rep = item["repeatability"]
        print(f'    {item["step"]}   {rep["exact"]}/{rep["comparable"]} exact reproductions under fixed conditions')
    print(f'    receipt   {failed}/{len(varied)} duplicate lines over seeds 0 to 99')
    if diag["steps"][1]["local"] == "PASS" and any(i["step"] == "receipt" for i in diag["issues"]):
        print("The fee calculation passed for its actual input. Receipt duplication is a separate issue.")
    print("Demo assertions", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(prog="fool-proof-reader", description=__doc__)
    commands = p.add_subparsers(dest="cmd", required=True)
    from . import case_cli
    case_cli.register(commands)
    dec = commands.add_parser("decompose", help="Check a plan and reconcile two structured lists")
    dec.add_argument("plan", help="Proposed checks JSON, @fx or @close")
    dec.add_argument("--budget", type=int, help="How many distinct evidence records may be opened")
    dec.add_argument("--opened", nargs="*", help="IDs actually opened, paired with --cited")
    dec.add_argument("--cited", nargs="*", help="IDs cited to support the complete positive claim")
    dec.add_argument("--inventory", help="Source ID to location JSON or @fx")
    dec.add_argument("--checklist", help="Original user checks JSON or @fx")
    dec.add_argument("--frozen", help="Prior plan_sha256 for a comparison")
    dec.add_argument("--passages", help="Check exact source quotations in a reviewed local list or @close")
    dec.add_argument("--passages-pin", help="Separate SHA-256 of the reviewed passage list")
    rule = commands.add_parser("verify-rule", help="Test one claim against a separate governing register")
    rule.add_argument("case", help="Case JSON or one complete demonstration @fx, @lift, @rebate")
    rule.add_argument("--register", help="Approved rules JSON")
    rule.add_argument("--pin", help="Independently obtained SHA-256 for the approved register")
    rule.add_argument("--source", help="Input CSV snapshot")
    ab = commands.add_parser("ab-compare", help="Compare two subjects across grouped metrics in a new XLSX")
    ab.add_argument("packet", help="JSON file, @orders for the R1 fixture or @age for the age frame")
    ab.add_argument("output", help="New .xlsx path")
    for name, helptext in (("demo", "Run synthetic examples and check the expected verdicts"),
                            ("test", "Run the regression suite"),
                            ("sample-trace", "Print a fresh synthetic replay packet"),
                            ("trace", "Read a saved JSON trace and diagnose steps"),
                            ("grade", "Check one claim against its evidence plan and recalculate"),
                            ("calc", "Recompute one structured claim using an explicit CSV snapshot"),
                            ("fingerprint", "Inspect a snapshot and print its SHA-256 for review"),
                            ("match", "Align labelled rows by ID and compare exact amounts")):
        sub = commands.add_parser(name, help=helptext)
        if name == "test":
            sub.add_argument("--xlsx", action="store_true", help="Also build and inspect temporary Excel workbooks")
        if name in ("trace", "grade", "calc", "fingerprint"):
            sub.add_argument("path")
        if name in ("calc", "grade"):
            sub.add_argument("--source", help="CSV path or sample @orders or @ratio")
            sub.add_argument("--report", help="Optional published CSV, @published or @altered")
        if name == "match":
            sub.add_argument("source")
            sub.add_argument("report")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if a.cmd == "check-export":
            return case_cli.receipt.run(a)
        if a.cmd == "review":
            return case_cli.run(a)
        if a.cmd == "demo":
            return demo()
        if a.cmd == "ab-compare":
            from .ab import export
            samples = {"@orders": "comparison.json", "@age": "age-frame.json"}
            data = resource(samples[a.packet]) if a.packet in samples else content(a.packet)
            result = export(parse(data), a.output)
            print(dump(result, pretty=True))
            return 0
        if a.cmd == "test":
            from . import tests, ab_tests, compute_tests, decision_tests, linked_tests, receipt_tests, inspection_tests, scope_tests, row_tests, explain_tests, money_tests, priority_tests, dependence_tests, support_tests, passage_tests, boundary_tests, count_tests, adverse_tests, pair_tests
            loader = unittest.defaultTestLoader
            suite = loader.loadTestsFromModule(tests)
            suite.addTests(loader.loadTestsFromModule(compute_tests))
            suite.addTests(loader.loadTestsFromModule(decision_tests))
            suite.addTests(loader.loadTestsFromModule(linked_tests))
            suite.addTests(loader.loadTestsFromModule(scope_tests))
            suite.addTests(loader.loadTestsFromModule(row_tests))
            suite.addTests(loader.loadTestsFromModule(explain_tests))
            suite.addTests(loader.loadTestsFromModule(priority_tests))
            suite.addTests(loader.loadTestsFromModule(dependence_tests))
            suite.addTests(loader.loadTestsFromModule(support_tests))
            suite.addTests(loader.loadTestsFromModule(passage_tests))
            suite.addTests(loader.loadTestsFromModule(boundary_tests))
            suite.addTests(loader.loadTestsFromModule(count_tests))
            suite.addTests(loader.loadTestsFromModule(adverse_tests))
            suite.addTests(loader.loadTestsFromModule(pair_tests))
            suite.addTests(loader.loadTestsFromTestCase(money_tests.MoneyView))
            suite.addTests(loader.loadTestsFromModule(receipt_tests))
            suite.addTests(loader.loadTestsFromTestCase(inspection_tests.InspectionViews))
            suite.addTests(loader.loadTestsFromTestCase(ab_tests.Comparison))
            if a.xlsx:
                suite.addTests(loader.loadTestsFromTestCase(ab_tests.ExcelRoundTrip))
                suite.addTests(loader.loadTestsFromTestCase(inspection_tests.InspectionBooks))
                suite.addTests(loader.loadTestsFromTestCase(money_tests.ExcelMoney))
            return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
        if a.cmd == "decompose":
            from .claims import plan

            def packet(filename, sample):
                if filename is None:
                    return None
                if filename == "@close" and sample == "plan":
                    return parse(resource("close-plan.json"))
                value = parse(resource("fx-" + sample + ".json") if filename == "@fx" else content(filename))
                require(value is not None, "Do not replace a provided " + sample + " with null")
                return value

            result = plan(packet(a.plan, "plan"), packet(a.inventory, "inventory"),
                          packet(a.checklist, "user"), a.frozen)
            require(a.passages is not None or a.passages_pin is None, "Pass --passages with --passages-pin")
            if a.passages is not None:
                require(a.opened is None and a.cited is None, "Use either actual passages or an ID list")
                from .passages import inspect
                result["passages"] = inspect(result, a.passages, a.passages_pin, a.budget)
                if result["passages"]["status"] == "REVIEW":
                    print(dump(result, pretty=True))
                    return 2
            elif a.budget is not None or a.opened is not None or a.cited is not None:
                from .support import access
                result["support"] = access(result, budget=a.budget, opened=a.opened, cited=a.cited)
                if result["support"].get("controls") == "BLOCKED":
                    print(dump(result, pretty=True))
                    return 2
        elif a.cmd == "verify-rule":
            from .rules import verify
            if a.case in ("@fx", "@lift", "@rebate"):
                require(all(v is None for v in (a.register, a.pin, a.source)),
                        "Do not mix example authorities with external inputs. Pass a case file instead.")
                sample = a.case[1:]
                pin = "915c2171464b731c0fc984d41c1f47d6c210e7ecc70534fc648ecffd42303f5a"
                result = verify(parse(resource(sample + "-case.json")), raw_resource("registry.json"),
                                pin, raw_resource(sample + ".csv"))
                result["illustration"] = "Fictional documents. No actual policy approval."
            else:
                result = verify(parse(content(a.case)), Path(a.register).read_bytes() if a.register else None,
                                a.pin, Path(a.source).read_bytes() if a.source else None)
        elif a.cmd == "sample-trace":
            result = make_trace()
        elif a.cmd == "match":
            result = compare(content(a.source), content(a.report))
        elif a.cmd == "trace":
            result = diagnose(parse(content(a.path)))
        else:
            sources = {"@orders": "source.csv", "@ratio": "ratio.csv"}
            path = a.path if a.cmd == "fingerprint" else a.source
            require(path is None or path.strip(), "Provide a nonblank source path")
            raw = (raw_resource(sources[path]) if path in sources
                   else Path(path).read_bytes() if path else None)
            if a.cmd == "fingerprint":
                inputs, excluded = snapshot(raw)
                result = {"source_sha256": digest(raw), "included_count": len(inputs), "exclude": excluded,
                          "units": sorted({v[1] for v in inputs.values()}), "meaning": "Identity only"}
            else:
                samples = ({"@orders": "review.json"} if a.cmd == "grade" else
                           {"@orders": "orders.json", "@wrong": "wrong.json", "@ratio": "ratio.json"})
                data = resource(samples[a.path]) if a.path in samples else content(a.path)
                reports = {"@published": "published.csv", "@altered": "altered.csv"}
                require(a.report is None or a.report.strip(), "Provide a nonblank report path")
                observed = (raw_resource(reports[a.report]) if a.report in reports
                            else Path(a.report).read_bytes() if a.report is not None else None)
                result = (grade if a.cmd == "grade" else calculate)(parse(data), raw, observed)
        print(dump(result, pretty=True))
        return EXIT[result["verdict"]] if "verdict" in result else 0
    except (OSError, ValueError, csv.Error, RecursionError, OverflowError) as exc:
        print(dump({"verdict": "INVALID", "reason": str(exc)}), file=sys.stderr)
        return 3
