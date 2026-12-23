"""Node 13. Score checked, locked selections. No model fitting or threshold search."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from separation import (
    HERE,
    VIDEOS,
    TASKS,
    AUTO,
    PAIR,
    EVENT,
    digest,
    pd,
    np,
    require,
    rows,
    group_tracks,
    replay,
)
from analyze import load_tracks
from prepare import stable_id
from association import match_frame

GT_HASH = "1e565da8c2a035bf1e56b1322de76c74b73702ea3b0f918f45debf69c2b26799"


def locked(path):
    receipt = json.loads((path / "lock.json").read_text(encoding="ascii"))
    tables = {}
    for key in ("roster", "automatic", "pool", "queues"):
        csv = path / (key + ".csv")
        require(digest(csv) == receipt["files"][key], "Changed decision file")
        tables[key] = pd.read_csv(csv)
        require("audit" not in tables[key], "Unexpected reference column")
    return receipt["source"], tables


def held_reference(roster, folder, archive, videos=VIDEOS, *, endpoints=None):
    require(dict(zip(roster.seq, roster.frames)) == videos, "Incomplete video roster")
    for r in roster.itertuples():
        for name in ("sort", "detections", "byte"):
            require(
                digest(folder / r.seq / (name + ".txt"))
                == getattr(r, name + "_sha256"),
                "Changed front end",
            )
    require(digest(archive) == GT_HASH, "Wrong reference archive")
    labels = []
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        for r in roster.itertuples():
            gtpath = Path(tmp) / (r.seq + "_gt.txt")
            gtpath.write_bytes(z.read("UAV-benchmark-MOTD_v1.0/GT/" + gtpath.name))
            gt = load_tracks(gtpath)
            require(max(gt) <= r.frames and min(gt) >= 1, "Reference timeline mismatch")
            path = folder / r.seq / "sort.txt"
            tracks = load_tracks(path)
            owners = {}
            for t in gt.keys() & tracks.keys():
                for g, p in match_frame(gt[t], tracks[t], iou_threshold=0.5).items():
                    owners[t, p] = g
            fragments = group_tracks(rows(path))
            if endpoints is not None:
                for k, f in fragments.items():
                    endpoints[r.seq, k] = (
                        int(f[0, 0]), int(f[-1, 0]),
                        stable_id(owners, f[:5], k), stable_id(owners, f[-5:], k)
                    )
            d, totals = replay(fragments, owners, r.frames, 30)
            require(totals["events"] == r.events, "Event set changed during scoring")
            if len(d):
                labels.append(d.loc[d.delay == 2].assign(seq=r.seq))
    return pd.concat(labels, ignore_index=True)[PAIR + ["audit"]]


def score(tables, labels):
    def annotate(table):
        a = table.merge(labels, on=PAIR, how="left", validate="many_to_one")
        require(
            a.audit.isin(["correct", "wrong", "unknown", "returns"]).all(),
            "Missing reference",
        )
        a["D"] = a.audit.isin(["wrong", "returns"])
        a["U"] = a.audit.eq("unknown")
        a["fail"] = a.D | a.U
        return a

    roster = tables["roster"]
    pool, auto, tasks = [annotate(tables[k]) for k in ("pool", "automatic", "queues")]
    allocations, per_video, calibration = [], [], []
    risk_index = pool.set_index(PAIR)
    for method in AUTO:
        a = auto[auto.method.eq(method)]
        require(
            not a.duplicated(EVENT).any() and not a.duplicated(["seq", "old"]).any(),
            "Conflict",
        )
        for v in roster.itertuples():
            s = a[a.seq == v.seq]
            term = "old_risk" if method == "node12" else "risk"
            pred = risk_index[term].reindex(pd.MultiIndex.from_frame(s[PAIR]))
            allocations.append(
                dict(
                    method=method,
                    seq=v.seq,
                    events=v.events,
                    auto=len(s),
                    manual=v.events - len(s),
                    scored=int(pred.notna().sum()),
                    predicted_sum=pred.sum(),
                    **{
                        l: int(s.audit.eq(l).sum())
                        for l in ("correct", "wrong", "returns", "unknown")
                    },
                )
            )
    for name, subset in [("wide", pool), ("narrow", pool[pool.eligible])]:
        for v in roster.itertuples():
            p = subset[subset.seq == v.seq]
            for method in TASKS:
                d = tasks[
                    (tasks.pool == name)
                    & (tasks.seq == v.seq)
                    & (tasks.method == method)
                ]
                i = d.role.eq("identity")
                k = len(p) // 10
                require(
                    i.sum() == k and len(d) == 2 * k and not d.duplicated(EVENT).any(),
                    "Queue mismatch",
                )
                require(set(d.new) <= set(p.new), "Out-of-pool event")
                hit_d = int(d.loc[i, "D"].sum())
                hit_u = int(d.loc[~i, "U"].sum())
                per_video.append(
                    dict(
                        pool=name,
                        method=method,
                        seq=v.seq,
                        candidates=len(p),
                        issues=int(p.D.sum()),
                        wrong=int(p.audit.eq("wrong").sum()),
                        returns=int(p.audit.eq("returns").sum()),
                        known=int((p.audit.eq("correct") | p.audit.eq("wrong")).sum()),
                        unknown=int(p.U.sum()),
                        slots=k,
                        identity_hits=hit_d,
                        evidence_hits=hit_u,
                        weighted=10 * hit_d + hit_u,
                        any_issue=int(d.D.sum()),
                        any_unknown=int(d.U.sum()),
                    )
                )
        for model, issue, u in [
            ("node12", subset.old_issue, subset.old_risk - subset.old_issue),
            ("split", subset.issue, subset.evidence),
            (
                "score",
                subset.score * (1 - subset.identity) / subset.identity,
                1 - subset.score / subset.identity,
            ),
        ]:
            for target, pred in [("D", issue), ("U", u), ("fail", issue + u)]:
                y = subset[target].astype(float)
                calibration.append(
                    dict(
                        pool=name,
                        model=model,
                        target=target,
                        n=len(y),
                        positive=int(y.sum()),
                        mean_prediction=pred.mean(),
                        observed=y.mean(),
                        brier=((y - pred) ** 2).mean(),
                    )
                )
    av = pd.DataFrame(allocations)
    pv = pd.DataFrame(per_video)
    totals = av.groupby("method", sort=False).sum(numeric_only=True).reset_index()
    for d in (av, totals):
        d["estimated"] = d.predicted_sum / d.auto.where(
            (d.auto > 0) & d.scored.eq(d.auto)
        )
        d["strict"] = (d.auto - d.correct) / d.auto.replace(0, np.nan)
        d["wrong_known"] = d.wrong / (d.correct + d.wrong).replace(0, np.nan)
        d["loss"] = d.manual + 10 * (d.wrong + d.returns) + d.unknown
    require((pv.wrong + pv.returns == pv.issues).all(), "Issue partition")
    for baseline in ("fixed2", "fixed_volume", "score", "node12"):
        totals["saved_vs_" + baseline] = (
            int(totals.loc[totals.method == baseline, "manual"].iloc[0]) - totals.manual
        )
    totals["both"] = (
        totals.auto.gt(0) & totals.strict.le(0.10) & totals.saved_vs_fixed2.gt(0)
    )
    priority = (
        pv.groupby(["pool", "method"], sort=False).sum(numeric_only=True).reset_index()
    )
    for d in (priority, pv):
        d["wrong_known"] = d.wrong / d.known.replace(0, np.nan)
    return dict(
        automatic=totals,
        auto_by_video=av,
        priority=priority,
        priority_by_video=pv,
        calibration=pd.DataFrame(calibration),
        sensitivity=bootstrap(pv),
    )


def bootstrap(pv):
    rows = []
    for name, part in pv.groupby("pool"):
        v = part.pivot(index="seq", columns="method", values="weighted")
        clusters = v.groupby(v.index.str[:3]).sum()
        n = len(clusters)
        idx = np.random.default_rng(6030).integers(n, size=(5000, n))
        for base in ("low_score", "old_joint"):
            diff = (clusters.joint - clusters[base]).to_numpy()
            draws = diff[idx].sum(axis=1)
            rows.append(
                dict(
                    pool=name,
                    base=base,
                    prefixes=n,
                    delta=diff.sum(),
                    p025=np.quantile(draws, 0.025),
                    p975=np.quantile(draws, 0.975),
                )
            )
    return pd.DataFrame(rows)


def evaluate(path, out, tracks=None, archive=None):
    cohort, tables = locked(path)
    if cohort == "held":
        require(tracks is not None and archive is not None, "Missing new inputs")
        labels = held_reference(tables["roster"], tracks, archive)
    else:
        require(cohort == "development", "Unknown study")
        raw = pd.read_csv(HERE.parent / "data/SORT30.csv.gz")
        labels = raw.loc[raw.delay == 2, PAIR + ["audit"]]
    outputs = score(tables, labels)
    out.mkdir(parents=True, exist_ok=False)
    for name, d in outputs.items():
        d.to_csv(
            out / f"{cohort}_{name}.csv",
            index=False,
            lineterminator="\n",
            float_format="%.10g",
            mode="x",
        )
        if "by_video" not in name:
            print(d.to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--locked", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--tracks", type=Path)
    p.add_argument("--toolkit-zip", type=Path)
    a = p.parse_args()
    evaluate(a.locked, a.out, a.tracks, a.toolkit_zip)
