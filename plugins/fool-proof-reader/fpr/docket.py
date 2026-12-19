"""Connect the user's scope, a frozen plan and the sources each computation can consume."""
from .acquisition import quotes
from .claims import plan
from .compute import digest
from .evidence import _declarations, hexpin, phrase, token
from .io import dump, require, valid_keys, visible
from .rules import _day, _Gap, _key, _known

CORE = ("claim", "scope", "purpose", "population", "origin", "period_from", "as_of", "checks")
BASE = ("id", "kind", "question", "criterion", "challenge", "inputs")


def known(row, key):
    try:
        return _known(row, key)
    except _Gap as exc:
        raise ValueError(str(exc)) from exc


def period(record):
    try:
        first, last = _day(record, "period_from"), _day(record, "as_of")
    except _Gap as exc:
        raise ValueError(str(exc)) from exc
    require(first <= last, "Recheck the measurement period")
    return first, last


def route_keys(row, source):
    common = [row[k] for k in ("rule", "roster", "report") if k in row]
    return common + [source]


def source_declaration(case, check):
    def correct(key, role):
        require(isinstance(key, str) and key in case["sources"] and case["sources"][key]["kind"] == role,
                "Link an appropriate " + role + " source for " + check["id"])

    kind = phrase(check, "kind")
    require(kind in ("number", "every", "judgment"), "Use number, every or judgment")
    if kind == "judgment":
        valid_keys(check, BASE, ["after"])
    else:
        common = [*BASE, "rule", "metric", "unit"]
        valid_keys(check, common + (["roster"] if kind == "every" else []),
                   ["after", "confirmations"] + (["report", "asserted"] if kind == "number" else []))
        for name in ("metric", "unit"):
            known(check, name)
        correct(check["rule"], "rule")
        if kind == "every":
            correct(check["roster"], "roster")
        else:
            require(("asserted" in check) != ("report" in check),
                    "Specify either a boolean assertion or a publication snapshot")
            if "report" in check:
                correct(check["report"], "report")
                report = case["sources"][check["report"]]
                require(_key(report["origin"]) == _key(case["origin"]),
                        "Use the actual originating report for the displayed amount")
            else:
                require(type(check["asserted"]) is bool, "Use true or false for a threshold claim")
    ids = check["inputs"]
    require(isinstance(ids, list) and 1 <= len(ids) <= 8, "Provide one to eight input routes per question")
    for source in ids:
        correct(source, {"number": "ledger", "every": "events", "judgment": "note"}[kind])
    require(len(ids) == len(set(ids)), "Always reuse an evidence route by its original ID")
    count = check.get("confirmations", 1)
    require(type(count) is int and count in (1, 2) and count <= len(ids),
            "Specify one or two independent input confirmations and list enough alternatives")


def requests(case):
    # The original text is never normalized or rewritten.
    return [{k: v for k, v in u.items() if k not in ("relation", "reading")} for u in case["user"]] if "user" in case else None


def design_hash(case, checks):
    body = {k: case[k] for k in CORE if k != "checks"}
    used = {k for check in checks for key in check["inputs"] for k in route_keys(check, key)}
    for key in reversed(_declarations(case["sources"])):
        if key in used:
            used.update(case["sources"][key].get("parents", []))
    identities = {k: {name: row.get(name) for name in ("kind", "standing", "origin", "locator", "parents")}
                  for k, row in case["sources"].items() if k in used}
    return digest(dump({**body, "checks": checks, "sources": identities}).encode("utf-8"))


def validate(case):
    valid_keys(case, ["schema", "mode", "basis", "sources", *CORE], ["user", "prior", "outside", "estimates"])
    require(case["schema"] == "review-2", "Use the review-2 case format with a population and evidence coverage")
    mode = phrase(case, "mode")
    require(mode in ("delegate", "only", "compare"), "Choose delegate, only or compare")
    for k in ("claim", "scope", "purpose", "population", "origin"):
        known(case, k)
        phrase(case, k)
    period(case)
    basis = case["basis"]
    valid_keys(basis, ["reviewer", "origin", "reference", "omission_test", "confirmed"], ["independence"])
    require(type(basis["confirmed"]) is bool, "State whether the scope review is complete")
    for k in ("reviewer", "origin", "reference", "omission_test"):
        phrase(basis, k)
        if basis["confirmed"]:
            known(basis, k)
    outside = case.get("outside", [])
    require(isinstance(outside, list) and len(outside) <= 48 and all(
        visible(s) and s.isprintable() and len(s) <= 1600 for s in outside), "List separate concerns as text")
    lineage = _declarations(case["sources"])
    quotes(case)
    pairs = set()
    proof = basis.get("independence", [])
    require(isinstance(proof, list) and len(proof) <= 128, "List each independently confirmed pair")
    for item in proof:
        valid_keys(item, ["sources", "reference", "reason"])
        pair = item["sources"]
        require(isinstance(pair, list) and len(pair) == 2 and all(
            isinstance(s, str) and s in case["sources"] for s in pair)
            and len(set(pair)) == 2 and frozenset(pair) not in pairs, "Identify a unique source pair")
        pairs.add(frozenset(pair))
        for k in ("reference", "reason"):
            known(item, k)
            phrase(item, k)
    rows = case["checks"]
    require(isinstance(rows, list) and 1 <= len(rows) <= 32, "Use one to 32 mandatory checks")
    packet = {"claim": case["claim"], "scope": case["scope"], "checks": []}
    consumed = set()
    for row in rows:
        cid = token(row, "id")
        for k in ("question", "criterion", "challenge"):
            phrase(row, k)
        source_declaration(case, row)
        paths = [route_keys(row, key) for key in row["inputs"]]
        for path in paths:
            consumed.update(path)
        packet["checks"].append(dict(id=cid, question=row["question"], criterion=row["criterion"],
                                     evidence=paths, after=row.get("after", [])))
    user = case.get("user")
    if mode != "delegate" or "user" in case:
        require(isinstance(user, list) and 0 < len(user) <= 64, "Retain the supplied checklist in order")
    # Reuse the original planner's checks for cycles, duplicates, item ID mapping and wording.
    if user is not None:
        variants = set()
        all_ids = {r["id"] for r in rows}
        for u in user:
            require(isinstance(u, dict), "Each user item must be an object")
            if "reading" in u:
                selected = token(u, "reading")
                require(mode == "compare" and u.get("relation") == "incompatible"
                        and selected in all_ids and selected != u.get("maps_to") and selected not in variants,
                        "Identify the distinct requested reading of an incompatible test")
                variants.add(selected)
            if mode == "compare":
                relation = phrase(u, "relation")
                require(relation in ("equivalent", "narrower", "broader", "alternative", "additional",
                                     "incompatible", "unmapped"), "Compare each user condition by meaning")
                require((relation == "unmapped") == ("maps_to" not in u),
                        "Retain the relationship and the corresponding check or mark it unmapped")
            else:
                require("relation" not in u, "Only compare mode uses relationship labels")
        if variants:
            targets = {token(u, "maps_to") for u in user if u.get("relation") == "incompatible"}
            require(not variants.intersection(targets),
                    "Each competing reading needs a distinct test and an original condition")
            require(not any(set(r.get("after", [])) & (variants | targets) for r in rows),
                    "Resolve competing interpretations before using them as prerequisites")
    plan(packet, {}, requests(case))
    if user is not None:
        for item in user:
            token(item, "id")
            require(len(item["text"]) <= 3000, "Use a shorter individual checklist item")
            for path in item.get("evidence", []):
                require(set(path) <= case["sources"].keys(), "Declare each user-requested record")
                consumed.update(path)
    if mode == "only":
        mapped = {item.get("maps_to") for item in user}
        require(all(r["id"] in mapped for r in rows), "Only run checks explicitly mapped to the user's list")
        for r in rows:
            named = [item for item in user if item.get("maps_to") == r["id"]]
            allowed = [set(route) for item in named for route in item.get("evidence", [])]
            require(all(r["criterion"] == item.get("criterion") for item in named),
                    "Use the requested criterion exactly in list-only mode")
            require(all(any(k in path for path in allowed) for k in r["inputs"]),
                    "Only run the evidence routes requested on the user's list")
    # Unreferenced records cannot be silently used or opened.
    for key in reversed(lineage):
        if key in consumed:
            consumed.update(case["sources"][key].get("parents", []))
    require(consumed == set(case["sources"]), "Remove unused records from the run scope")
    design = design_hash(case, rows)
    if "prior" in case:
        require(mode == "compare", "Only compare mode accepts a prior plan")
        prior = case["prior"]
        valid_keys(prior, ["design_sha256", "record", "checks"])
        known(prior, "record")
        start = prior["checks"]
        require(type(start) is list and 0 < len(start) <= len(rows)
                and dump(rows[:len(start)]) == dump(start), "Preserve the frozen checks before adding any new ones")
        require(hexpin(prior["design_sha256"]) == design_hash(case, start),
                "The recorded and computed plan digests differ. Check for a changed file or incorrect digest")
        original = {row["id"] for row in start}
        require(all(set(r.get("after", [])) <= original for r in start), "An original check depends on a later addition")
        for item in user:
            if item.get("relation") == "additional":
                require(item["maps_to"] not in original, "Append an additional item to the frozen plan")
    return packet, design


def outline(case):
    packet, design = validate(case)
    require(case["mode"] == "delegate" and "user" not in case, "Freeze the initial design in delegate mode without a checklist")
    return {"claim": case["claim"], "design_sha256": design, "scope": case["scope"],
            "checks": case["checks"], "order": [x["check"]["id"] for x in plan(packet)["execution_order"]],
            "meaning": "First plan only. Record when and what the reviewer received before revealing another list."}
