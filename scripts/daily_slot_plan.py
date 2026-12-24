"""Offline joint-slot planner prototype. Caller must persist one immutable plan before jobs start.

Not wired to either production workflow. The eligible inputs must have already passed
format-specific source, status, asset, and response checks. Plans never authorize a publish.
"""
from itertools import product
from content_receipts import canonical_camp, order_new_destinations, already_published, receipt_day

FORMATS = ("reel", "carousel")

def allocate_plan(day, rows, eligible):
    orders = {}
    for fmt in FORMATS:
        orders[fmt] = ([] if already_published(rows, fmt, day) else
                       order_new_destinations(list(dict.fromkeys(eligible.get(fmt, ()))), rows, day))
    valid = [(r, c) for r, c in product(orders["reel"] + [None], orders["carousel"] + [None])
             if r is None or c is None or canonical_camp(r) != canonical_camp(c)]
    # Maximize complete slots before preferred ranks, preserving deterministic ties.
    def cost(pair):
        return (-sum(x is not None for x in pair),
                sum(orders[f].index(x) if x is not None else len(orders[f]) for f,x in zip(FORMATS,pair)))
    best = min(valid,key=cost)
    return {"date": day.isoformat(), "assignments": dict(zip(FORMATS,best))}

def reserved_destination(plan, fmt, rows, day):
    """Use immutable daily plan even if the other format's receipt is late.
    Refresh receipts before use; if a manual/legacy post has collided, skip instead of replanning.
    """
    if plan.get("date") != day.isoformat() or fmt not in FORMATS or already_published(rows,fmt,day):
        return None
    assignments = plan.get("assignments", {})
    camp = assignments.get(fmt)
    if not camp:
        return None
    other = assignments.get("carousel" if fmt == "reel" else "reel")
    if other and canonical_camp(camp) == canonical_camp(other):
        raise ValueError("Conflicting reservations")
    if camp not in order_new_destinations([camp],rows,day):
        return None
    return camp
