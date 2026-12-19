"""Construct a narrowly eligible, editable Excel calculation beside the unchanged evidence."""
from fractions import Fraction

from .compute import number

CAP = 100_000_000


def _fits(value):
    return abs(value) <= CAP and (value * 100).denominator == 1


def _example(first, second, basis):
    """Find the first small billings change that puts a nonnegative charge exactly on a half cent."""
    if first < second or not 0 < basis < 10000:
        return None
    left, net = int(first * 100), int((first - second) * 100)
    for offset in range(1, 101):
        if (net + offset) * basis % 10000 == 5000 and left + offset <= CAP * 100:
            whole, cents = divmod(abs(left + offset), 100)
            return ("-" if left + offset < 0 else "") + f"{whole:,}.{cents:02d}"
    return None


def money(checks):
    """Only render a posted amount governed by an explicit net-base rate, rounded once."""
    for c in checks:
        if (c["kind"] != "number" or c["verdict"] not in ("PASS", "FAIL") or len(c["routes"]) != 1
                or len(c["provisions"]) != 1):
            continue
        r, p = c["routes"][0], c["provisions"][0]
        if (not r["execution"] or p["test"] != {"op": "reported", "places": 2, "rounding": "half_up"}
                or p.get("context_only") or p["exclude"]):
            continue
        expr = p["formula"]
        if expr["op"] != "multiply" or len(expr["args"]) != 2:
            continue
        base, rate = expr["args"]
        if type(base) is str:
            rate, base = base, rate
        if (type(rate) is not str or type(base) is not dict or base["op"] != "subtract"
                or not all(type(k) is str for k in base["args"]) or set(p.get("constants", {})) != {rate}):
            continue
        a, b = base["args"]
        if p["units"] != {a: c["unit"], b: c["unit"], rate: "1"}:
            continue
        values = {k: Fraction(v["exact"]) for k, v in r["inputs"].items()}
        billed, deductions, factor = values[a], values[b], values[rate]
        stated, payable = (number(r["result"][k]) for k in ("reported", "display"))
        if not all(map(_fits, (billed, deductions, stated))) or abs(payable) > 2 * CAP:
            continue
        scale = factor * 10000
        if not 0 < scale <= 10000 or scale.denominator != 1:
            continue
        return dict(check=c["id"], input_id=r["input"], reference=p["reference"], unit=c["unit"],
                    codes=[a, b, rate], values=list(map(float, (billed, deductions, factor, stated))),
                    basis=int(scale), net=float(billed - deductions), unrounded=float(Fraction(r["exact"])),
                    payable=float(payable), gap=float(stated - payable), result=r["verdict"],
                    tie=_example(billed, deductions, int(scale)))
    return None
