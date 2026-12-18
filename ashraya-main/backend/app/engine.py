"""Rule-based decision engine. Deterministic allocation maths only; no fake AI."""
URG = {"low": 1, "medium": 2, "high": 3, "critical": 4}

def _alloc_urgency(needs, supply):
    out = {n["loc"]: 0 for n in needs}
    for n in sorted(needs, key=lambda n: (-int(n["life"]), -n["urgency"], -n["remaining"])):
        q = min(n["remaining"], supply); out[n["loc"]] = q; supply -= q
    return out

def _alloc_mincov(needs, supply):  # progressive filling: equal shares capped at need
    out = {n["loc"]: 0 for n in needs}; open_ = list(needs)
    while supply > 0 and open_:
        share = max(1, supply // len(open_)); nxt = []
        for n in open_:
            q = min(share, n["remaining"] - out[n["loc"]], supply); out[n["loc"]] += q; supply -= q
            if out[n["loc"]] < n["remaining"]: nxt.append(n)
        open_ = nxt
    return out

def _alloc_balanced(needs, supply):
    out = {n["loc"]: 0 for n in needs}
    for n in sorted([n for n in needs if n["life"]], key=lambda n: -n["urgency"]):  # life-threatening protected first
        q = min(n["remaining"], supply); out[n["loc"]] = q; supply -= q
    rest = [n for n in needs if not n["life"] and n["remaining"] > 0]
    if rest and supply > 0:
        mx_r = max(n["remaining"] for n in rest); mx_w = max([n["wait_h"] for n in rest] + [1])
        for n in rest: n["score"] = 0.5 * n["urgency"] / 4 + 0.3 * n["remaining"] / mx_r + 0.2 * n["wait_h"] / mx_w
        tot = sum(n["score"] for n in rest); budget = supply
        for n in sorted(rest, key=lambda n: -n["score"]):
            q = min(n["remaining"], int(budget * n["score"] / tot), supply); out[n["loc"]] = q; supply -= q
        for n in sorted(rest, key=lambda n: -n["score"]):  # rounding leftovers
            q = min(n["remaining"] - out[n["loc"]], supply); out[n["loc"]] += q; supply -= q
    return out

STRATS = {"urgency": _alloc_urgency, "min_coverage": _alloc_mincov, "balanced": _alloc_balanced}
LABELS = {"urgency": "Urgency-First", "min_coverage": "Minimum-Coverage", "balanced": "Balanced"}
TRADEOFF = {
    "urgency": "Fully serves life-threatening and urgent needs first; lower-priority villages may receive nothing.",
    "min_coverage": "Spreads supply so more villages get something, but critical needs may stay partly unmet.",
    "balanced": "Protects life-threatening needs, then weighs urgency (50%), shortage (30%) and waiting time (20%).",
}

def run(strategy, needs, supply, capacity=None, blocked=(), held=()):
    reach = [dict(n) for n in needs if n["loc"] not in blocked and n["remaining"] > 0]
    eff = min(supply, capacity) if capacity is not None else supply
    alloc = STRATS[strategy](reach, max(0, eff))
    for n in needs: alloc.setdefault(n["loc"], 0)
    for l in held: alloc[l] = 0  # delayed: not counted as received
    rows, tot = [], 0
    for n in needs:
        a = alloc[n["loc"]]; tot += a
        rows.append({"loc": n["loc"], "name": n["name"], "need": n["remaining"], "alloc": a, "left": n["remaining"] - a,
                     "life": n["life"], "urgency": n["urgency"],
                     "note": "road blocked" if n["loc"] in blocked else ("delivery delayed" if n["loc"] in held else "")})
    return {"strategy": strategy, "label": LABELS[strategy], "supply": supply, "effective_supply": eff, "allocated": tot,
            "supply_left": supply - tot, "locations_served": sum(1 for r in rows if r["alloc"] > 0),
            "critical_addressed": sum(1 for r in rows if r["life"] and r["need"] > 0 and r["alloc"] >= r["need"]),
            "critical_total": sum(1 for r in rows if r["life"] and r["need"] > 0),
            "unmet": sum(r["left"] for r in rows), "rows": rows, "tradeoff": TRADEOFF[strategy]}

def diff(a, b):
    am = {r["loc"]: r for r in a["rows"]}; ch = []
    for r in b["rows"]:
        o = am[r["loc"]]
        if o["alloc"] != r["alloc"]:
            ch.append({"name": r["name"], "before": o["alloc"], "after": r["alloc"], "delta": r["alloc"] - o["alloc"], "note": r["note"]})
    return ch
