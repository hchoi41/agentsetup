"""Order desk process and independent checks for the four handoffs."""
import json


SUBSTEPS = ["parse", "convert", "charge", "receipt"]


def sample_inputs(rng):
    return {"currency": rng.choice(["USD", "EUR"]), "quantity": str(rng.randint(1, 5)),
            "unit_price": str(rng.randint(100, 2500))}


def load_dummy_inputs(directory):
    return [{"key": path.stem, "inputs": json.loads(path.read_text(encoding="utf-8"))}
            for path in sorted(directory.glob("*.json"))]


def amount_line(cents):
    return f"USD {cents // 100}.{cents % 100:02d}"


def run_process(inputs, rng, run_id):
    parsed = {"currency": inputs["currency"], "quantity": int(inputs["quantity"]),
              "unit_price": int(inputs["unit_price"])}
    local = parsed["quantity"] * parsed["unit_price"]
    # Injected systematic fault: EUR orders use 110 percent instead of 120 percent.
    percent = 110 if parsed["currency"] == "EUR" else 100
    subtotal = (local * percent + 50) // 100
    charge_input = {"subtotal_cents": subtotal}
    total = subtotal + (subtotal * 10 + 50) // 100
    receipt_input = {"amount_due_cents": total}
    lines = [amount_line(total)]
    # Injected random fault: independently duplicate the amount line on one draw in five.
    if rng.random() < 0.20:
        lines.append(lines[0])
    return {"parse": {"input": inputs, "output": parsed},
            "convert": {"input": parsed, "output": subtotal},
            "charge": {"input": charge_input, "output": total},
            "receipt": {"input": receipt_input, "output": lines}}


def check_parse(inputs, output):
    return (isinstance(output, dict) and set(output) == set(inputs)
            and output["currency"] == inputs["currency"]
            and all(type(output[k]) is int and output[k] == int(inputs[k])
                    for k in ("quantity", "unit_price")))


def check_convert(inputs, output):
    price = inputs["quantity"] * inputs["unit_price"]
    numerator = price * {"USD": 100, "EUR": 120}[inputs["currency"]]
    return type(output) is int and output == (numerator + 50) // 100


def check_charge(inputs, output):
    subtotal = inputs["subtotal_cents"]
    return type(output) is int and output == subtotal + (subtotal + 5) // 10


def check_receipt(inputs, output):
    dollars, cents = divmod(inputs["amount_due_cents"], 100)
    return output == [f"USD {dollars}.{cents:02d}"]


CHECKS = {"parse": check_parse, "convert": check_convert, "charge": check_charge,
          "receipt": check_receipt}
