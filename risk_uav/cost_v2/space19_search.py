"""Optional Crossref title discovery. Only DOI and query/rank go to the public table."""

import space14_retrieve as client
from pathlib import Path
import csv
import json
import sys

QUERIES = [
    "sharp finiteness principle norms interpolation smooth functions nearly optimal constants",
    "Lipschitz selections graphs trees sharp Lipschitz extension constant loss",
    "Chebyshev approximation sequences bounded differences derivatives perfect splines extremal",
    "finite difference constraints near optimal uniform approximation Lipschitz regression",
    "moving disks minimum speed path through time windows acceleration reachability imprecise trajectories",
    "optimal recovery interpolation divided differences traces homogeneous Sobolev extension constants",
    "quantitative Helly convex sets distance intersection tight dimension free bounds",
    "weak coresets minimum enclosing ball sparsity optimum value convex programming",
    "Hoffman constants error bounds banded linear inequalities chain sparsification",
    "localization lower norm band dominated operators quantitative localization estimates",
    "discrete IMS localization formula partitions unity difference operators spectral gap",
    "approximate Caratheodory stratified sampling sparsification convex hull Banach space",
    "sparse dual certificates minimax approximation uniform optimal control state constraints",
    "bivariate bounded acceleration tracking points minimum time convex constraints second differences",
    "optimal Lipschitz selection intervals planar convex sets short sequences extension obstruction",
    "norm of spline interpolant bounded second derivative extremal interpolation knots Favard",
]


def run(dest):
    if (dest / "discovery.tsv").exists():
        raise FileExistsError("Use a new directory to refresh an existing archive")
    client.queries = QUERIES
    client.run(dest)
    missing = [
        i for i in range(1, len(QUERIES) + 1) if not (dest / f"cr{i}.json").exists()
    ]
    if missing:
        raise RuntimeError(
            f"Partial query set {missing}. Rerun with same cache to resume."
        )
    with (dest / "discovery.tsv").open("x", encoding="utf8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["query", "rank", "DOI"])
        for i in range(1, len(QUERIES) + 1):
            p = dest / f"cr{i}.json"
            for j, rec in enumerate(json.loads(p.read_bytes()), 1):
                w.writerow([i, j, rec["DOI"].lower().strip()])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
