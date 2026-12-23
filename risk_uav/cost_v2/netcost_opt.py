"""Development decisions. No labels in any edge sent to the solver."""

from paths_opt import packing, prepare
from proximal_history import best, EVENT
from netcost_data import pd, np, require, PAIR

# names, probabilities, objective, allowed subset, predicted risk limit, extra QA, return cost in pages
OPTIONS = [
    ("raw", "raw", "count", None, 0.10, 0, 1),
    ("platt", "platt", "count", None, 0.10, 0, 1),
    ("count", "scene", "count", None, 0.10, 0, 1),
    ("time", "scene", "time", None, 0.10, 0, 1),
    ("net", "scene", "net", None, 0.10, 0, 1),
    ("fixed_cal", "scene", "net", "fixed_cal", 0.10, 0, 1),
    ("score_cal", "scene", "net", "simple_cal", 0.10, 0, 1),
    ("qa2", "scene", "net", None, 0.10, 2, 1),
    ("redo2", "scene", "net", None, 0.10, 0, 2),
    ("redo4", "scene", "net", None, 0.10, 0, 4),
    ("equal_cost", "scene", "equal", None, 0.10, 0, 1),
]
GRID = (0.025, 0.05, 0.075, 0.125, 0.15, 0.20, 0.25, 0.30)
OPTIONS += [(f"frontier_{round(p*1000)}", "scene", "net", None, p, 0, 1) for p in GRID]


def graphs(t, x, clock):
    require("audit" not in x and "seconds" not in clock, "Scoring data at optimizer")
    # Use one common starting-page price for every predecessor of an event.
    z = best(x, "raw")[PAIR].merge(clock, on=PAIR, validate="one_to_one")
    fees = z[EVENT + ["gamma", "mean"]].rename(
        columns={"gamma": "seconds", "mean": "flat"}
    )
    graphs = {}
    for name in ("raw", "platt", "scene"):
        g = prepare(x[PAIR].assign(p=x[name], bad=1 - x[name]), t["spans"])
        require(g.live.all(), "Invalid span")
        u = g.loc[g.p.ge(0.50) & g.bridge.lt(0.50)].copy()
        u["fixed_cal"] = x.loc[u.index, "fixed_cal"]
        u["simple_cal"] = x.loc[u.index, "simple_cal"]
        graphs[name] = u.merge(fees, on=EVENT, validate="many_to_one")
        require(len(u) == len(graphs[name]), "Missing estimate")
    return graphs


def solve(d, mode, budget, extra, redo):
    require(
        "audit" not in d and "direct" not in d and d.seq.nunique() == 1, "Bad inputs"
    )
    p = d.p.to_numpy()
    if mode == "count":
        gain = 1 + p / (1 + len(p))
    elif mode == "time":
        gain = d.seconds.to_numpy()
    else:
        value = d["flat" if mode == "equal" else "seconds"].to_numpy()
        gain = value * (1 - redo * (1 - p)) - extra
    # Even a low-value edge may release risk budget for another edge.
    slots = [[("head", r.new), ("tail", r.old)] for r in d.itertuples()]
    ids = packing(slots, 1 - p - budget, 0, gain)
    pick = d.iloc[ids]
    require(
        not pick.new.duplicated().any()
        and not pick.old.duplicated().any()
        and (
            not len(pick)
            or (
                1 - pick.p.mean() <= budget + 1e-7
                and pick.p.ge(0.50).all()
                and pick.bridge.lt(0.50).all()
            )
        ),
        "Constraint error",
    )
    return pick


def allocate(t, x, clock):
    full = graphs(t, x, clock)
    result = []
    for name, prob, mode, allowed, budget, extra, redo in OPTIONS:
        d = full[prob]
        if allowed:
            d = d[d[allowed]]
        for _, v in d.groupby("seq"):
            z = solve(v, mode, budget, extra, redo)
            if len(z):
                result.append(z[PAIR + ["p", "seconds"]].assign(method=name))
    return (
        pd.concat(result, ignore_index=True)
        if result
        else pd.DataFrame(columns=PAIR + ["p", "seconds", "method"])
    )
