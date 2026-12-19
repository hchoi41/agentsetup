"""Recompute one reported quantity from an explicitly supplied immutable byte snapshot."""
import csv
import hashlib
import io
import re
from fractions import Fraction

from .io import dump, field, require, valid_keys, visible
from .match import AMOUNT

# The original exact arithmetic engine and its existing output contract are unchanged.
ENGINE = "fpr/0.5.0 Python fractions.Fraction"
PLACES = 12
OPS = ("sum", "mean", "count", "subtract", "multiply", "divide", "percent", "change_pct", "pp", "apply_rate", "share_pct")
MODES = ("half_up", "half_even")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _text(s, what):
    require(visible(s) and s.strip() == s and s.isprintable(),
            "Missing or ambiguous " + what)
    return s


def number(s):
    require(isinstance(s, str) and AMOUNT.fullmatch(s),
            "Use a plain decimal string with up to 30 integer and 12 fractional digits")
    # Never convert decimal input through binary float or the active Decimal context.
    return Fraction(s)


def rounded(value, places, mode):
    """Round once by quotient and remainder, ties away from zero or to even."""
    require(type(places) is int and 0 <= places <= PLACES and mode in MODES,
            "Specify 0 to 12 places and half_up or half_even")
    divisor = value.denominator
    whole, rem = divmod(abs(value.numerator) * 10**places, divisor)
    if 2 * rem > divisor or (2 * rem == divisor and (mode == "half_up" or whole % 2)):
        whole += 1
    digits = str(whole).zfill(places + 1)
    if places:
        digits = digits[:-places] + "." + digits[-places:]
    return ("-" if value < 0 and whole else "") + digits


def snapshot(raw):
    require(type(raw) is bytes and raw, "Supply a nonempty source CSV via --source")
    require(len(raw) <= 32 * 1024 * 1024, "Prepare a scoped source snapshot of at most 32 MiB")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    cols = next(reader, [])
    require(len(cols) == len(set(cols)) and
            {"id", "amount", "unit"} <= set(cols) <= {"id", "amount", "unit", "label", "exclude_reason"},
            "CSV requires id,amount,unit and optionally label,exclude_reason without duplicate columns")
    values, excluded = {}, {}
    for row in reader:
        line = reader.line_num
        require(len(row) == len(cols), f"Wrong column count at source line {line}")
        v = dict(zip(cols, row))
        key = _text(v["id"], f"ID at line {line}")
        require(key not in values and key not in excluded, f"Duplicate source ID {key}")
        if v.get("exclude_reason"):
            excluded[key] = _text(v["exclude_reason"], "exclusion reason")
        else:
            try:
                values[key] = number(v["amount"]), _text(v["unit"], "unit")
            except ValueError as e:
                raise ValueError(f"Source line {line}, ID {key}. {e}") from e
        require(len(values) + len(excluded) <= 100000, "Scope a snapshot to 100000 rows or fewer")
    require(values, "No included input rows")
    return values, excluded


def _unit(op, units):
    """Validate the unit algebra even when an observation has not been obtained."""
    if op == "count":
        return "rows"
    if op in ("sum", "mean"):
        require(len(set(units)) == 1, "Aggregate inputs must have the same unit")
        return units[0]
    require(len(units) == 2, f"{op} needs exactly two arguments")
    x, y = units
    if op == "apply_rate":
        parts = y.split("/")
        require(len(parts) == 2 and all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", u) for u in parts)
                and parts[1] == x, "Use a quantity and an explicit output-unit/input-unit rate")
        return parts[0]
    if op == "multiply":
        require("1" in units, "Multiplication needs a dimensionless factor in unit 1")
        return y if x == "1" else x
    if op == "divide":
        require(x == y or y == "1", "Divide like units or use a dimensionless divisor")
        return "1" if x == y else x
    require(x == y, f"{op} requires like units")
    if op == "subtract":
        return x
    if op in ("share_pct", "percent", "change_pct"):
        return "%"
    if op == "pp":
        require(x == "%", "Percentage points require inputs in %")
        return "pp"
    raise ValueError("Unsupported operation")


def _apply(op, pairs):
    nums, units = zip(*pairs)
    unit = _unit(op, units)
    if op == "count":
        return Fraction(len(nums)), unit
    if op in ("sum", "mean"):
        return sum(nums, Fraction()) / (len(nums) if op == "mean" else 1), unit
    a, b = nums
    if op in ("apply_rate", "multiply"):
        return a * b, unit
    if op == "divide":
        require(b, "Division by zero")
        return a / b, unit
    if op in ("subtract", "pp"):
        return a - b, unit
    if op == "share_pct":
        require(a.denominator == b.denominator == 1 and 0 <= a <= b and b > 0,
                "Event shares require integer counts with a positive base and 0 <= events <= base")
        return 100 * a / b, unit
    if op == "percent":
        require(b, "Percentage denominator is zero")
        return 100 * a / b, unit
    if op == "change_pct":
        require(a > 0, "Percentage change requires a positive starting value")
        return 100 * (b - a) / a, unit
    raise ValueError("Unsupported operation")


def _walk_expression(expr, inputs, units_only):
    """Leaves reference rows. An aggregate may never count the same source twice."""
    remaining = 200001

    def additive(node):
        # Called only on validated subtrees. A part and whole must use raw additive terms.
        return isinstance(node, str) or (node["op"] == "sum" and all(map(additive, node["args"])))

    def walk(node, depth=0):
        nonlocal remaining
        remaining -= 1
        require(remaining >= 0 and depth <= 12, "Expression exceeds node budget or 12 levels")
        if isinstance(node, str):
            require(node in inputs, f"Unknown or excluded source ID {node}")
            return inputs[node], {node}, set()
        valid_keys(node, ("op", "args"))
        op, args = node["op"], node["args"]
        require(op in OPS, "Unsupported operation. Choose one of " + ", ".join(OPS))
        require(isinstance(args, list) and args, "Supply a nonempty argument list")
        require(op != "count" or all(isinstance(k, str) for k in args), "Count direct row IDs")
        require(op in ("sum", "mean", "count") or len(args) == 2, f"{op} needs two arguments")
        pairs, used, repeated = [], set(), set()
        for child in args:
            pair, ids, child_repeated = walk(child, depth + 1)
            overlap = used.intersection(ids)
            if op in ("sum", "mean", "count"):
                require(not (overlap or child_repeated), f"Duplicate input under {op}")
            elif overlap and op in ("divide", "percent"):
                require(used < ids and all(map(additive, args)),
                        "Reused ID requires a strict additive part of the same whole")
            elif overlap:
                raise ValueError(f"Use distinct source rows for both sides of {op}")
            repeated.update(child_repeated)
            repeated.update(overlap)
            used.update(ids)
            pairs.append(pair)
        if units_only:
            return (None, _unit(op, [p[1] for p in pairs])), used, repeated
        out = _apply(op, pairs)
        require(max(out[0].numerator.bit_length(), out[0].denominator.bit_length()) <= 2048,
                "Calculation exceeds exact arithmetic limits")
        return out, used, repeated

    require(isinstance(expr, dict), "Declare the operation explicitly")
    (val, unit), seen, repeated = walk(expr)
    missing = sorted(inputs.keys() - seen)
    require(not missing, "Unaccounted source ID(s) " + ", ".join(missing[:10]))
    return val, unit, sorted(repeated)


def evaluate(expr, inputs):
    return _walk_expression(expr, inputs, False)


def formula_unit(expr, units):
    """Validate operand use, operation signatures and units without inventing any input values."""
    return _walk_expression(expr, {k: (None, u) for k, u in units.items()}, True)[1]


def _arithmetic(claim, calculation, source=None):
    """No previously saved answer, boolean or prose can satisfy this gate."""
    result = {"verdict": "HOLD", "engine": ENGINE, "executed": False,
              "scope": "Arithmetic for the supplied snapshot and rule only"}
    if isinstance(source, bytes):
        result["source_sha256"] = digest(source)
    try:
        require(isinstance(claim, dict), "A text-only ledger has no machine-checkable numerical claim")
        valid_keys(claim, ["metric", "reported", "unit"])
        metric = _text(claim["metric"], "metric")
        unit = _text(claim["unit"], "reported unit")
        reported = number(claim["reported"])
        result["claim"] = claim
        require(calculation is not None, "Missing calculation rule and source pin")
        valid_keys(calculation, ["source_sha256", "rule", "formula", "places", "rounding", "exclude"],
                   ["crosscheck"])
        pin = field(calculation, "source_sha256")
        require(re.fullmatch("[0-9a-f]{64}", pin), "Pin the original source SHA-256 in lowercase hex")
        result["rule"] = _text(calculation["rule"], "calculation rule")
        result["spec_sha256"] = digest(dump({"claim": claim, "calculation": calculation}).encode("utf-8"))
        places, mode = calculation["places"], calculation["rounding"]
        require(type(places) is int and 0 <= places <= PLACES and mode in MODES,
                "Specify 0 to 12 places and half_up or half_even")
        require((reported * 10**places).denominator == 1, "Reported value exceeds declared precision")
        require(isinstance(source, bytes), "Supply the original CSV via --source")
        require(pin == result["source_sha256"], "Source SHA-256 changed. Reconcile the snapshot before reuse")
        inputs, excluded = snapshot(source)
        require(isinstance(calculation["exclude"], dict) and excluded == calculation["exclude"],
                "Exclusions must match source IDs and reasons exactly")
        result.update(places=places, rounding=mode, tolerance="0", formula=calculation["formula"],
                      included_count=len(inputs), excluded=excluded)
        value, actual_unit, reused = evaluate(calculation["formula"], inputs)
        require(unit == actual_unit, f"Computed unit {actual_unit} differs from reported unit {unit}")
        observed = rounded(value, places, mode)
        result.update(executed=True, exact=str(value), computed=observed, unit=unit, reused_ids=reused,
                      reported_minus_computed=rounded(reported - Fraction(observed), places, mode))
        if "crosscheck" in calculation:
            other = calculation["crosscheck"]
            require(other != calculation["formula"], "Cross-check must use a different expression")
            check, alt_unit, alt_reused = evaluate(other, inputs)
            result["crosscheck"] = {"formula": other, "exact": str(check), "unit": alt_unit,
                                    "same_source": True, "reused_ids": alt_reused}
            require(alt_unit == unit, "Cross-check unit differs")
            if value != check:
                result.update(verdict="CONFLICT", reason="Two methods disagree before rounding")
                return result
        if Fraction(observed) != reported:
            result.update(verdict="FAIL", reason="Reported value differs from recomputation")
        else:
            result.update(verdict="PASS", verified_line=f"{metric} | {observed} {unit}")
    except (ValueError, csv.Error) as exc:
        result["reason"] = str(exc)
    return result


def compute(claim, calculation, source=None, report=None):
    """Optionally compare the published row as well as the supplied structured claim."""
    result = _arithmetic(claim, calculation, source)
    result["arithmetic_verdict"] = result["verdict"]
    checked = {"verdict": "UNTESTED", "reason": "No published CSV supplied"}
    result["report_check"] = checked
    if report is None:
        return result
    if result["verdict"] != "PASS":
        checked["reason"] = "Resolve the calculation first"
        return result
    try:
        require(type(report) is bytes, "Supply the actual report CSV as bytes")
        checked["sha256"] = digest(report)
        checked["id"] = metric = claim["metric"]
        rows, excluded = snapshot(report)
        require(not excluded, "Use a published report without exclusions")
        require(metric in rows, "No published row with this exact metric ID")
        actual, unit = rows[metric]
        checked.update(unit=unit, exact=str(actual), rows_in_file=len(rows))
        require(unit == result["unit"], "Published unit differs from calculated unit")
        if actual != Fraction(result["computed"]):
            checked.update(verdict="FAIL", reason="Published amount differs from recomputation",
                           published_minus_computed=str(actual - Fraction(result["computed"])))
        else:
            checked.pop("reason")
            checked["verdict"] = "PASS"
    except (ValueError, csv.Error) as exc:
        checked.update(verdict="HOLD", reason=str(exc))
    if checked["verdict"] != "PASS":
        result.pop("verified_line", None)
        result.update(verdict=checked["verdict"], reason=checked["reason"])
    return result


def calculate(spec, source=None, report=None):
    valid_keys(spec, ["claim", "calculation"])
    return compute(spec["claim"], spec["calculation"], source, report)
