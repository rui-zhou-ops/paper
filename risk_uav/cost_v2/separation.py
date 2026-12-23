"""Node 13. Construct decisions without access to the new reference data."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from study import HERE, FOLD, KEYS, datasets, probability, features, pd, np
from allocation import PAIR, EVENT, optimize, fixed, require
from scipy.optimize import linear_sum_assignment
from experiment import select
from context import load, frames, signals, extract
from new_tracks import VIDEOS
from prepare import group_tracks, replay

sys.path.insert(0, str(HERE.parents[1] / "uavdt_pilot"))
from analyze import rows

RES = HERE / "results"
TASKS = (
    "low_score",
    "old_issue",
    "strict",
    "greedy",
    "old_joint",
    "equal_joint",
    "joint",
)
AUTO = (
    "fixed2",
    "fixed_volume",
    "score",
    "node12",
    "split",
    "unit",
    "split_error",
    "score_matched",
    "score_global",
    "risk_global",
)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def unlabeled(folder, videos=VIDEOS, widths=None):
    """No GT files or annotation-derived frame limits."""
    chunks = []
    contexts = []
    order = (
        pd.read_csv(HERE / "data/SORT30_context.csv.gz", nrows=0)
        .drop(columns=KEYS)
        .columns
    )
    for seq, n in videos.items():
        s = folder / seq
        tracks = group_tracks(rows(s / "sort.txt"))
        d, _ = replay(tracks, {}, n, 30)
        if d.empty:
            continue
        d = d.drop(columns="audit")
        d.insert(0, "seq", seq)
        # The old feature extractor assumes width 1024. M0901 is 960x540.
        width = widths[seq] if widths is not None else (960 if seq == "M0901" else 1024)
        if width != 1024:
            border = []
            for r in d.itertuples():
                tr = tracks[r.old]
                _, x, y, *_ = tr[np.searchsorted(tr[:, 0], r.start) - 1]
                border.append(min(x, y, width - x, 540 - y) / r.scale)
            d["border"] = border
        sig = signals(
            *[frames(load(s / f"{v}.txt")) for v in ("sort", "byte", "detections")]
        )
        contexts.append(extract(d[KEYS], sig)[order])
        chunks.append(d)
    raw = pd.concat(chunks, ignore_index=True)
    geo = features(raw)
    full = np.column_stack(
        [geo, pd.concat(contexts, ignore_index=True).to_numpy(float)]
    )
    require(np.isfinite(full).all(), "Nonfinite input")
    return raw, geo, full


def paired(raw, x):
    two = raw.delay.eq(2).to_numpy()
    ten = raw.delay.eq(10).to_numpy()
    i = pd.MultiIndex.from_frame(raw.loc[ten, PAIR]).get_indexer(
        pd.MultiIndex.from_frame(raw.loc[two, PAIR])
    )
    late = np.zeros_like(x[two])
    late[i >= 0] = x[ten][i[i >= 0]]
    return raw.loc[two, PAIR].reset_index(drop=True), np.column_stack(
        [x[two], late, i < 0]
    )


def estimates(source, src_x, target, tgt_x, external):
    """Original model and three conditional events use the same evidence and folds."""
    dev, x = paired(source, src_x)
    z, v = paired(target, tgt_x)
    truth = source.loc[source.delay.eq(2), "audit"].to_numpy()
    ids = dev.seq.str[:3].map(FOLD).to_numpy(int)
    if external:
        require(not set(z.seq.str[:3]) & set(dev.seq.str[:3]), "Leaking video prefix")
    else:
        require(dev.equals(z), "Unexpected development set")
    joined = np.vstack([x, v])
    ret = truth == "returns"
    unknown = truth == "unknown"
    known = ~ret & ~unknown
    same = truth == "correct"
    bad = ret | (truth == "wrong")
    out = np.full((len(z), 6), np.nan)
    for fold in [None] if external else range(5):
        fit = ids != fold if not external else np.ones(len(dev), bool)
        test = ids == fold if not external else np.ones(len(z), bool)

        def score(y, keep=None):
            mask = fit if keep is None else (fit & keep)
            return probability(
                joined,
                np.r_[y, np.zeros(len(z), bool)],
                np.r_[mask, np.zeros(len(z), bool)],
                np.r_[np.zeros(len(dev), bool), test],
            )

        identity = score(same, known)
        old_risk = 1 - score(known) * identity
        old_issue = np.minimum(score(bad), old_risk)
        t = score(ret)
        u = (1 - t) * score(unknown, ~ret)
        e = np.maximum(0, 1 - t - u) * (1 - identity)
        out[test] = np.column_stack([old_risk, old_issue, t, u, e, identity])
    require(np.isfinite(out).all(), "Missing held predictions")
    z[
        ["old_risk", "old_issue", "return_p", "evidence", "error", "conditional_same"]
    ] = out
    z["issue"] = z.error + z.return_p
    z["risk"] = (z.issue + z.evidence).clip(0, 1)
    return z


def original_scores(raw, src_geo, src_full, new, geo, full):
    """Fit on the original 20 videos only, preserving the original feature sets."""
    require("audit" not in new, "New labels not allowed")
    keep = new.delay.eq(2).to_numpy()
    m = int(keep.sum())
    good = raw.audit.eq("correct").to_numpy()
    visible = raw.audit.isin(["correct", "wrong"]).to_numpy()

    def transfer(x, v, y, mask):
        return probability(
            np.vstack([x, v[keep]]),
            np.r_[y, np.zeros(m, bool)],
            np.r_[mask, np.zeros(m, bool)],
            np.r_[np.zeros(len(raw), bool), np.ones(m, bool)],
        )

    all_rows = np.ones(len(raw), bool)
    z = new.loc[keep, PAIR].copy()
    z["geom_p"] = transfer(src_geo, geo, good, all_rows)
    z["identity"] = transfer(src_full, full, good, visible)
    z["score"] = z.identity * transfer(src_full, full, visible, all_rows)
    return z


def ranked(d, column, asc=False):
    return d.sort_values([column, *EVENT], ascending=[asc, True, True, True])


def screen(d):
    # Archived tables already have one top pair per event. On new videos
    # perform screen.generate's event selection before resolving old-ID ties.
    d = d.sort_values(
        [*EVENT, "score", "old"], ascending=[True, True, True, False, True]
    )
    d = d.drop_duplicates(EVENT)
    return (
        ranked(d, "score")
        .drop_duplicates(["seq", "old"])
        .query("score>=0.25")
        .reset_index(drop=True)
    )


def take_separate(d, method, k):
    """Return two disjoint index sets, with exactly k slots per role."""
    require(
        0 <= 2 * k <= len(d) and "audit" not in d and d.index.is_unique, "Invalid queue"
    )
    if k == 0:
        return [], []
    if method in ("joint", "old_joint", "equal_joint"):
        w = d.old_issue if method == "old_joint" else d.issue
        u = d.old_risk - d.old_issue if method == "old_joint" else d.evidence
        gain = np.vstack([(1 if method == "equal_joint" else 10) * w, u])
        slot, col = linear_sum_assignment(np.repeat(gain, k, axis=0), maximize=True)
        return d.index[col[slot < k]], d.index[col[slot >= k]]
    if method == "greedy":
        ids = ranked(d, "issue").index[:k]
        return ids, ranked(d.drop(index=ids), "evidence").index[:k]
    column = {"strict": "risk", "old_issue": "old_issue", "low_score": "score"}[method]
    order = ranked(d, column, method == "low_score").index
    return order[:k], order[k : 2 * k]


def queues(pool):
    result = []
    for sub, subset in [("wide", pool), ("narrow", pool[pool.eligible])]:
        for seq, v in subset.groupby("seq"):
            k = len(v) // 10
            for method in TASKS:
                i, j = take_separate(v, method, k)
                require(
                    len(i) == len(j) == k and not set(i) & set(j),
                    "Invalid task allocation",
                )
                for role, ix in [("identity", i), ("evidence", j)]:
                    if len(ix):
                        result.append(
                            v.loc[ix, PAIR].assign(role=role, method=method, pool=sub)
                        )
    return (
        pd.concat(result, ignore_index=True)
        if result
        else pd.DataFrame(columns=PAIR + ["role", "method", "pool"])
    )


def automatic(pool, base, n):
    require("audit" not in pool and "audit" not in base, "No labels for allocation")
    chosen = {"fixed2": base["fixed2"], "fixed_volume": base["fixed_volume"]}
    p = pool[pool.eligible]
    chosen["score"] = ranked(p, "score").head(n * 657 // 3356)
    for name in ("node12", "split", "unit", "split_error"):
        selected = []
        for _, v in p.groupby("seq"):
            risk = v.old_risk if name == "node12" else v.risk
            if name == "node12":
                penalty = v.old_issue
            elif name == "split":
                penalty = v.issue + 0.1 * v.evidence
            else:
                penalty = v.issue
            take = optimize(
                risk, np.minimum(risk, penalty), 0 if name == "unit" else 10, 0.10
            )
            selected.extend(v.index[take])
        chosen[name] = p.loc[selected]
    budgets = chosen["split"].seq.value_counts()
    chosen["score_matched"] = p[
        p.groupby("seq").cumcount() < p.seq.map(budgets).fillna(0)
    ]
    chosen["score_global"] = p.head(len(chosen["split"]))
    chosen["risk_global"] = ranked(p, "risk", True).head(len(chosen["split"]))
    for d in chosen.values():
        require(
            not d.duplicated(EVENT).any() and not d.duplicated(["seq", "old"]).any(),
            "Conflicting pair",
        )
    return pd.concat(
        [d[PAIR].assign(method=k) for k, d in chosen.items()], ignore_index=True
    )


def fixed_external(scores, n):
    grid = pd.read_csv(HERE.parent / "results/SORT30_curve.csv").query(
        "method=='fixed2'"
    )
    cut = select(grid.to_dict("records"), 0.10)
    # First chronological acceptance among candidates reaching the threshold.
    r = ranked(scores, "geom_p").drop_duplicates(EVENT)
    chron = r[r.geom_p >= cut].sort_values(
        ["seq", "start", "geom_p", "new"], ascending=[True, True, False, True]
    )
    return {
        "fixed2": chron.drop_duplicates(["seq", "old"]),
        "fixed_volume": r.drop_duplicates(["seq", "old"]).head(n * 497 // 3356),
    }, cut


def decide(folder=None):
    raw, base, full = datasets("SORT30")
    if folder is None:
        keys = raw.drop(columns="audit")
        risk = estimates(raw, full, keys, full, False)
        tab = pd.read_csv(RES / "SORT30_top.csv.gz")
        two = tab.loc[tab.delay == 2, PAIR + ["score", "identity"]]
        fixed_pairs = fixed(risk)
        # Use archived two-frame geometric scores for the volume comparator.
        geo = pd.read_csv(HERE.parent / "results/SORT30_proposals.csv.gz")
        volume = ranked(geo.loc[geo.delay == 2, PAIR + ["score"]], "score")
        baseline = {
            "fixed2": fixed_pairs,
            "fixed_volume": volume.drop_duplicates(["seq", "old"]).head(497),
        }
        roster = pd.read_csv(HERE.parent / "data/SORT30_audit.csv")[
            ["seq", "frames", "events"]
        ]
        cut = None
    else:
        keys, geo, extra = unlabeled(folder)
        risk = estimates(raw, full, keys, extra, True)
        two = original_scores(raw, base, full, keys, geo, extra)
        counts = keys[keys.delay.eq(0)].groupby("seq").new.nunique()
        roster = pd.DataFrame(
            [
                dict(seq=s, frames=n, events=int(counts.get(s, 0)))
                for s, n in VIDEOS.items()
            ]
        )
        baseline, cut = fixed_external(two, int(roster.events.sum()))
        roster["frames_sha256"] = [
            (folder / s / "frames.sha256").read_text() for s in roster.seq
        ]
        for name in ("sort", "byte", "detections"):
            roster[name + "_sha256"] = [
                digest(folder / s / (name + ".txt")) for s in roster.seq
            ]
    pool = screen(two).merge(risk, on=PAIR, validate="one_to_one")
    pool["eligible"] = (pool.score >= 0.4) & (pool.identity >= 0.95)
    require(len(pool) == len(screen(two)), "Unmatched pair")
    return {
        "roster": roster,
        "pool": pool,
        "queues": queues(pool),
        "automatic": automatic(pool, baseline, int(roster.events.sum())),
    }, cut


def freeze(out, tracks):
    tables, cut = decide(tracks)
    out.mkdir(parents=True, exist_ok=False)
    receipt = {
        "source": "held" if tracks else "development",
        "fixed_cut": cut,
        "files": {},
    }
    for name, t in tables.items():
        path = out / (name + ".csv")
        t.to_csv(path, index=False, lineterminator="\n", mode="x", float_format="%.16g")
        receipt["files"][name] = digest(path)
    (out / "lock.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="ascii"
    )
    print(receipt)
    print(tables["roster"][["seq", "frames", "events"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tracks", type=Path, help="New track folder. Omit for source predictions."
    )
    parser.add_argument("--out", required=True, type=Path)
    a = parser.parse_args()
    freeze(a.out, a.tracks)
