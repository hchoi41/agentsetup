"""Input and output boundaries for the local checks."""
import json
import math
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path
from importlib.resources import files

EXIT = {"PASS": 0, "FAIL": 1, "HOLD": 2, "CONFLICT": 2}


def raw_resource(name):
    return files("fpr").joinpath("examples", name).read_bytes()


def resource(name):
    return raw_resource(name).decode("utf-8-sig")


def content(path):
    return Path(path).read_text(encoding="utf-8-sig")


def json_only(data):
    """Require native JSON types so local evaluations agree with saved packets."""
    if type(data) is dict:
        for key, val in data.items():
            if type(key) is not str:
                raise ValueError("JSON object keys must be strings")
            json_only(val)
    elif type(data) is list:
        for val in data:
            json_only(val)
    elif data is not None and type(data) not in (str, bool, int, float):
        raise ValueError("Use native JSON data, received " + type(data).__name__)
    elif type(data) is float and not math.isfinite(data):
        raise ValueError("Supply a finite number")


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("Duplicate JSON key " + k)
        out[k] = v
    return out


def _invalid(token):
    raise ValueError("Non-finite numeric input " + token)


def _float(token):
    value = float(token)
    if not math.isfinite(value):
        _invalid(token)
    try:
        if Decimal(token) != Decimal(str(value)):
            raise ValueError("Lossy decimal token. Use a decimal string or integer minor units.")
    except InvalidOperation as exc:
        raise ValueError("Decimal token outside the supported range") from exc
    return value


def parse(text):
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_invalid, parse_float=_float)


def dump(data, pretty=False):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      indent=2 if pretty else None, separators=None if pretty else (",", ":"))


def require(test, why):
    if not test:
        raise ValueError(why)


def visible(s):
    """Require a base glyph. Whitespace, isolated marks and format controls do not count."""
    return isinstance(s, str) and any(unicodedata.category(c)[0] in "LNPS" for c in s)


def field(obj, name):
    require(isinstance(obj, dict), "Expected a JSON object")
    s = obj.get(name)
    require(visible(s) and s == s.strip(),
            "Supply visible text without outer spaces for " + name)
    if name == "origin":
        require(s.isprintable(), "Use a printable evidence origin identifier")
    return s


def valid_keys(obj, required, optional=()):
    require(isinstance(obj, dict), "Expected a JSON object")
    missing = set(required) - obj.keys()
    extras = set(obj) - set(required) - set(optional)
    require(not missing, "Missing fields " + ", ".join(sorted(missing)))
    require(not extras, "Unexpected fields " + ", ".join(sorted(extras)))
