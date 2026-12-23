"""Historical, disjoint three-candidate pilot. No target-cohort labels or tasks."""

from argparse import ArgumentParser
from pathlib import Path
from itertools import combinations
from proximal_history import view, raw, KEY, PAIR, OLD, require, pd, np
from proximal_freeze import PUBLIC, seal, read_locked


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")["trial"]


def candidates(base):
    pool = []
    for i in OLD:
        root = base.parent / f"node{i}"
        t = view(base, i)
        x = raw(t).merge(
            pd.read_csv(base / "history" / f"y{i}.csv"), on=PAIR, validate="one_to_one"
        )
        a = (
            pd.read_csv(base / "history" / f"a{i}.csv")
            .query("side=='head'")
            .set_index(["seq", "track"])
        )
        v = read_locked(root / "trial", OLD[i].PUBLIC / "trial")["trial"]
        past = set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))
        for (s, k), d in x[x.ordered].groupby(["seq", "new"]):
            keys = {(s, j) for j in [k, *d.old]}
            if len(d) != 3 or keys & past:
                continue
            h = a.loc[s, k]
            r = d.iloc[0]
            thin = not h.matched and not h.weak_only and not h.nearby_ref
            if r.new_count == 1:
                kind = "isolated" if thin else "single"
            elif thin:
                kind = "weak"
            elif d.direct.any() and d.audit.eq("wrong").any():
                kind = "contrast"
            else:
                continue
            pool.append(
                dict(
                    node=i,
                    seq=s,
                    target=k,
                    others=d.sort_values(
                        ["score", "old"], ascending=[False, True]
                    ).old.tolist(),
                    kind=kind,
                    keys=keys,
                    rel=r.new_rel,
                    conf=r.new_conf,
                    peak=d.score.max(),
                    priority=(
                        r.new_rel + r.new_conf
                        if kind == "contrast"
                        else 2 - r.new_rel - r.new_conf
                    ),
                )
            )
    return pool


def select(base):
    pool = candidates(base)
    rng = np.random.default_rng(2202)
    # Match two groups before drawing the interface; protect all four trajectory IDs in each.
    quota = {"isolated": 2, "weak": 2, "single": 2, "contrast": 2}
    pairs = []
    for a, b in combinations(pool, 2):
        if a["kind"] != b["kind"] or a["keys"] & b["keys"]:
            continue
        cost = sum(abs(a[k] - b[k]) for k in ("rel", "conf", "peak")) + 1.5 * (
            a["seq"] != b["seq"]
        )
        pairs.append((cost - 0.35 * (a["priority"] + b["priority"]), a, b))
    taken = set()
    chosen = []
    for _ in range(2):
        for kind in quota:
            options = [
                q
                for q in pairs
                if q[1]["kind"] == kind and not (q[1]["keys"] | q[2]["keys"]) & taken
            ]
            require(bool(options), f"Missing pairs for {kind}")

            def adjusted(q):
                return q[0] + 0.5 * sum(
                    v["seq"] == q[1]["seq"] for p in chosen for v in p
                )

            _, a, b = min(options, key=adjusted)
            chosen.append([a, b])
            taken.update(a["keys"] | b["keys"])
    ordered = [chosen[k] for k in rng.permutation(len(chosen))]
    rows = []
    for m, duo in enumerate(ordered, 1):
        for side, j in enumerate(rng.permutation(2)):
            a = duo[j]
            for pos, other in enumerate(a["others"], 1):
                rows.append(
                    dict(
                        item=len(rows) + 1,
                        pair=m,
                        group=m * 2 - 1 + side,
                        position=pos,
                        node=a["node"],
                        kind=a["kind"],
                        seq=a["seq"],
                        target=a["target"],
                        other=other,
                    )
                )
    # Exactly four earlier groups in the adaptive arm, sampled after order is fixed.
    first = set(rng.choice(np.arange(1, 9), 4, replace=False))
    for z in rows:
        z["arm"] = (
            "adaptive" if (z["pair"] in first) == bool(z["group"] % 2) else "ordinary"
        )
    d = pd.DataFrame(rows)
    require(
        len(taken) == 64 and len(d) == 48 and d.seq.nunique() >= 3,
        "Disjoint group count",
    )
    return d


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    trial = select(a.base)
    print(trial.groupby(["seq", "kind"]).size())
    seal(dict(trial=trial), a.base / "trial")
