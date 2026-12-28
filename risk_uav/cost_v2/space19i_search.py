"""Extra title discovery only. Cache public metadata outside the repository."""

from pathlib import Path
from space14_retrieve import run
import space14_retrieve as cr
import csv, sys, json

queries = [
    "minimal support elementary vectors linear subspaces circuits sign conformal decomposition",
    "circuits banded matrices supports sparse vectors consecutive columns oriented matroids",
    "Helly number systems linear inequalities sparse constraints bounded treewidth",
    "Chebyshev approximation linear inequalities bounded second differences alternation characterization",
    "finite difference inequalities uniform approximation discrete Lipschitz second derivative",
    "vector valued Chebyshev approximation Euclidean norm extremal sets interpolation necessary points",
    "support constraints invariant sets nondegenerate scenario convex optimization basis",
    "finiteness principle sharp Lipschitz smooth selection counterexamples optimal seminorm",
    "second order cone programming rigorous verification optimality conditions interval Newton",
    "Helly type theorems trajectory bounded speed acceleration reachability",
    "optimal control bounded acceleration discrete time interpolation position intervals feasibility",
    "uniform approximation trajectory bounded curvature subset constraints mathematical optimization",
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
