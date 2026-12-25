"""Refresh optional title search using the same public Crossref client as stage 14."""

import space14_retrieve as client
from pathlib import Path
import sys, json

queries = [
    "Lipschitz selection finiteness principles planar convex sets exact constant",
    "Lipschitz selection Hausdorff distance Helly type",
    "Helly type selection theorems smooth functions bounded derivatives",
    "C1 Whitney extension finiteness principle Lipschitz gradient",
    "bounded second differences interpolation uniform approximation functions",
    "approximate Helly theorem intersection convex sets dimension free",
    "coreset constrained Chebyshev approximation uniform error",
    "optimal Lipschitz regression L infinity ordered data",
    "Lipschitz smooth isotonic regression acceleration constraints",
    "coresets trajectory simplification maximum error Fréchet",
    "coreset lower bounds for maximum fitting and shape approximation",
    "time series compression piecewise linear approximation max error",
    "coresets constrained regression convex optimization sublinear support",
    "Helly number Lipschitz selection balls convex bodies",
    "trajectory segmentation greedy speed and acceleration physical feasibility",
    "optimal control double integrator waypoint interpolation acceleration constraints",
    "time series cleaning speed constraints acceleration maximum error",
    "uniform approximation bounded second derivative splines optimal recovery",
    "viability convex process finite horizon bounded disturbances state estimation",
    "sparse certificate bounded variation optimization duality",
    "approximating shortest paths touring disks in order",
    "bounded speed trajectory interpolation uncertain points disks",
    "Helly theorem line transversals ordered congruent balls",
    "coresets additive error optimization smooth convex functions",
]
if __name__ == "__main__":
    base = Path(sys.argv[1])
    client.queries = queries
    client.run(base)
    lines = ["query\trank\tDOI"]
    for i in range(1, len(queries) + 1):
        p = base / f"cr{i}.json"
        if p.exists():
            lines.extend(
                f"{i}\\t{k}\\t" + r["DOI"].lower()
                for k, r in enumerate(json.loads(p.read_bytes()), 1)
            )
    (base / "literature.tsv").write_text(
        "\n".join(lines).replace("\\t", "\t") + "\n", encoding="utf8", newline=""
    )
