"""Node 15. Directed path packing and human priority packing on the residual graph."""

from itertools import combinations
from collections import defaultdict

from strata import pd, np, require, PUBLIC, EVENT, PAIR
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

SCENARIOS = {
    "primary": ("mixed", 20),
    "small": ("mixed", 10),
    "large": ("mixed", 30),
    "full": ("full", 20),
    "staged": ("staged", 20),
}
POLICIES = ("joint", "singles", "low_score", "equal_price", "no_bonus")
PATHS = ("path", "identity_only", "greedy", "matched15")


def packing(slots, cost, cap, gains):
    """One use per slot, one aggregate budget. Costs may be signed for risk."""
    n = len(gains)
    require(
        n == len(cost) == len(slots)
        and cap >= 0
        and np.isfinite(gains).all()
        and np.isfinite(cost).all(),
        "Invalid packing",
    )
    if not n:
        return np.array([], int)
    codes = {}
    r, c = [], []
    for j, group in enumerate(slots):
        for name in group:
            r.append(codes.setdefault(name, len(codes)))
            c.append(j)
    matrix = csc_matrix(
        (np.r_[np.ones(len(r)), cost], (r + [len(codes)] * n, c + list(range(n)))),
        shape=(len(codes) + 1, n),
    )
    upper = np.r_[np.ones(len(codes)), cap]
    sol = milp(
        -np.asarray(gains, float),
        integrality=1,
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, -np.inf, upper),
        options={"mip_rel_gap": 0},
    )
    require(
        sol.success and (matrix @ np.rint(sol.x) <= upper + 1e-7).all(),
        "Packing failed",
    )
    return np.flatnonzero(sol.x > 0.5)


def prepare(edges, spans):
    require("audit" not in edges and not edges.duplicated(PAIR).any(), "Bad graph")
    g = edges.copy()
    meta = {(r.seq, r.track): r for r in spans.itertuples()}
    live = []
    for r in g.itertuples():
        a, b = meta[r.seq, r.old], meta[r.seq, r.new]
        require(r.start == b.first, "Misaligned event")
        live.append(0 <= b.first - a.last - 1 <= 30 and b.length >= 3)
    g["live"] = live
    # A resolved return has probability one. A too-short new track is unconfirmed.
    g.loc[~g.live, "p"] = 0.0
    g.loc[~g.live, "bad"] = [
        float(meta[r.seq, r.old].last >= r.start) for r in g[~g.live].itertuples()
    ]
    outgoing = defaultdict(dict)
    for r in g[g.live].itertuples():
        outgoing[r.seq, r.old][r.new] = r.p

    def bridge(s, i, j):
        return max(
            (
                min(p, outgoing.get((s, k), {}).get(j, 0.0))
                for k, p in outgoing[s, i].items()
            ),
            default=0.0,
        )

    g["bridge"] = [
        bridge(r.seq, r.old, r.new) if r.live else 0.0 for r in g.itertuples()
    ]
    g["g"] = (1 - g.p + g.bridge).clip(upper=1.0)
    return g


def choose(v, method):
    require(v.seq.nunique() <= 1 and "audit" not in v, "Expected unlabeled video")
    risk = 1 - v.p if method == "identity_only" else v.g
    ok = v.live & (risk <= 0.20)
    d = v[ok].assign(limit=risk[ok]).sort_values(["limit", "start", "new", "old"])
    if method == "greedy":
        used_in, used_out = set(), set()
        excess = 0.0
        ids = []
        for r in d.itertuples():
            if r.new in used_in or r.old in used_out or excess + r.limit - 0.10 > 1e-10:
                continue
            ids.append(r.Index)
            used_in.add(r.new)
            used_out.add(r.old)
            excess += r.limit - 0.10
        return d.loc[ids]
    slots = [(("from", r.old), ("to", r.new)) for r in d.itertuples()]
    risk = d.limit.to_numpy()
    # The total secondary penalty is strictly smaller than one edge.
    return d.iloc[packing(slots, risk - 0.10, 0, len(d) + 1 - risk)]


def decisions(g, pool):
    out = []
    for seq, v in g.groupby("seq"):
        for m in PATHS[:-1]:
            d = choose(v, m)
            if m == "path":
                size = len(d)
            out.append(d[PAIR].assign(method=m))
        # Preserve score order and one edge per endpoint. Fill beyond the legacy
        # eligibility threshold only if necessary for an equal-volume comparison.
        s = pool[pool.seq.eq(seq) & pool.role.ne("C")].head(size)
        require(len(s) == size, "Insufficient score controls")
        out.append(s[PAIR].assign(method="matched15"))
    return pd.concat(out, ignore_index=True)


def options(pool, g, spans, auto):
    chosen = auto[auto.method == "path"]
    unused = ~pd.MultiIndex.from_frame(pool[EVENT]).isin(
        pd.MultiIndex.from_frame(chosen[EVENT])
    )
    m = pool.loc[unused, PAIR + ["score"]].merge(
        g[PAIR + ["p", "bad"]], on=PAIR, validate="one_to_one"
    )
    require(len(m) + len(chosen) == len(pool), "Residual events lost")
    meta = {(r.seq, r.track): r for r in spans.itertuples()}
    jobs = []
    for (s, i), v in m.groupby(["seq", "old"]):
        rows = list(v.sort_values(["start", "new"]).itertuples())
        for a in rows:
            jobs.append(
                (s, i, a.new, -1, "L" if a.score < 0.25 else "H", a.bad, 0.0, a.score)
            )
        for a, b in combinations(rows, 2):
            if meta[s, i].last < a.start and meta[s, a.new].last < b.start:
                jobs.append(
                    (
                        s,
                        i,
                        a.new,
                        b.new,
                        "C",
                        a.bad + b.bad,
                        a.p * b.p,
                        min(a.score, b.score),
                    )
                )
    return pd.DataFrame(
        jobs, columns=["seq", "old", "a", "b", "role", "issue", "dual", "score"]
    )


def prices(arm):
    # Use integer units of 1/12 millisecond from the public grouped timing table.
    t = pd.read_csv(PUBLIC / "timing/paired.csv").set_index("role").loc[["C", "L", "H"]]
    require(t.pairs.eq(6).all(), "Unexpected pilot")
    seconds = t.full_s + t.staged_s if arm == "mixed" else 2 * t[arm + "_s"]
    return (seconds * 1000).round().astype(int).to_dict()


def members(r):
    return (r.old, r.a, r.b) if r.b != -1 else (r.old, r.a)


def queue(v, policy, cap):
    require(v.seq.nunique() == 1 and "audit" not in v, "Expected unlabeled jobs")
    if policy == "singles":
        v = v[v.b == -1]
    gain = v.issue if policy == "no_bonus" else v.issue + v.dual
    if policy in ("low_score", "equal_price"):
        # Rank ignoring price, but charge actual estimated seconds on selection.
        order = v.score if policy == "low_score" else -gain
        chosen = []
        used = set()
        for r in v.loc[order.sort_values(kind="stable").index].itertuples():
            keys = members(r)
            if not used.intersection(keys) and r.cost <= cap:
                used.update(keys)
                cap -= r.cost
                chosen.append(r.Index)
        return v.loc[chosen]
    slots = [members(r) for r in v.itertuples()]
    return v.iloc[packing(slots, v.cost.to_numpy(), cap, gain.to_numpy())]


def schedules(jobs):
    output = []
    for _, v in jobs.groupby("seq"):
        for scenario, (arm, percent) in SCENARIOS.items():
            d = v.assign(cost=v.role.map(prices(arm)))
            cap = int(d.loc[d.b == -1, "cost"].sum()) * percent // 100
            for policy in POLICIES:
                q = queue(d, policy, cap)
                output.append(q.assign(method=policy, scenario=scenario, cap=cap))
    return pd.concat(output, ignore_index=True)
