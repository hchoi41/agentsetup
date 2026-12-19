"""Choose source sets for evidence coverage. File cost cannot predict a decision."""
from .io import require, visible


def coverage(options, costs, *, max_states=4096, max_work=250000):
    """Each question needs any one route. Each route needs all its named sources.

    An empty list of routes requires judgment or a different source. It is
    reported separately. An empty route already has coverage. Inputs are
    bounded by the case reader. A bounded fallback reports a feasible set only.
    """
    require(isinstance(options, dict) and isinstance(costs, dict), "Expected source routes and costs")
    require(all(visible(k) and type(v) is int and 0 <= v <= 10**9 for k, v in costs.items()),
            "Each retrieval cost must be a non-negative whole number up to one billion")
    paths, manual = {}, []
    for name, routes in options.items():
        require(visible(name) and isinstance(routes, list), "Supply alternative routes per question")
        if not routes:
            manual.append(name)
            continue
        for route in routes:
            require(isinstance(route, list) and all(visible(x) and x in costs for x in route),
                    "Supply a retrieval cost for each missing source")
        if [] not in routes:
            paths[name] = {frozenset(r) for r in routes}

    def rank(s):
        return sum(costs[k] for k in s), len(s), sorted(s)

    ordered = sorted(paths, key=lambda k: (len(paths[k]), k))
    frontier = {frozenset()}
    exact, work = True, 0
    for key in ordered:
        work += len(frontier)*len(paths[key])
        if work > max_work:
            exact = False
            break
        pool = {s | r for s in frontier for r in paths[key]}
        if len(pool) > max_states:
            exact = False
            break
        # Any extension of a superset is at least as expensive as extending its subset.
        frontier = set()
        for s in sorted(pool, key=rank):
            work += len(frontier)
            if work > max_work:
                exact = False
                break
            if not any(u <= s for u in frontier):
                frontier.add(s)
        if not exact:
            break
    if exact:
        chosen = min(frontier, key=rank)
    else:
        chosen = frozenset()
        for key in ordered:
            chosen |= min(paths[key], key=lambda r: (rank(r - chosen), sorted(r)))
    require(all(any(r <= chosen for r in group) for group in paths.values()),
            "Incomplete evidence retrieval plan")
    uses = {k: min((sorted(r) for r in group if r <= chosen), key=lambda r: rank(set(r)))
            for k, group in paths.items()}
    first = sorted(chosen, key=lambda x: (-sum(x in r for r in uses.values()), costs[x], x))
    return {"sources": first, "total": rank(chosen)[0], "optimal": exact, "selected_routes": uses,
            "unpriced_questions": manual,
            "limit": ("Minimum cost for the listed retrieval routes only." if exact else
                      "Search limit reached. Feasible set only, minimum unknown.")
                     + " Coverage cannot establish what the records say or settle unpriced questions."}
