"""Refresh optional title search using the same public Crossref client as stage 14."""

import space14_retrieve as client
from pathlib import Path
import sys, json

queries = [
    "Lipschitz selections finiteness principle",
    "sharp finiteness Whitney extension Lipschitz constants",
    "optimal Lipschitz selections convex sets",
    "Helly theorem Lipschitz selection",
    "approximate Helly theorem convex sets",
    "vector valued Chebyshev approximation uniform approximation",
    "motion physically consistent trajectories uncertain points",
    "imprecise trajectories moving objects speed bounded",
    "physical constraints trajectory segmentation minimum outlier",
    "speed acceleration constraints time series data cleaning",
    "interval piercing covering Gallai theorem",
    "optimal segmentation trajectories monotone criteria",
    "tracking moving disks speed constraints",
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
        "\n".join(lines).replace("\\t", "\t") + "\n", encoding="utf8"
    )
