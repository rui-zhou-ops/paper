"""Evaluate frozen estimates on the original observation sets."""

from space10_fit import *
from space3_eval import evaluation, pair, decision, publish, bands, sites, SCOPE, quick


def durations(q):
    rows = []
    for site, g in sites(q[q.matched]):
        for band, h in bands(g, SCOPE):
            for group, keep in [
                ("short", h.duration < 1),
                ("medium", (h.duration >= 1) & (h.duration < 5)),
                ("long", h.duration >= 5),
                ("available", h.anchor_n > 0),
                ("none", h.anchor_n == 0),
            ]:
                z = h[keep]
                if not len(z):
                    continue
                for m in [
                    "K",
                    "J",
                    "W",
                    "Wbox",
                    "Wmove",
                    "Wraw",
                    "Wdirect",
                    "Whalf",
                    "WB",
                ]:
                    rows.append(
                        dict(
                            site=site,
                            band=band,
                            group=group,
                            paths=z.path.nunique(),
                            **quick(z, m, "K")
                        )
                    )
    return pd.DataFrame(rows)


def run(prior, out):
    guard(out)
    p = PUBLIC / "solver.json"
    assert json.loads(p.read_bytes())["positions"] == hashed(out / "positions.csv")
    d = read(out / "positions.csv")
    q = pair(d, prior, METHODS)
    save(out / "observations.csv", q)
    t = evaluation(q, d, METHODS, "K", METHODS)
    t["durations"] = durations(q)
    a = t["position"]
    b = a[(a.band == "120+") & (a.site != "all")].pivot(
        index="site", columns="method", values="mean"
    )
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(p),
            references=hashed(prior / "observations.csv"),
            primary="W",
            baseline="K",
            decision={b: decision(t, "W", b) for b in BASE if b != "KB"},
            far_sites=bool((b.W <= b.K).all()),
            bounded=decision(t, "WB", "KB"),
        ),
    )
    print(b.T.round(4))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
