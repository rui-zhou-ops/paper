"""Out-of-group scores at fixed decision points for offline batch verification."""

from study import FOLD, HERE, datasets, pd, probability


def generate(case):
    raw, _, x = datasets(case)
    folds = raw.seq.str[:3].map(FOLD).to_numpy(int)
    y = (raw.audit == "correct").to_numpy()
    known = raw.audit.isin(["correct", "wrong"]).to_numpy()
    result = []
    for held in range(5):
        test = folds == held
        observed = probability(x, known, ~test, test)
        identity = probability(x, y, ~test & known, test)
        selected = raw.loc[
            test, ["seq", "new", "old", "start", "delay", "gap", "audit"]
        ].copy()
        selected["observable"] = observed
        selected["identity"] = identity
        selected["score"] = identity * observed
        result.append(selected)
    out = pd.concat(result).sort_values(
        ["seq", "start", "new", "delay", "score", "old"], ascending=[1, 1, 1, 1, 0, 1]
    )
    out.drop_duplicates(["seq", "new", "delay"]).to_csv(
        HERE / "results" / f"{case}_top.csv.gz",
        index=False,
        float_format="%.10g",
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    for case in ("SORT30", "ByteTrack30"):
        generate(case)
