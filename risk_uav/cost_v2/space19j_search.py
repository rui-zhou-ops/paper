"""Extra title discovery only. Cache public metadata outside the repository."""

from pathlib import Path
from space14_retrieve import run
import space14_retrieve as cr
import csv, sys, json

queries = [
    "Lipschitz polytopes faces vertex paths metric graph fundamental polytope",
    "facet normals Minkowski sums cube polytope elementary vectors linear inequalities",
    "normal fans box constrained ramp rate aggregated flexibility exact Minkowski sum storage",
    "flexibility aggregation polytope ramping rates battery cumulative constraints facets",
    "Chebyshev approximation discrete linear inequality constraints critical sets characterization",
    "bounded acceleration velocity smoothing trajectory pointwise constraints convex optimal recovery",
    "uniform approximation bounded divided differences generalized perfect splines interpolation discrete",
    "selection Lipschitz sharp constant metric space line balls optimal finiteness",
    "lower norm localization tridiagonal operators finite sections pseudospectrum estimates",
    "sparse IIS constraints variables support minimal infeasibility theorem Helly",
    "speed constraints time series repair minimum modification local global acceleration",
    "localization estimates numerical range banded matrices finite windows",
]


def main(folder, out):
    cr.queries = queries
    run(folder)
    old = set()

    def key(d):
        return d.strip().lower().removeprefix("https://doi.org/")

    for name in [
        "space18/literature.tsv",
        "space19/discovery.tsv",
        "space19e/discovery.tsv",
        "space19f/discovery.tsv",
        "space19h/discovery.tsv",
        "space19i/discovery.tsv",
    ]:
        with (Path(__file__).parent / "results" / name).open(encoding="utf8") as f:
            old.update(key(z["DOI"]) for z in csv.DictReader(f, delimiter="\t"))
    rows = []
    seen = set()
    for i in range(1, len(queries) + 1):
        path = folder / f"cr{i}.json"
        if not path.exists():
            print("missing", i)
            continue
        for j, z in enumerate(json.loads(path.read_bytes()), 1):
            doi = key(z["DOI"])
            rows.append((i, j, doi, int(doi in old), int(doi in seen)))
            seen.add(doi)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "discovery.tsv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["query", "rank", "DOI", "prior", "repeat"])
        w.writerows(rows)
    print(len(rows), len(seen), len(seen - old))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
