"""Count identified and missed errors without changing predictions or reference pairs."""

from space11_rank import *
from space3_eval import sites


def run(prior, out):
    guard(out)
    solver = PUBLIC / "solver.json"
    assert hashed(out / "scores.csv") == json.loads(solver.read_bytes())["scores"]
    d = read(out / "scores.csv")
    ref = read(prior / "observations.csv", usecols=KEY + ["matched", "X", "tx", "ty"])
    assert len(ref) == 72525 and set(ref.site) == set(DEV)
    d = d.merge(ref[ref.matched], on=KEY, how="left", validate="one_to_one")
    d["error"] = norm(xy(d, "K") - d[["tx", "ty"]].to_numpy())
    d["nseq"] = d.groupby("seq").seq.transform("size")
    assert (
        d.error.notna().sum() == 58946
        and (d.error > 10).sum() == 302
        and (d.error > 20).sum() == 99
    )
    count = []
    rows = []
    for site, g in sites(d):
        for pct in LEVELS:
            for m in METHODS:
                flagged = g[m + "_rank"] <= g.nseq * pct // 100
                assert flagged.sum() == (g.groupby("seq").size() * pct // 100).sum()
                count.append(
                    dict(
                        site=site,
                        method=m,
                        pct=pct,
                        pred=len(g),
                        flags=flagged.sum(),
                        paired=(flagged & g.error.notna()).sum(),
                        unknown=(flagged & g.error.isna()).sum(),
                    )
                )
                for band, sel in [("all", g.error.notna()), ("120+", g.X >= 120)]:
                    bad = sel & (g.error > 10)
                    worst = sel & (g.error > 20)
                    found = flagged & bad
                    found20 = flagged & worst
                    rows.append(
                        dict(
                            site=site,
                            pct=pct,
                            method=m,
                            band=band,
                            n=sel.sum(),
                            checked=(sel & flagged).sum(),
                            over=bad.sum(),
                            caught=found.sum(),
                            miss=(bad & ~flagged).sum(),
                            over20=worst.sum(),
                            caught20=found20.sum(),
                            miss20=(worst & ~flagged).sum(),
                            paths=g.loc[bad, "path"].nunique(),
                            any_path=g.loc[found, "path"].nunique(),
                            missed_paths=g.loc[bad & ~flagged, "path"].nunique(),
                            max_all=g.loc[sel, "error"].max(),
                            max_unflagged=g.loc[sel & ~flagged, "error"].max(),
                        )
                    )
    data = pd.DataFrame(rows)
    flags = pd.DataFrame(count)
    tab = data[(data.pct == 10) & (data.band == "all")].set_index(["site", "method"])
    report = {}
    for m in ["E3", "distance"]:
        crit = dict(
            over=bool(tab.loc[("all", "C"), "caught"] > tab.loc[("all", m), "caught"]),
            sites=all(
                tab.loc[(s, "C"), "caught"] >= tab.loc[(s, m), "caught"] for s in DEV
            ),
            over20=bool(
                tab.loc[("all", "C"), "caught20"] >= tab.loc[("all", m), "caught20"]
            ),
        )
        report[m] = dict(**crit, passed=all(crit.values()))
    save(PUBLIC / "events.csv", data)
    save(PUBLIC / "flags.csv", flags)
    save(
        PUBLIC / "receipt.json",
        dict(
            tables={k: hashed(PUBLIC / (k + ".csv")) for k in ["events", "flags"]},
            solver=hashed(solver),
            references=hashed(prior / "observations.csv"),
            decision=report,
        ),
    )
    print(tab.loc["all"].round(2).to_string())
    print(tab.caught.unstack())
    print(report)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
