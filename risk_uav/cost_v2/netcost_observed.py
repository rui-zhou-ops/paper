"""Replay real initial review, reordered acceptance and discrepancy resolution."""

from argparse import ArgumentParser
from itertools import combinations, product
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from netcost_trial import trial, select, pd, np, require
from netcost_review import tag, build
from netcost_data import cohorts
from proximal_observed import TARGET, ANSWERS
from proximal_history import write


def decision(t, r, initial):
    y = r["labels"]
    a = r["target"]
    seen = r["seen"]
    require(a in TARGET and len(y) == len(t), "Missing choice")
    ids = set(range(len(t)))
    require(len(set(seen)) == len(seen) and set(seen) <= ids, "Invalid page coverage")
    require(
        not r["all"] or (initial and t.arm.iloc[0] == "joint"), "Unexpected override"
    )
    if a in {"other", "uncertain"}:
        require(all(z is None for z in y), "Stale candidate answer")
        return (a, None)
    given = {k for k, z in enumerate(y) if z is not None}
    require(
        given == set(seen) and all(y[k] in ANSWERS for k in given), "Invalid response"
    )
    end = t["last"].tolist()
    hits = {k for k in given if y[k] in ["same", "same_shift"]}
    latest = max((end[k] for k in hits), default=-1)
    if ids - given:
        require(
            initial
            and t.arm.iloc[0] == "joint"
            and not r["all"]
            and a == "vehicle"
            and hits
            and "same_shift" not in y
            and all(end[k] < latest for k in ids - given),
            "Unsafe early stop",
        )
    best = [k for k in hits if end[k] == latest]
    if len(best) > 1 or any(end[k] >= latest and y[k] == "uncertain" for k in ids):
        return ("uncertain", None)
    return (a + "-" + y[best[0]], best[0]) if best else (a + "-none", None)


def verify(base, page, answers):
    v = trial(base)
    pd.testing.assert_frame_equal(v, select(base), check_dtype=False)
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "page.html"
        build(base, out)
        require(out.read_bytes() == page.read_bytes(), "Changed HTML")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    require(raw["tag"] == tag(), "Unexpected survey")
    groups = [g.sort_values("position") for _, g in v.groupby("group")]
    queue = list(range(20)) + np.argsort([g.qa.iloc[0] for g in groups]).tolist()
    rows = raw["rows"]
    require(40 <= len(rows) <= 60, "Incomplete submission")
    results = []
    for j, r in enumerate(rows):
        require(
            j < len(queue) and r["j"] == j and r["k"] == queue[j] and r["done"] is True,
            "Order mismatch",
        )
        t = groups[r["k"]]
        for key in ["active", "detail", "views", "edits", "pauses"]:
            require(type(r[key]) is int and r[key] >= 0, "Invalid counter")
        require(
            r["active"] > 0
            and r["detail"] <= r["active"]
            and (r["views"] or r["detail"] == 0),
            "Invalid time",
        )
        state = decision(t, r, j < 20)
        if 20 <= j < 40 and state != results[r["k"]]:
            queue.append(r["k"])
        results.append(state)
    require(len(rows) == len(queue), "Missing rework")
    return groups, rows, results


def outcomes(t, r, state, ref):
    a, k = state
    direct = ref.direct.to_numpy()
    assigned = k is not None
    hit = assigned and bool(direct[k])
    audit = ref.audit.iloc[k] if assigned else None
    rejected = a == "other" or a.endswith("-none")
    labels = r["labels"]
    return dict(
        accepted=int(assigned),
        supported=int(hit),
        wrong=int(audit in ("wrong", "returns")),
        skip=int(assigned and ref.skipped.iloc[k]),
        unknown_link=int(audit == "unknown"),
        available=int(direct.any()),
        missed=int(direct.any() and not hit),
        rejected_supported=int(direct.any() and rejected),
        unresolved=int(a == "uncertain"),
        nonvehicle=int(a == "other"),
        shift=int(r["target"] == "shift" or "shift" in a),
        any_offset=int(
            r["target"] == "shift" or any("shift" in (y or "") for y in labels)
        ),
        no_match_unknown=int(rejected and ref.audit.eq("unknown").any()),
        choices=sum(y is not None for y in labels),
        omitted=(
            sum(y is None for y in labels) if r["target"] in ("vehicle", "shift") else 0
        ),
        target_stop=len(t) if r["target"] in ("uncertain", "other") else 0,
        seen=len(r["seen"]),
        override=int(r["all"]),
    )


def details(base, page, answers):
    groups, rows, dec = verify(base, page, answers)
    data = cohorts(base)
    times = []
    quality = []
    for k, t in enumerate(groups):
        z = t.iloc[0]
        x = data[z.node][1]
        ref = x[(x.seq == z.seq) & (x.new == z.target)].set_index("old").loc[t.other]
        require(ref.eligible.all() and len(ref) == len(t), "Missing reference")
        indices = [j for j, r in enumerate(rows) if r["k"] == k]
        prefix = dict(
            pair=z.pair, arm=z.arm, changed=z.changed, group=z.group, n=len(t)
        )
        for name, j in [
            ("initial", indices[0]),
            ("qa", indices[1]),
            ("final", indices[-1]),
        ]:
            quality.append(
                dict(**prefix, stage=name, **outcomes(t, rows[j], dec[j], ref))
            )
        time = dict(**prefix)
        for h, stage in enumerate(["initial", "qa", "redo"]):
            r = rows[indices[h]] if h < len(indices) else None
            for key in ["active", "detail", "views", "edits", "pauses"]:
                time[stage + "_" + key] = r[key] if r else 0
        time["total"] = sum(rows[j]["active"] for j in indices)
        time["detail"] = sum(rows[j]["detail"] for j in indices)
        time["other_ms"] = time["total"] - time["detail"]
        time["redo"] = int(len(indices) == 3)
        times.append(time)
    return pd.DataFrame(times), pd.DataFrame(quality)


def exact(t):
    # Enumerate precisely the within-stratum assignments at the pair level.
    a = t.sort_values("group").iloc[::2].set_index("pair")
    b = t.sort_values("group").iloc[1::2].set_index("pair")
    require(
        (a.arm != b.arm).all()
        and (a.changed == b.changed).all()
        and (a.n == b.n).all(),
        "Pair mismatch",
    )
    signs = np.where(a.arm == "joint", 1, -1)
    schedules = []
    for flag in (0, 1):
        g = a.index[a.changed == flag]
        require((a.loc[g].arm == "joint").sum() * 2 == len(g), "Stratum imbalance")
        schedules.append(list(combinations(g, len(g) // 2)))
    combinations_ = np.asarray(
        [np.where(a.index.isin(x + y), 1, -1) for x, y in product(*schedules)]
    )
    require(
        len(combinations_) == 120 and (combinations_ == signs).all(axis=1).any(),
        "Invalid assignments",
    )
    out = []
    for name in [
        "total",
        "initial_active",
        "qa_active",
        "redo_active",
        "detail",
        "other_ms",
    ]:
        diff = (a[name] - b[name]).to_numpy(dtype=np.int64)
        delta = diff * signs
        tail = (np.abs(combinations_ @ diff) >= abs(delta.sum())).sum()
        leave = (delta.sum() - delta) / (len(delta) - 1)
        out.append(
            dict(
                endpoint=name,
                mean_delta_s=delta.mean() / 1000,
                median_s=np.median(delta) / 1000,
                faster=(delta < 0).sum(),
                equal=(delta == 0).sum(),
                slower=(delta > 0).sum(),
                leave_min_s=leave.min() / 1000,
                leave_max_s=leave.max() / 1000,
                tail=tail,
                paths=120,
                p=tail / 120,
            )
        )
    return pd.DataFrame(out)


def summarize(base, page, answers):
    cost, quality = details(base, page, answers)
    timed = []
    q = []
    for label, t, u in [
        ("all", cost, quality),
        ("same_leader", cost[cost.changed == 0], quality[quality.changed == 0]),
        ("changed_leader", cost[cost.changed == 1], quality[quality.changed == 1]),
    ]:
        for arm, x in t.groupby("arm"):
            for stage in ["initial", "qa", "redo", "total"]:
                phases = ["initial", "qa", "redo"] if stage == "total" else [stage]

                def value(f):
                    return sum(x[s + "_" + f].sum() for s in phases)

                timed.append(
                    dict(
                        layer=label,
                        arm=arm,
                        stage=stage,
                        assigned=len(x),
                        handled=x.redo.sum() if stage == "redo" else len(x),
                        active_s=value("active") / 1000,
                        evidence_s=value("detail") / 1000,
                        other_s=(value("active") - value("detail")) / 1000,
                        per_event_s=value("active") / 1000 / len(x),
                        views=value("views"),
                        edits=value("edits"),
                        pauses=value("pauses"),
                    )
                )
        m = (
            u.drop(columns=["group", "pair", "changed"])
            .groupby(["arm", "stage"])
            .sum()
            .reset_index()
        )
        m["layer"] = label
        q.append(m)
    return dict(
        timing=pd.DataFrame(timed),
        quality=pd.concat(q, ignore_index=True),
        paired=exact(cost),
    )


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ["base", "page", "answers", "out"]:
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    result = summarize(a.base, a.page, a.answers)
    print(result["paired"].to_string(index=False))
    write(result, a.out)
