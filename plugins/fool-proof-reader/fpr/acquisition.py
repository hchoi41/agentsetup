"""Price distinct missing records. Keep incomplete route quotes visible without adding shared costs."""
from itertools import islice, product
from math import prod

from .coverage import coverage
from .io import require, valid_keys


def quotes(case):
    result = {}
    rows = case.get("estimates", [])
    require(isinstance(rows, list) and len(rows) <= 128, "Supply at most 128 route estimates")
    for item in rows:
        valid_keys(item, ["sources", "minutes"])
        ids, estimate = item["sources"], item["minutes"]
        require(isinstance(ids, list) and ids and all(isinstance(k, str) and k in case["sources"] for k in ids)
                and len(ids) == len(set(ids)), "Identify the distinct sources included in an estimate")
        bundle = tuple(sorted(ids))
        require(bundle not in result and type(estimate) is int and 0 <= estimate <= 10**9,
                "Use one nonnegative whole-minute estimate per distinct source bundle")
        result[bundle] = estimate
    return result


def choose(options, case, store):
    prices = {k: v.get("cost") for k, v in store.records.items()}
    bundles = quotes(case)
    paths = {k: sorted({tuple(sorted(v)) for v in routes}) for k, routes in options.items() if routes}
    relevant = {s for routes in paths.values() for ids in routes for s in ids}
    unknown = sorted(k for k in relevant if prices[k] is None)
    if not unknown:
        result = coverage(options, {k: v for k, v in prices.items() if v is not None})
        result.update(unknown_costs=[], estimates=[], combinations=[], truncated=False)
        return result

    # Bound enumeration explicitly. An incomplete quote can never prove a cheapest route.
    combinations = []
    rows = list(paths.values())
    cap = 64
    for picked in islice(product(*rows), cap):
        union = tuple(sorted({k for route in picked for k in route}))
        options_chosen = {k: list(v) for k, v in zip(paths, picked)}
        exact = all(prices[k] is not None for k in union)
        combinations.append({"sources": list(union), "routes": options_chosen,
                             "minutes": sum(prices[k] for k in union) if exact else None,
                             "bundle_estimate": bundles.get(union),
                             "unpriced": [k for k in union if prices[k] is None]})
    estimates = [{"sources": list(ids), "minutes": v} for ids, v in sorted(bundles.items()) if set(ids) <= relevant]
    return {"sources": [], "total": None, "optimal": False, "selected_routes": {},
            "unpriced_questions": sorted(k for k, v in options.items() if not v),
            "unknown_costs": unknown, "estimates": estimates,
            "combinations": combinations, "truncated": prod(map(len, rows)) > cap,
            "limit": ("Per-source prices are missing. Compare the listed routes and obtain the missing costs. "
                      "Do not add overlapping bundle estimates. No minimum is established.")}
