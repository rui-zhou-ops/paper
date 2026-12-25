"""Refresh optional title search using the same public Crossref client as stage 14."""

import space14_retrieve as client
from pathlib import Path
import sys, json

queries = [
    "support constraints convex scenario approach",
    "linear Chebyshev approximation discrete active sets uniform error",
    "coresets minimax fitting quasiconvex geometry",
    "trajectory segmentation monotone criteria speed acceleration",
    "imprecise trajectory simplification local global Hausdorff",
    "trajectory maximum consensus acceleration speed bounded error",
    "Lipschitz selection finiteness principle Helly",
    "approximate Helly theorem distance convex sets",
    "sparse dual certificates convex approximation",
    "minimum interval piercing packing theorem",
    "constrained Lipschitz regression bounded second derivative",
    "trajectory repair speed and acceleration constraints",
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
