"""25L. Open only frozen decisions for outcome joins. All exports are aggregates."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from scipy.special import expit

from capacity import LIMIT, check, profile
from scene25_eval import calibration, save
from select25_fit import PAIR, data, source
from select25_freeze import KEY, read_scores, roster
from select25_opt import ARMS, MODELS, frozen, price, spec


def groups(d):
    yield "all", d
    yield from d.groupby("node")


def inputs(k, run):
    s = read_scores(run / "fit/scores.csv")
    mask = read_scores(run / "sealed/decisions.csv")
    v = data(k)
    check(v[KEY].equals(s[KEY]) and s[KEY].equals(mask[KEY]), "Label alignment")
    return v, s, mask


def metrics(v, p):
    check(p.index.equals(v.index), "Index")
    return {
        "auto": len(v),
        "failed": int((~v.strict_ok).sum()),
        "unknown": int(v.audit.eq("unknown").sum()),
        "wrong": int(v.audit.eq("wrong").sum()),
        "returns": int(v.audit.eq("returns").sum()),
        "skip": int(v.skipped.sum()),
        "direct": int(v.direct.sum()),
        "risk": (~v.strict_ok).mean(),
        "predicted_loss": 1 - p.mean(),
        "expected_direct": p.sum(),
        "observed_loss": 1 - v.direct.mean(),
        "brier": ((p - v.direct.astype(int)) ** 2).mean(),
    }


def outcomes(v, s, mask, quotas, r, rows):
    # Actual minimum strict and unknown counts become available after sealing.
    curves = {}
    for seq, u in s.groupby("seq"):
        labels = v.loc[u.index]
        pairs = {(x.old, x.new): x.Index for x in labels.itertuples()}
        for m in MODELS:
            w = frozen({e: expit(u.at[ix, m]) for e, ix in pairs.items()})
            curves[m, seq] = (
                profile({e: int(not labels.at[pairs[e], "strict_ok"]) for e in w}),
                profile({e: int(labels.at[pairs[e], "audit"] == "unknown") for e in w}),
            )
    for m in ARMS:
        model, _ = spec(m)
        p = expit(s[model])
        chosen = mask[m]
        lookup = quotas[quotas.method.eq(m)].set_index("seq")
        for a in r.itertuples():
            ix = v.index[chosen & v.seq.eq(a.seq)]
            d = v.loc[ix]
            n = len(ix)
            check(
                n == lookup.at[a.seq, "auto"]
                and n == d.old.nunique() == d.new.nunique()
                and sum(map(price, p.loc[ix])) <= n * LIMIT,
                "Frozen choices",
            )
            strict, unk = curves.get((model, a.seq), ([0], [0]))
            rows["video"].append(
                dict(
                    node=a.node,
                    seq=a.seq,
                    method=m,
                    events=a.events,
                    fixed=a.fixed,
                    frozen=lookup.at[a.seq, "frozen"],
                    cap=lookup.at[a.seq, "cap"],
                    floor_strict=strict[n],
                    floor_unknown=unk[n],
                    manual=a.events - n,
                    **metrics(d, p.loc[ix]),
                )
            )
        for node, batch in groups(r):
            ix = v.index[chosen & v.seq.isin(batch.seq)]
            d = v.loc[ix]
            n = len(ix)
            fixed = int(batch.fixed.sum())
            parts = [
                z
                for z in rows["video"]
                if z["method"] == m and z["seq"] in set(batch.seq)
            ]
            res = metrics(d, p.loc[ix])
            rows["summary"].append(
                dict(
                    node=node,
                    method=m,
                    events=batch.events.sum(),
                    fixed=fixed,
                    manual=batch.events.sum() - n,
                    vs_fixed=n - fixed,
                    cap=sum(g["cap"] for g in parts),
                    active=sum(g["auto"] > 0 for g in parts),
                    largest=max(g["auto"] for g in parts),
                    floor_strict=sum(g["floor_strict"] for g in parts),
                    floor_unknown=sum(g["floor_unknown"] for g in parts),
                    **res,
                    passes=n > fixed and 10 * res["failed"] <= n,
                )
            )


def selection(v, s, mask, rows):
    for node, d in groups(v):
        for pre, post in (
            ("base", "P"),
            ("R", "RP"),
            ("S", "SP"),
            ("RS", "RSP"),
            ("RS", "RSI"),
        ):
            original = mask.loc[d.index, pre]
            final = mask.loc[d.index, post]
            a = expit(s.loc[d.index, pre])
            b = expit(s.loc[d.index, post])
            for step, p, who in [
                ("initial", a, original),
                ("repriced", b, original),
                ("selected", b, final),
                ("lost", b, original & ~final),
                ("added", b, final & ~original),
            ]:
                rows["selection"].append(
                    dict(node=node, model=post, stage=step, **metrics(d[who], p[who]))
                )
            rows["tails"].append(
                {
                    "node": node,
                    "model": post,
                    "initial_high": a.ge(0.9).sum(),
                    "final_high": b.ge(0.9).sum(),
                    "initial_max": a.max(),
                    "final_max": b.max(),
                    "before_half": a.ge(0.5).sum(),
                    "after_half": b.ge(0.5).sum(),
                    "cameras_before": a.groupby(d.seq).max().ge(0.9).sum(),
                    "cameras_after": b.groupby(d.seq).max().ge(0.9).sum(),
                }
            )


def mechanisms(v, s, k, rows):
    old = source(k, "scores")
    check(old[PAIR].equals(v[PAIR]), "K alignment")
    probs = {"K_EAM": old.EAM, "K_ESAM": old.ESAM, **{m: expit(s[m]) for m in MODELS}}
    for node, d in groups(v):
        for m, p in probs.items():
            p = p.loc[d.index]
            for label, z in [("all", p), ("high", p[p >= 0.9])]:
                w = d.loc[z.index]
                rows["calibration"].append(
                    dict(
                        node=node,
                        model=m,
                        level=label,
                        **calibration(z, w.direct),
                        unknown=w.audit.eq("unknown").sum(),
                        wrong=w.audit.eq("wrong").sum(),
                        skip=w.skipped.sum(),
                    )
                )
        for pre, post in [
            ("K_EAM", "K_ESAM"),
            ("base", "S"),
            ("base", "R"),
            ("base", "RS"),
            ("RS", "RSP"),
        ]:
            a = probs[pre].loc[d.index]
            b = probs[post].loc[d.index]
            for label, use in [
                ("kept", (a >= 0.9) & (b >= 0.9)),
                ("entered", (a < 0.9) & (b >= 0.9)),
                ("exited", (a >= 0.9) & (b < 0.9)),
                ("high", b >= 0.9),
            ]:
                w = d[use]
                rows["transitions"].append(
                    dict(
                        node=node,
                        before=pre,
                        after=post,
                        group=label,
                        old_expected=a[use].sum(),
                        both_missing=(~w.o_ok & ~w.n_ok).sum(),
                        **metrics(w, b[use]),
                    )
                )
        for m in ("K_ESAM", "base", "RS", "RSP"):
            p = probs[m].loc[d.index]
            high = p >= 0.9
            for name, z in [
                ("border", d.boundary < 0.25),
                ("weak", d.weak < 0.5),
                ("multi", d.in_degree > 1),
                ("low_support", s.loc[d.index, "q"] < 0.9),
            ]:
                for flag in (False, True):
                    use = high & z.eq(flag)
                    w = d[use]
                    rows["strata"].append(
                        dict(
                            node=node,
                            model=m,
                            signal=name,
                            flag=int(flag),
                            cameras=w.seq.nunique(),
                            both_missing=(~w.o_ok & ~w.n_ok).sum(),
                            **metrics(w, p[use]),
                        )
                    )
        if node == "all":
            for seq, w in d.groupby("seq"):
                a = old.EAM.loc[w.index]
                b = old.ESAM.loc[w.index]
                entry = (a < 0.9) & (b >= 0.9)
                rows["hotspots"].append(
                    dict(
                        node=w.node.iloc[0],
                        seq=seq,
                        n=len(w),
                        entered=entry.sum(),
                        entered_failed=(~w.strict_ok & entry).sum(),
                        **metrics(w[b >= 0.9], b[b >= 0.9]),
                    )
                )


def run(k, run):
    v, s, mask = inputs(k, run)
    rows = defaultdict(list)
    quotas = read_scores(run / "sealed/quotas.csv")
    outcomes(v, s, mask, quotas, roster(), rows)
    selection(v, s, mask, rows)
    mechanisms(v, s, k, rows)
    save(rows, run / "report")
    for f in ("fit/calibrators", "sealed/curves"):
        path = run / (f + ".csv")
        read_scores(path)
        (run / "report" / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    run(a.k, a.run)
