"""Secondary identity evidence. No updates to strict decisions or human assignments."""

from argparse import ArgumentParser
from pathlib import Path

from expanded_eval import snapshots, trial, assess, enhance, Checked, require, pd, write
from multiframe_reference import Evidence, unanimous, judge


class Supplement(Evidence):
    def limited(self, k, times):
        if len(times) < 3:
            return None
        votes = [self.votes(k, f) for f in times]
        if any(conflict for *_, conflict in votes):
            return None
        trusted = unanimous([(i, j) for i, j, _, _ in votes if i is not None], 3)
        if trusted is None:
            return None
        strict = unanimous(
            [self.owners[f, k] for f in times if (f, k) in self.owners], 2
        )
        if strict is None or strict != trusted[0]:
            return None
        return strict

    def extra(self, k, head, other):
        current, why = self.endpoint(k, head, other)
        if current is not None or why == "conflict":
            return current
        times = sorted(self.by[k], reverse=not head)[:15]
        return self.limited(k, times)

    def masked_check(self, k, head):
        # Only the first four observations are available for prediction.
        # No votes or features from the rest of this track are used to predict.
        times = sorted(self.by[k], reverse=not head)
        if len(times) < 8:
            return None
        ref = unanimous(
            [self.owners[f, k] for f in times[5:15] if (f, k) in self.owners], 3
        )
        if ref is None:
            return None
        seen = times[:4]
        prior = unanimous([self.owners[f, k] for f in seen if (f, k) in self.owners], 3)
        proposed = self.limited(k, seen) if prior is None else None
        return dict(
            side="head" if head else "tail",
            eligible=1,
            prior=int(prior is not None),
            prior_conflicts=int(prior is not None and prior != ref),
            new=int(proposed is not None),
            new_conflicts=int(proposed is not None and proposed != ref),
        )


def extend_reference(base, t, reader=Checked):
    ref, _, _, dup, _ = assess(base, t, base, open_checked=reader)
    a, _ = enhance(base, t, ref, dup, open_checked=reader)
    links = a[a.role == "link"].copy().rename(columns={"i": "new", "j": "old"})
    links["limited"] = links.enhanced
    checks = []
    with reader(base) as z:
        for r in t["roster"].itertuples():
            scene = Supplement(base, z, r)
            seen = set()
            for d in links[links.seq == r.seq].itertuples():
                if d.original == "returns":
                    continue
                for k, head in [(d.old, False), (d.new, True)]:
                    if (k, head) not in seen:
                        seen.add((k, head))
                        m = scene.masked_check(k, head)
                        if m is not None:
                            checks.append(m)
                if d.enhanced == "unknown":
                    links.at[d.Index, "limited"] = judge(
                        scene.extra(d.old, False, d.new),
                        scene.extra(d.new, True, d.old),
                    )
    require(len(links) == len(ref), "Link accounting")
    for p, q in zip(
        ["original", "window", "enhanced"], ["window", "enhanced", "limited"]
    ):
        require(
            ((links[p] == "unknown") | (links[p] == links[q])).all(),
            "Primary evidence changed",
        )
    return links, pd.DataFrame(checks)


def report(base, *, historical=False):
    if historical:
        import holdout_eval as previous

        links, checks = extend_reference(
            base, previous.snapshots(base), previous.Checked
        )
        v = previous.trial(base)
    else:
        links, checks = extend_reference(base, snapshots(base))
        v = trial(base)
    sample = v.rename(columns={"target": "new", "other": "old"}).merge(
        links, on=["seq", "new", "old"], validate="one_to_one"
    )
    require(len(v) == len(sample), "Missing trial candidates")
    rows = []
    for subset, g in [("all", links), ("trial", sample)]:
        for layer, u in [("all", g), *g.groupby("length")]:
            for col in ["original", "window", "enhanced", "limited"]:
                same = u[col].eq("correct").sum()
                diff = u[col].eq("wrong").sum()
                complete = (
                    u[col].isin(["correct", "wrong"]).groupby([u.seq, u.new]).all()
                )
                rows.append(
                    dict(
                        subset=subset,
                        length=layer,
                        rule=col,
                        edges=len(u),
                        same=same,
                        different=diff,
                        known=same + diff,
                        unknown=u[col].eq("unknown").sum(),
                        returns=u[col].eq("returns").sum(),
                        events=len(complete),
                        complete=complete.sum(),
                    )
                )
    return dict(
        reference=pd.DataFrame(rows),
        masked=checks.groupby("side", as_index=False).sum(),
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--historical",
        action="store_true",
        help="Run the new diagnostic on node 24 only",
    )
    for k in ["base", "out"]:
        parser.add_argument("--" + k, type=Path, required=True)
    args = parser.parse_args()
    write(report(args.base, historical=args.historical), args.out)
