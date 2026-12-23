"""Verified active time and link quality for the complete node 25 experiment."""

from argparse import ArgumentParser
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from expanded_eval import scored, write
from expanded_trial import trial, CELLS, exact, np, pd, require
from expanded_review import build, tag
from expanded_reference import extend_reference
from holdout_trial import decision, disagree, outstanding
from holdout_observed import STAGES, outcomes, identity


def validate(base, page, answers, session):
    v = trial(base).query("session==@session")
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "review.html"
        build(base, copy, session)
        require(copy.read_bytes() == page.read_bytes(), "Changed trial page")
    groups = [d.sort_values("position") for _, d in v.groupby("group")]
    n = len(groups)
    require(0 < n <= 32 and n % 8 == 0, "Incomplete block")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    rows = raw["rows"]
    require(
        raw["tag"] == tag(session) and 2 * n <= len(rows) <= 4 * n,
        "Wrong or incomplete trial",
    )
    qa = np.argsort([g.qa.iloc[0] for g in groups]).tolist()
    plan = [(0, k) for k in range(n)] + [(1, k) for k in qa]
    visits = [{} for g in groups]
    for j, r in enumerate(rows):
        require(
            j < len(plan)
            and j == r["j"]
            and (r["stage"], r["k"]) == plan[j]
            and r["done"] is True,
            "Visit order",
        )
        stage, k = plan[j]
        t = groups[k]
        for key in ["active", "detail", "views", "edits", "pauses"]:
            require(type(r[key]) is int and r[key] >= 0, "Invalid clock or counter")
        require(
            0 < r["active"]
            and r["detail"] <= r["active"]
            and (r["views"] or r["detail"] == 0),
            "Invalid timing",
        )
        require(
            type(r["all"]) is bool
            and (not r["all"] or (stage == 0 and t.arm.iloc[0].endswith("_stop"))),
            "Invalid expansion",
        )
        decision(t, r, stage == 0)
        seen = set(r["seen"])
        require(
            len(seen) == len(r["seen"]) and seen <= set(range(len(t))),
            "Invalid display coverage",
        )
        if r["target"] in ("vehicle", "shift"):
            require(
                seen == {k for k, v in enumerate(r["labels"]) if v is not None},
                "Incomplete labeling",
            )
        bulk = r["bulk"]
        require(
            type(bulk) is list
            and all(type(h) is int for h in bulk)
            and len(bulk) == len(set(bulk))
            and set(bulk) <= seen,
            "Invalid batch mask",
        )
        if bulk:
            require(
                stage == 1 and t.check.iloc[0] == "batch" and len(bulk) >= 2,
                "Batch confirmation unavailable",
            )
            require(
                r["edits"] > 0
                or (
                    r["target"] == "vehicle"
                    and all(r["labels"][j] == "different" for j in bulk)
                ),
                "Unrecorded revision",
            )
        visits[k][stage] = r
        if stage == 1 and disagree(visits[k][0], r):
            plan.append((2, k))
        if j == len(plan) - 1 and stage != 3:
            for i in qa:
                if outstanding(groups[i], visits[i].get(2, visits[i][1])):
                    plan.append((3, i))
    require(len(plan) == len(rows), "Unfinished rework or unresolved handling")
    return groups, visits


LEVELS = (
    ("ranking", "score", "joint"),
    ("stopping", "full", "stop"),
    ("acceptance", "single", "batch"),
)


def effects(costs):
    m = {
        k: costs.pivot(index="block", columns="cell", values=k).sort_index(axis=1)
        for k in ["total", *STAGES]
    }
    require(
        not m["total"].isna().any(axis=None)
        and list(m["total"].columns) == list(range(8)),
        "Incomplete factorial",
    )
    out = []
    for i, (factor, control, active) in enumerate(LEVELS):
        left = [j for j, c in enumerate(CELLS) if c[i] == control]
        right = [j for j, c in enumerate(CELLS) if c[i] == active]
        for stage, table in m.items():
            a = table[left].to_numpy().ravel()
            b = table[right].to_numpy().ravel()
            d = b - a
            paths = tail = p = np.nan
            if stage == "total":
                tail, paths = exact(d)
                p = tail / paths
            out.append(
                dict(
                    factor=factor,
                    stage=stage,
                    pairs=len(d),
                    base_s=a.sum() / 1000,
                    active_s=b.sum() / 1000,
                    delta_s=d.mean() / 1000,
                    median_s=np.median(d) / 1000,
                    relative=b.sum() / a.sum() - 1 if a.sum() else np.nan,
                    faster=(d < 0).sum(),
                    tail=tail,
                    paths=paths,
                    p=p,
                    holm=np.nan,
                )
            )
    main = sorted(
        [r for r in out if r["factor"] != "ranking" and r["stage"] == "total"],
        key=lambda r: r["p"],
    )
    main[0]["holm"] = min(1.0, 2 * main[0]["p"])
    main[1]["holm"] = max(main[0]["holm"], main[1]["p"])
    # The largest denominator is 2**48. Keep integer counts during CSV formatting.
    return pd.DataFrame(out).astype({"tail": "Int64", "paths": "Int64"})


def contrasts(c):
    rows = []
    for subset, q in [
        ("all", c),
        ("priority", c[c.potential == 1]),
        ("other", c[c.potential == 0]),
    ]:
        if q.empty:
            continue
        for stage in ["total", *STAGES]:
            a = (
                q.pivot(index="block", columns="cell", values=stage)
                .sort_index(axis=1)
                .to_numpy()
                / 1000
            )
            # Column order: rank, stopping, acceptance.
            a = a.reshape((-1, 2, 2, 2))
            base, bulk = a[:, :, :, 0], a[:, :, :, 1]
            rows.append(
                dict(
                    subset=subset,
                    stage=stage,
                    blocks=len(a),
                    stop_single=(base[:, :, 1] - base[:, :, 0]).mean(),
                    stop_batch=(bulk[:, :, 1] - bulk[:, :, 0]).mean(),
                    batch_full=(bulk[:, :, 0] - base[:, :, 0]).mean(),
                    batch_stop=(bulk[:, :, 1] - base[:, :, 1]).mean(),
                    both=(bulk[:, :, 1] - base[:, :, 0]).mean(),
                    interaction=(
                        bulk[:, :, 1] - base[:, :, 1] - bulk[:, :, 0] + base[:, :, 0]
                    ).mean(),
                )
            )
    return pd.DataFrame(rows)


def details(base, pages, answers):
    v = trial(base)
    evaluated = []
    for i in sorted(v.session.unique()):
        name = f"node25-review-{i}"
        groups, visits = validate(
            base, pages / (name + ".html"), answers / (name + ".json"), int(i)
        )
        evaluated.extend(zip(groups, visits, strict=True))
    require(
        len(evaluated) == v.groupby(["session", "group"]).ngroups, "Missing session"
    )
    t, _, x = scored(base)
    links, _ = extend_reference(base, t)
    index = x.merge(
        links[["seq", "new", "old", "original", "window", "enhanced", "limited"]],
        on=["seq", "new", "old"],
        validate="one_to_one",
    )
    require(
        len(index) == len(x) and index.audit.equals(index.original),
        "Missing references",
    )
    costs, quality, times, relations = [], [], [], []
    for group, m in evaluated:
        z = group.iloc[0]
        events = (
            index[(index.seq == z.seq) & (index.new == z.target)]
            .set_index("old")
            .loc[group.other]
        )
        rank, ending = z.arm.split("_")
        cell = CELLS.index((rank, ending, z.check))
        prefix = dict(rank=rank, ending=ending, check=z.check)
        a, h, f = m[0], m[1], m[max(m)]
        for stage, r in [("initial", a), ("qa", h), ("final", f)]:
            quality.append(
                dict(
                    **prefix,
                    stage=stage,
                    **outcomes(group, r, events, stage == "initial"),
                )
            )
        omitted = [
            j
            for j, y in enumerate(a["labels"])
            if y is None and a["target"] in ("vehicle", "shift")
        ]
        bulk = h["bulk"]
        cost = dict(
            **prefix,
            cell=cell,
            block=z.block,
            potential=z.potential,
            events=1,
            early=int(bool(omitted)),
            deferred=len(omitted),
            deferred_filled=sum(f["labels"][j] is not None for j in omitted),
            deferred_same=sum(identity(f["labels"][j]) == "same" for j in omitted),
            batch_events=int(bool(bulk)),
            batch_labels=len(bulk),
            batch_edited=sum(h["labels"][j] != "different" for j in bulk),
            batch_final_same=sum(identity(f["labels"][j]) == "same" for j in bulk),
            early_redo=int(bool(omitted) and 2 in m),
            batch_redo=int(bool(bulk) and 2 in m),
            changed_choice=int(
                decision(group, a, True)[0] != decision(group, f, False)[0]
            ),
            redo_events=int(2 in m),
            pending_events=int(3 in m),
            total=sum(r["active"] for r in m.values()),
        )
        for i, name in enumerate(STAGES):
            r = m.get(i)
            stats = {
                key: r[key] if r else 0
                for key in ["active", "detail", "views", "edits", "pauses"]
            }
            cost[name] = stats["active"]
            times.append(
                dict(
                    **prefix,
                    stage=name,
                    handled=int(r is not None),
                    labels=sum(y is not None for y in r["labels"]) if r else 0,
                    **stats,
                )
            )
        costs.append(cost)
        for j, y in enumerate(f["labels"]):
            relations.append(
                dict(
                    **prefix,
                    final=identity(y),
                    qa_value=identity(h["labels"][j]),
                    deferred=j in omitted,
                    bulk=j in bulk,
                    accepted=j == decision(group, f, False)[0],
                    **{
                        key: events[key].iloc[j]
                        for key in ["original", "window", "enhanced", "limited"]
                    },
                )
            )
    return tuple(pd.DataFrame(u) for u in [costs, quality, times, relations])


def relationships(t):
    rows = []
    for subset, g, labels in [
        ("all", t, "final"),
        ("accepted", t[t.accepted], "final"),
        ("deferred", t[t.deferred], "final"),
        ("batch_qa", t[t.bulk], "qa_value"),
        ("batch_final", t[t.bulk], "final"),
    ]:
        same = g[labels].eq("same")
        diff = g[labels].eq("different")
        for rule in ["original", "window", "enhanced", "limited"]:
            yes = g[rule].eq("correct")
            no = g[rule].eq("wrong")
            rows.append(
                dict(
                    subset=subset,
                    rule=rule,
                    edges=len(g),
                    binary=(same | diff).sum(),
                    same=same.sum(),
                    different=diff.sum(),
                    known=(yes | no).sum(),
                    compared=((yes | no) & (same | diff)).sum(),
                    agree=((yes & same) | (no & diff)).sum(),
                    false_same=(no & same).sum(),
                    false_different=(yes & diff).sum(),
                    unknown_same=(~(yes | no) & same).sum(),
                )
            )
    return pd.DataFrame(rows)


def summarize(base, pages, answers):
    c, q, t, r = details(base, pages, answers)
    require((c.total == c[list(STAGES)].sum(axis=1)).all(), "Time mismatch")
    require(c.groupby("block").potential.nunique().eq(1).all(), "Stratum mismatch")
    keys = ["rank", "ending", "check"]
    g = c.groupby(keys)
    totals = g.sum().drop(columns=["block", "potential", "cell", *STAGES])
    totals["total_s"] = totals.pop("total") / 1000
    totals["mean_s"] = totals.total_s / totals.events
    totals["median_s"] = g.total.median() / 1000
    timing = t.groupby([*keys, "stage"]).sum().reset_index()
    timing["active_s"] = timing.pop("active") / 1000
    timing["detail_s"] = timing.pop("detail") / 1000
    quality = q.groupby([*keys, "stage"]).sum(min_count=1).reset_index()
    return dict(
        totals=totals.reset_index(),
        timing=timing,
        quality=quality,
        effects=effects(c),
        contrasts=contrasts(c),
        agreement=relationships(r),
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for k in ["base", "pages", "answers", "out"]:
        parser.add_argument("--" + k, type=Path, required=True)
    args = parser.parse_args()
    write(summarize(args.base, args.pages, args.answers), args.out)
