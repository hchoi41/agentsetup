"""Check dependency, evidence and checklist coverage of a proposed verification plan."""
import re
from graphlib import CycleError, TopologicalSorter

from .compute import digest
from .io import dump, field, json_only, require, valid_keys, visible


def _names(items):
    require(isinstance(items, list) and all(visible(s) and s.isprintable() and s == s.strip()
                                          for s in items), "Expected a list of source or check IDs")
    require(len(items) == len(set(items)), "Duplicate ID in a single requirement")
    return items


def _paths(paths):
    require(isinstance(paths, list) and paths, "Supply at least one evidence route")
    result = set()
    for row in paths:
        require(_names(row), "An empty evidence route cannot establish a condition")
        key = frozenset(row)
        require(key not in result, "Duplicate evidence route")
        result.add(key)
    return result


def _coverage(paths, inventory):
    missing = [[name for name in route if name not in inventory] for route in paths]
    listed = [route for route, gaps in zip(paths, missing) if not gaps]
    return {"listed_routes": listed, "missing_any_one_route": [] if listed else sorted(missing, key=len)}


def _reconcile(ledger, items, inventory):
    """User procedures remain separate obligations even with an equivalent fact check."""
    require(isinstance(items, list), "Supply a list of user checks")
    used, mapped, pairs = set(), set(), []
    for item in items:
        valid_keys(item, ["id", "text"], ["maps_to", "criterion", "evidence"])
        name = field(item, "id")
        _names([name])
        require(name not in used, "Duplicate user ID " + name)
        used.add(name)
        require(visible(item["text"]), "Preserve the user's check")
        pair = {"relation": "user_only", "user": item, "user_coverage": None}
        if "criterion" in item:
            field(item, "criterion")
        if "evidence" in item:
            _paths(item["evidence"])
            pair["user_coverage"] = _coverage(item["evidence"], inventory)
        if "maps_to" in item:
            cid = field(item, "maps_to")
            require(cid in ledger, "Unknown mapped check " + cid)
            mapped.add(cid)
            row = ledger[cid]
            criteria = ("unspecified" if "criterion" not in item else
                        "same" if item["criterion"] == row["criterion"] else "different")
            paths = ("unspecified" if "evidence" not in item else
                     "same" if _paths(item["evidence"]) == _paths(row["evidence"]) else "different")
            pair.update(relation="mapped", check=cid, wording_same=item["text"] == row["question"],
                        criterion=criteria, evidence=paths)
        pairs.append(pair)
    return pairs + [{"relation": "agent_only", "check": cid} for cid in ledger if cid not in mapped]


def plan(packet, inventory=None, checklist=None, frozen_sha256=None):
    """Report available files, missing alternatives and ordering. Never issue a merits verdict."""
    json_only([packet, inventory, checklist])
    valid_keys(packet, ["claim", "scope", "checks"])
    field(packet, "claim")
    field(packet, "scope")
    pin = digest(dump(packet).encode("utf-8"))
    if frozen_sha256 is not None:
        require(isinstance(frozen_sha256, str) and re.fullmatch(r"[0-9a-fA-F]{64}", frozen_sha256),
                "Malformed frozen digest. Supply 64 hexadecimal digits")
        require(pin == frozen_sha256.lower(), "The proposed list differs from the frozen plan")
    if inventory is None:
        inventory = {}
    require(isinstance(inventory, dict), "The inventory maps source IDs to locations")
    for name in _names(list(inventory)):
        field(inventory, name)
    checks = packet["checks"]
    require(isinstance(checks, list) and checks, "Supply at least one testable check")
    ledger, prerequisites, sources = {}, {}, set()
    for row in checks:
        valid_keys(row, ["id", "question", "criterion", "evidence"], ["after"])
        cid = field(row, "id")
        _names([cid])
        require(cid not in ledger, "Duplicate check ID " + cid)
        field(row, "question")
        field(row, "criterion")
        for path in _paths(row["evidence"]):
            sources.update(path)
        ledger[cid] = row
        prerequisites[cid] = _names(row.get("after", []))
    for refs in prerequisites.values():
        require(set(refs) <= ledger.keys(), "Undefined dependency in " + ", ".join(refs))
    try:
        order = list(TopologicalSorter(prerequisites).static_order())
    except CycleError as e:
        raise ValueError("Circular claim dependency " + " -> ".join(e.args[1])) from e
    steps, unavailable = [], set()
    for cid in order:
        row = ledger[cid]
        coverage = _coverage(row["evidence"], inventory)
        blocked = [key for key in prerequisites[cid] if key in unavailable]
        if not coverage["listed_routes"] or blocked:
            unavailable.add(cid)
        steps.append({"check": row, **coverage, "blocked_by_prior_gaps": blocked})
    result = {"claim": packet["claim"], "scope": packet["scope"], "plan_sha256": pin,
              "pin_checked": frozen_sha256 is not None, "sources": inventory,
              "execution_order": steps, "checks_with_gaps": [c for c in order if c in unavailable],
              "meaning": "Planning only. A locator does not prove contents, completeness or independence."}
    if checklist is not None:
        pairs = _reconcile(ledger, checklist, inventory)
        result["comparison"] = pairs
        result["user_checks_with_gaps"] = []
        result["user_evidence_unspecified"] = []
        for x in pairs:
            if "user" not in x:
                continue
            if x["user_coverage"] is None:
                result["user_evidence_unspecified"].append(x["user"]["id"])
            else:
                for route in x["user"]["evidence"]:
                    sources.update(route)
                if not x["user_coverage"]["listed_routes"]:
                    result["user_checks_with_gaps"].append(x["user"]["id"])
        result["comparison_limit"] = ("Mapping uses supplied IDs. Review different wording, criteria and "
                                      "proof paths before merging. A digest cannot establish a blind review.")
    result["inventory_not_requested"] = sorted(inventory.keys() - sources)
    return result
