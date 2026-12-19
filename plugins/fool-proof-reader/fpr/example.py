"""A deliberately faulty synthetic order. No live rates, files or services."""
from decimal import Decimal, ROUND_HALF_UP
from random import Random

from .replay import observation


def _convert(p, state):
    factor = 110 if p["currency"] == "EUR" else 100
    return (p["quantity"] * p["price"] * factor + 50) // 100


def _value(p, state):
    rate = {"EUR": "1.20", "USD": "1.00"}[p["currency"]]
    return int((Decimal(p["price"]) * p["quantity"] * Decimal(rate))
               .quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _fee(x, state):
    return x + (x + 5) // 10


def _charged(x, state):
    return int((Decimal(x) * Decimal("1.10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _render(x, state):
    line = "USD %d.%02d" % divmod(x, 100)
    return [line] * (2 if Random(state["seed"]).random() < .20 else 1)


def _expected_line(x, state):
    return [f"USD {Decimal(x) / 100:.2f}"]


def make_trace(seed=1):
    raw = {"currency": "EUR", "quantity": 4, "price": 1186}

    def convert(p):
        return observation("convert", p, {}, "EUR 1.20, USD 1.00, round half up to cents", _convert, _value)

    def render(x, n):
        return observation("receipt", x, {"seed": n}, "Exactly one USD line to two decimals",
                           _render, _expected_line)

    c = convert(raw)
    fee = observation("charge", c["actual"], {}, "Add 10 percent, round half up", _fee, _charged)
    receipt = render(fee["actual"], seed)
    trace = {"case": "synthetic-order", "version": "example-1",
             "order": ["convert", "charge", "receipt"], "steps": [c, fee, receipt], "replays": [],
             "final": {"actual": receipt["actual"],
                       "expected": _expected_line(_charged(_value(raw, {}), {}), {})}}
    for n in range(12):
        trace["replays"].append(dict(convert(raw), attempt=f"eur-{n+1}"))
        trace["replays"].append(dict(convert(dict(raw, currency="USD")), attempt=f"usd-{n+1}"))
        trace["replays"].append(dict(render(fee["actual"], seed), attempt=f"repeat-{n+1}"))
    for n in range(100):
        if n != seed:
            trace["replays"].append(dict(render(fee["actual"], n), attempt=f"seed-{n}"))
    return trace
