"""Post hoc node 18 checks. No propagation into ground truth or future human responses."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from unify_observed import verify, frozen, require, pd, np, write
from unify_front import check
from unify_identity import resolve
from unify_eval import reference, coeval, geometry, tracks, load_tracks
from unify_diagnosis import changed
from unify_overlap import fuse, overlap


def costs(v):
    pages = v.drop_duplicates("item")
    out = []
    for name, p in [("all", pages), *pages.groupby("kind")]:
        by = p.groupby(["pair", "ui"]).active.sum().unstack()
        diff = by.shared - by.single
        seq = p.groupby(["seq", "ui"]).active.sum().unstack()
        out.append(
            dict(
                group=name,
                pairs=len(diff),
                videos=len(seq),
                shared_s=by.shared.sum() / 1000,
                single_s=by.single.sum() / 1000,
                extra_percent=100 * diff.sum() / by.single.sum(),
                faster=(diff < 0).sum(),
                slower=(diff > 0).sum(),
                leave_one_out_slower=(diff.sum() - diff > 0).sum(),
                videos_slower=(seq.shared > seq.single).sum(),
                shared_position=p[p.ui.eq("shared")].item.mean(),
                single_position=p[p.ui.eq("single")].item.mean(),
            )
        )
    return pd.DataFrame(out)


def summarize(base, page, answers, archive):
    v = verify(base, page, answers)
    check(archive)
    t = frozen(base)
    counter = Counter()
    results = []
    output = []
    with ZipFile(archive) as z:
        for s, d in v.groupby("seq"):
            meta = next(r for r in t["roster"].itertuples() if r.seq == s)
            gt = reference(z, meta)
            raw = load_tracks(base / "front" / s / "sort.txt")
            by, _ = tracks(base / "front" / s)
            graph = t["attributes"]
            edges = set(
                map(tuple, graph.loc[graph.seq.eq(s), ["old", "new"]].to_numpy())
            )
            edits = {}
            for _, g in d.groupby(["pair", "ui"]):
                counter["blocks"] += 1
                counter["disagreement"] += int(g.valid.nunique() > 1)
                yes = g[g.human.eq("same")]
                no = g[g.human.eq("different")]
                counter["two_yes"] += int(len(yes) == 2)
                for state, blocks, links in resolve(
                    by,
                    list(zip(yes.target, yes.other)),
                    list(zip(no.target, no.other)),
                    edges,
                ):
                    counter[state] += 1
                    counter["adjacent_proposals"] += len(links)
                for r in yes[yes.focus.gt(0)].itertuples():
                    a, b = r.target, r.other
                    counter["approved"] += 1
                    strong = t["overlap"]
                    q = strong[
                        (strong.seq == s)
                        & (strong.a == min(a, b))
                        & (strong.b == max(a, b))
                    ]
                    require(len(q) == 1 and q.iloc[0].suspect, "Missing pair")
                    counter["strong"] += int(q.iloc[0].strong)
                    rows = list(coeval(by, [a, b], gt))
                    counter["competition"] += int(
                        any(row["competition"] for row in rows)
                    )
                    counter["shared_ref"] += int(any(row["shared_ref"] for row in rows))
                    results.extend(rows)
                    for method, merged in fuse(by, [a, b]).items():
                        for tick in by[a].keys() & by[b].keys():
                            edits.setdefault(method, {}).setdefault(tick, []).append(
                                (a, b, merged[tick][1])
                            )
            for method, changes in edits.items():
                # Sensitivity analysis only. Keep low-agreement observations
                # unchanged in the very same frames as the all-merge comparison.
                for threshold in (0.0, 0.30, 0.50, 0.65):
                    eligible = {
                        tick: [
                            (a, b, box)
                            for a, b, box in group
                            if overlap(by[a][tick], by[b][tick]) >= threshold
                        ]
                        for tick, group in changes.items()
                    }
                    pending = {
                        (a, b)
                        for tick, group in changes.items()
                        for a, b, _ in group
                        if overlap(by[a][tick], by[b][tick]) < threshold
                    }
                    output.append(
                        dict(
                            method=method,
                            threshold=threshold,
                            partial_pairs=len(pending),
                            **changed(raw, gt, eligible)
                        )
                    )
    fields = [
        "blocks",
        "disagreement",
        "two_yes",
        "proposed",
        "spatial_conflict",
        "missing_edge",
        "contradiction",
        "adjacent_proposals",
        "approved",
        "strong",
        "competition",
        "shared_ref",
    ]
    return dict(
        sensitivity=costs(v),
        identity=pd.DataFrame([{k: counter[k] for k in fields}]),
        geometry=geometry(pd.DataFrame(results)),
        scene=pd.DataFrame(output)
        .groupby(["method", "threshold"], as_index=False)
        .sum(),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "archive", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers, a.archive), a.out)
