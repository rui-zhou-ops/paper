"""Replay one genuine, locked 36-item review and price the fixed priority queues.

No estimates are used in place of answers. The queue comparison is a projection
from observed mean task costs, not a measurement of unreviewed tasks.
"""

import argparse
import json
from pathlib import Path

from strata import ROLES, METHODS, VIDEOS, PAIR, PUBLIC, locked, np, pd, require
from strata_timing import classify, summarize, validate
from separation_eval import held_reference

OUT = PUBLIC / "timing"
ARMS = ("full", "staged")
COLUMNS = [k + "_n" for k in ROLES]


def read_trial(path, design):
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    require(len(design) == 36 and isinstance(obj, dict), "Wrong design")
    d = validate(obj, design)
    for col in ("item", "active", "first", "wall", "revealedAt", "edits", "pauses"):
        require(pd.api.types.is_integer_dtype(d[col]), "Expected integer export fields")
    require(pd.api.types.is_bool_dtype(d.reveal), "Expected boolean reveal indicator")
    require((d.firstAnswer.eq(d.answer) | d.edits.gt(0)).all(), "Missing edit")
    require(
        d.groupby("pair").seq.nunique().eq(1).all()
        and d.groupby("pair").role.nunique().eq(1).all(),
        "Unmatched trial",
    )
    require(
        d.pair.nunique() == 18
        and not d.duplicated(["pair", "arm"]).any()
        and set(d.arm) == set(ARMS),
        "Incomplete arms",
    )
    require(
        set(d.role) == set(ROLES) and d.groupby("role").seq.nunique().eq(6).all(),
        "Unexpected video composition",
    )
    return d


def exact_p(delta):
    """Two-sided paired randomization p-value. Integer arithmetic includes ties."""
    x = np.asarray(delta)
    require(
        len(x) > 0 and len(x) <= 18 and np.issubdtype(x.dtype, np.integer),
        "Expected paired integer milliseconds",
    )
    dist = np.array([0], dtype=np.int64)
    for n in x:
        dist = np.r_[dist + n, dist - n]
    return float((np.abs(dist) >= abs(x.sum())).mean())


def groups(d):
    for role in (*ROLES, "all"):
        subset = d if role == "all" else d[d.role == role]
        if not subset.empty:
            yield role, subset


def paired_effects(d):
    rows = []
    for role, v in groups(d):
        p = v.pivot(index=["seq", "pair"], columns="arm", values="active")
        diff = p.staged - p.full
        require(diff.notna().all(), "Unpaired time")
        drop = [
            diff[diff.index.get_level_values("seq") != s].mean() / 1000
            for s in v.seq.unique()
        ]
        rows.append(
            dict(
                role=role,
                pairs=len(p),
                videos=v.seq.nunique(),
                full_s=p.full.sum() / 1000,
                staged_s=p.staged.sum() / 1000,
                full_mean_s=p.full.mean() / 1000,
                staged_mean_s=p.staged.mean() / 1000,
                mean_delta_s=diff.mean() / 1000,
                median_delta_s=diff.median() / 1000,
                saved_fraction=1 - p.staged.sum() / p.full.sum(),
                staged_faster=(diff < 0).sum(),
                ties=diff.eq(0).sum(),
                exact_two_sided=exact_p(diff),
                leave_video_min_delta_s=min(drop),
                leave_video_max_delta_s=max(drop),
            )
        )
    return pd.DataFrame(rows)


def quality(d):
    rows = []
    for role, v in groups(d):
        for arm in (*ARMS, "both"):
            g = v if arm == "both" else v[v.arm == arm]
            known = ~g.unknown
            clear = g.clear.sum()
            rows.append(
                dict(
                    role=role,
                    arm=arm,
                    n=len(g),
                    active_s=g.active.sum() / 1000,
                    wall_s=g.wall.sum() / 1000,
                    mean_s=g.active.mean() / 1000,
                    median_s=g.active.median() / 1000,
                    first_s=g["first"].sum() / 1000,
                    after_choice_s=g.post.sum() / 1000,
                    expanded=g.reveal.sum(),
                    before_first=(g.reveal & g.revealedAt.le(g["first"])).sum(),
                    pauses=g.pauses.sum(),
                    edited_items=g.edits.gt(0).sum(),
                    edits=g.edits.sum(),
                    uncertain=g.answer.eq("uncertain").sum(),
                    nonvehicle=g.answer.eq("invalid").sum(),
                    unresolved=g.unresolved.sum(),
                    known=known.sum(),
                    known_unresolved=(known & g.unresolved).sum(),
                    no_reference=g.unknown.sum(),
                    unverifiable_decisions=(g.unknown & ~g.unresolved).sum(),
                    clear=clear,
                    correct=(g.clear & ~g.wrong).sum(),
                    wrong=g.wrong.sum(),
                    observed_error=g.wrong.sum() / clear if clear else np.nan,
                )
            )
    return pd.DataFrame(rows)


def posthoc(d):
    """Describe pause/order sensitivity and how much identity evidence was available."""
    order = d.pivot(index="pair", columns="arm", values="item")
    time = d.pivot(index="pair", columns="arm", values="active")
    delta = time.staged - time.full
    later = order.staged > order.full
    paused = d[d.pauses.gt(0)].pair.unique()
    rows = []
    for key, x in [
        ("no_pause_pair", delta[~delta.index.isin(paused)]),
        ("staged_first", delta[~later]),
        ("staged_second", delta[later]),
    ]:
        if len(x):
            rows.append(
                dict(
                    subset=key,
                    pairs=len(x),
                    mean_delta_s=round(x.mean() / 1000, 2),
                    median_delta_s=round(x.median() / 1000, 2),
                    staged_faster=(x < 0).sum(),
                    exact_two_sided=exact_p(x) if key == "no_pause_pair" else np.nan,
                )
            )
    checks = []
    for role, part in groups(d):
        positive = part.audit.eq("correct") | (
            part.role.eq("C") & part.rival.eq("correct")
        )
        negative = part.audit.eq("wrong") & (part.role.ne("C") | part.rival.eq("wrong"))
        choose = part.answer.isin(["A", "B"])
        checks.append(
            dict(
                role=role,
                n=len(part),
                unique_reference_link=(positive & ~part.unknown).sum(),
                reference_no_link=negative.sum(),
                reference_unclear=part.unknown.sum(),
                link_chosen=choose.sum(),
                link_no_clear_reference=(choose & part.unknown).sum(),
                no_link=part.answer.eq("none").sum(),
                unresolved=part.unresolved.sum(),
            )
        )
    return dict(
        posthoc_order=pd.DataFrame(rows), posthoc_reference=pd.DataFrame(checks)
    )


def price(d, variant):
    part = d[d.arm == variant] if variant in ARMS else d
    summary = part.groupby("role").active
    value = summary.median() if variant == "median" else summary.mean()
    return value.loc[list(ROLES)].to_numpy() / 1000


def priority_table(tables, d):
    book = (
        pd.read_csv(PUBLIC / "priority.csv")
        .query("scenario=='primary'")
        .set_index("method")
    )
    q = tables["queues"].query("scenario=='primary'")
    require(set(book.index) == set(METHODS), "Unknown priority rule")
    counts = pd.crosstab(q.method, q.role).reindex(
        index=book.index, columns=list(ROLES)
    )
    require(
        np.array_equal(counts.to_numpy(), book[COLUMNS].to_numpy()),
        "Queue counts changed",
    )
    overlap = d[PAIR + ["role"]].merge(q, on=PAIR + ["role"], validate="one_to_many")
    book["observed_tasks"] = (
        overlap.groupby("method").size().reindex(book.index, fill_value=0)
    )
    return book


def projections(book, d):
    rows = []
    for scenario in ("mixed", "full", "staged", "median"):
        prices = price(d, scenario)
        cost = book[COLUMNS] @ prices
        for method, r in book.iterrows():
            rows.append(
                dict(
                    scenario=scenario,
                    method=method,
                    n=r.n,
                    overlap=r.observed_tasks,
                    hits=r.hits,
                    C_s=prices[0],
                    L_s=prices[1],
                    H_s=prices[2],
                    projected_s=cost[method],
                    saved_vs_low_s=cost.low_score - cost[method],
                    saved_vs_low_fraction=1 - cost[method] / cost.low_score,
                    projected_s_per_reference_hit=(
                        cost[method] / r.hits if r.hits else np.nan
                    ),
                )
            )
    return pd.DataFrame(rows)


def sensitivity(book, d):
    # Delete all pilot records from one video, including all roles of that video.
    vals = []
    for seq in d.seq.unique():
        cost = book[COLUMNS] @ price(d[d.seq != seq], "mixed")
        vals.append(1 - cost / cost.low_score)
    frame = pd.DataFrame(vals)
    return pd.DataFrame(
        dict(
            method=book.index,
            video_deletions=len(frame),
            min_saving=frame.min().values,
            max_saving=frame.max().values,
            cheaper=(frame > 0).sum().values,
            equal=frame.eq(0).sum().values,
        )
    )


def analysis(tables, actual, labels):
    d = classify(actual, labels)
    book = priority_table(tables, d)
    results = dict(
        paired=paired_effects(d),
        quality=quality(d),
        projections=projections(book, d),
        sensitivity=sensitivity(book, d),
        **posthoc(d),
    )
    # Reconcile with the original pilot analysis.
    original = summarize(actual, labels).set_index(["role", "arm"])
    check = results["quality"].set_index(["role", "arm"]).loc[original.index]
    for left, right in [
        ("n", "n"),
        ("active_s", "view_seconds"),
        ("clear", "clear_decisions"),
        ("wrong", "errors"),
        ("unresolved", "unresolved"),
        ("no_reference", "no_clear_reference"),
        ("nonvehicle", "nonvehicle"),
        ("edits", "edits"),
    ]:
        require(
            check[left].equals(original[right]), "Failed pilot reconciliation: " + left
        )
    return results


def run(folder, tracks, archive, answers):
    tables = locked(folder)
    data = read_trial(answers, tables["pilot"])
    labels = held_reference(tables["roster"], tracks, archive, VIDEOS)
    return analysis(tables, data, labels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("locked", "tracks", "toolkit-zip", "answers", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    a = parser.parse_args()
    result = run(a.locked, a.tracks, a.toolkit_zip, a.answers)
    a.out.mkdir(parents=True, exist_ok=False)
    for k, tab in result.items():
        tab.to_csv(
            a.out / (k + ".csv"),
            mode="x",
            index=False,
            lineterminator="\n",
            float_format="%.10g",
        )
        if k == "projections":
            tab = tab[tab.method.isin(["strata", "low_score", "free"])]
        if k == "quality":
            tab = tab[(tab.role == "all") | (tab.arm == "both")]
        print(tab.to_string(index=False))
