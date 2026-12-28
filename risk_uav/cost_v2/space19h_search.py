"""Extra title discovery only. Cache public metadata outside the repository."""

from pathlib import Path
from space14_retrieve import run
import space14_retrieve as cr
import csv, sys, json

queries = [
    "uniform approximation convex functions greatest convex minorant Chebyshev regression",
    "piecewise linear data convexity shape constrained uniform approximation second differences",
    "minimax regression Lipschitz continuous derivative second order difference constraints",
    "interpolation bounded second derivative optimal control perfect splines divided differences",
    "finite principles Lipschitz selection nearly optimal constant Whitney jets convex",
    "sharp finiteness principle smooth selection convex sets bounded derivatives",
    "approximate Helly theorem small subset convex optimization constraint violation distance",
    "support constraints convex programs essential set compression scenario optimization",
    "oracle efficient smallest minimal unsatisfiable subsets correction sets hitting set",
    "geometric hitting set d intervals piercing numbers transversals separated intervals",
    "sparse certificates conic optimization infeasibility cardinality support",
    "trajectory simplification bounded acceleration speed error optimal subsequence continuous",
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
