"""Locate exact source excerpts by condition. A location never proves the claim."""
from .compute import digest
from .evidence import MAX_CASE, MAX_FILE, MAX_TOTAL, basename, case_reader, hexpin
from .io import dump, field, parse, raw_resource, require, valid_keys

EXAMPLE_PIN = "d47ccda7c3314270dfd97d3378c28e3ad86d10cbf6e9b3abc47c71dc1182073a"
LIMIT = ("Location only. The fingerprint, file and quotation cannot establish relevance, authority, "
         "completeness, independence, procedure performance or truth. Review each original.")


def requirements(plan):
    groups = {"claim:" + x["check"]["id"]: x["check"]["evidence"] for x in plan["execution_order"]}
    items = [x["user"] for x in plan.get("comparison", []) if "user" in x]
    groups.update({"request:" + x["id"]: x.get("evidence", []) for x in items})
    return groups, digest(dump(items).encode("utf-8")) if items else None


def _validate(packet, groups):
    valid_keys(packet, ["schema", "plan_sha256", "sources", "citations"], ["requests_sha256"])
    require(packet["schema"] == "passages-1", "Use passages-1 for documentary references")
    hexpin(packet["plan_sha256"])
    if "requests_sha256" in packet:
        hexpin(packet["requests_sha256"])
    selected = packet["sources"]
    require(isinstance(selected, dict) and 1 <= len(selected) <= 64, "Choose between 1 and 64 records")
    allowed = {k: {s for route in v for s in route} for k, v in groups.items()}
    all_ids = set().union(*allowed.values())
    names = set()
    for key, value in selected.items():
        require(key in all_ids, "Source absent from the plan and requests")
        valid_keys(value, ["file", "sha256"])
        name = basename(value["file"]).casefold()
        require(name not in names, "Each file may have only one source ID")
        names.add(name)
        hexpin(value["sha256"])
    quotes = packet["citations"]
    require(isinstance(quotes, list) and len(quotes) <= 512, "Use at most 512 quotations")
    for r in quotes:
        valid_keys(r, ["target", "source", "quote", "role"], ["line"])
        key, target = field(r, "source"), field(r, "target")
        require(key in selected, "Select the cited source for inspection")
        require(target in allowed and key in allowed[target], "Identify a source assigned to this question")
        require(r["role"] in ("support", "oppose"), "Mark each quotation as support or oppose")
        phrase = field(r, "quote")
        require(12 <= len(phrase) <= 2000 and phrase.isprintable(), "Use 12 to 2000 printable characters from one line")
        if "line" in r:
            require(type(r["line"]) is int and 1 <= r["line"] <= MAX_FILE, "Use a positive line number")
    return selected, quotes


def _find(text, entry):
    """One-based character locations, including repeated substrings that overlap."""
    quote = entry["quote"]
    start, stop = 0, len(text)
    line = entry.get("line")
    if line is not None:
        for _ in range(line - 1):
            start = text.find("\n", start) + 1
            if not start:
                return {"issue": "Line absent"}
        end = text.find("\n", start)
        if end != -1:
            stop = end
    pos = text.find(quote, start, stop)
    if pos < 0:
        return {"issue": "Text absent"}
    if text.find(quote, pos + 1, stop) >= 0:
        return {"issue": "More than one location"}
    return {"line": text.count("\n", 0, pos) + 1, "column": pos - text.rfind("\n", 0, pos),
            "length": len(quote), "quote": quote}


def locate(plan, raw, read, *, pin=None, budget=None):
    """Validate the independent commitment and cap before opening any local snapshots."""
    require(isinstance(raw, bytes) and len(raw) <= MAX_CASE, "Use a passage list no larger than 1 MiB")
    require(budget is None or type(budget) is int and 0 <= budget <= 100000, "Check the opening limit")
    groups, requests = requirements(plan)
    require(len(groups) <= 256 and sum(len(path) for ps in groups.values() for path in ps) <= 8192,
            "Split this documentary review into smaller questions")
    packet = parse(raw.decode("utf-8-sig"))
    selected, quotes = _validate(packet, groups)
    actual = digest(raw)
    out = {"status": "REVIEW", "attempted": [], "issues": [], "locations": [], "missing": {},
           "passages_sha256": actual, "requests_sha256": requests, "plan_sha256": plan["plan_sha256"],
           "budget": budget, "records": {}, "limit": LIMIT}
    problems = out["issues"]
    if pin is None or hexpin(pin) != actual:
        problems.append("Supply the separately reviewed passage-list digest before inspection")
    if hexpin(packet["plan_sha256"]) != plan["plan_sha256"]:
        problems.append("The base plan changed")
    if packet.get("requests_sha256", "").lower() != (requests or ""):
        problems.append("The requested work changed")
    if budget is not None and len(selected) > budget:
        problems.append("The proposed records exceed the opening limit")
    if problems:
        return out

    completed = {key: set() for key in groups}
    seen = {}
    size, work = 0, 0
    for key, row in selected.items():
        name = row["file"]
        info = {"file": name}
        out["records"][key] = info
        out["attempted"].append(key)
        try:
            data = read(name)
            size += len(data)
            fingerprint = digest(data)
            info["sha256"] = fingerprint
            require(len(data) <= MAX_FILE and size <= MAX_TOTAL, "Reduce the size of the selected records")
            require(fingerprint == hexpin(row["sha256"]), "File changed")
            text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
            require("\x00" not in text, "Supply plain UTF-8 text")
        except (OSError, UnicodeError, ValueError) as exc:
            info["issue"] = "Unavailable or unreadable" if isinstance(exc, (OSError, UnicodeError)) else str(exc)
            problems.append(key + " · " + info["issue"])
            if size > MAX_TOTAL:
                break
            continue
        if fingerprint in seen:
            problems.append("Identical bytes in " + key + " and " + seen[fingerprint])
        seen[fingerprint] = key
        for index, row in enumerate(quotes, 1):
            if row["source"] != key:
                continue
            work += len(data)
            if work > 128 * MAX_CASE:
                problems.append("Split large files or quotation lists into smaller inspections")
                return out
            hit = _find(text, row)
            out["locations"].append({"citation": index, "source": key, "target": row["target"],
                                     "role": row["role"], **hit})
            if "issue" in hit:
                problems.append("Citation " + str(index) + " · " + hit["issue"])
            elif row["role"] == "oppose":
                problems.append("Review opposing evidence for " + row["target"])
            else:
                completed[row["target"]].add(key)
    for key, paths in groups.items():
        if not any(set(p) <= completed[key] for p in paths):
            out["missing"][key] = [sorted(set(p) - completed[key]) for p in paths]
    if not problems and not out["missing"]:
        out["status"] = "LOCATED"
    return out


def inspect(plan, name, pin, budget):
    if name == "@close":
        require(pin is None, "Use the packaged example on its own")
        raw = raw_resource("close-passages.json")
        return locate(plan, raw, raw_resource, pin=EXAMPLE_PIN, budget=budget)
    raw, read = case_reader(name)
    return locate(plan, raw, read, pin=pin, budget=budget)
