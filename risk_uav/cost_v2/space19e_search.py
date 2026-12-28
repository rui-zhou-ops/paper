"""Public title discovery, private cache. Deduplicate by DOI against both prior lists."""

from pathlib import Path
import sys, json, csv
import space14_retrieve as cr

QUERIES = [
    "dual feasible solutions rigorous error bounds second order cone programming",
    "sparse dual support constraint removal convex scenario optimization compression",
    "affine barycentric signed extrapolation discrete moments linear splines Peano kernel",
    "lexicographic minimax strict Chebyshev approximation discrete residuals",
    "two stage minimax optimization epsilon constraint method multiobjective programming",
    "accelerated exchange constraint generation discrete Chebyshev approximation",
    "minimum diameter infeasible subsystem smallest contiguous infeasible subsequence",
    "shortest subsequence violating Lipschitz constraints trajectory cleaning",
    "piecewise Lipschitz approximation time series bounded velocity acceleration bottleneck",
    "support sets smallest enclosing ball coresets sparse dual solutions",
    "infeasible subsystems Helly numbers interval ordered constraints",
    "bounded second derivative interpolation sharp finiteness principle divided difference",
]


def archive(dest, path):
    cr.queries = QUERIES
    cr.run(dest)
    seen = set()

    def doi(x):
        return x.strip().lower().removeprefix("https://doi.org/")

    for name in ("space18/literature.tsv", "space19/discovery.tsv"):
        with (Path(__file__).parent / "results" / name).open(encoding="utf8") as f:
            seen.update(doi(r["DOI"]) for r in csv.DictReader(f, delimiter="\t"))
    rows = []
    current = set()
    for i in range(1, len(QUERIES) + 1):
        p = dest / f"cr{i}.json"
        if not p.exists():
            print("missing", i)
            continue
        for j, r in enumerate(json.loads(p.read_bytes()), 1):
            key = doi(r["DOI"])
            rows.append((i, j, key, int(key in seen)))
            current.add(key)
    path.mkdir(exist_ok=True, parents=True)
    with (path / "discovery.tsv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("query", "rank", "DOI", "in_18_or_19B"))
        w.writerows(rows)
    print(len(rows), len(current), len(current - seen))


if __name__ == "__main__":
    archive(*map(Path, sys.argv[1:]))
