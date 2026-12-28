"""Public title discovery, private cache. Deduplicate by DOI against both prior lists."""

from pathlib import Path
import sys, json, csv
import space14_retrieve as cr

QUERIES = [
    "discrete time double integrator reachable sets bounded velocity acceleration state transfer",
    "interpolation prescribed endpoint velocities bounded acceleration time optimal shortcuts",
    "Lipschitz selection bounded integrals reachable set trajectory velocity acceleration discrete time",
    "kinodynamic steering fixed duration trajectory velocity interpolation double integrator",
    "irreducible infeasible subsystems minimum hitting sets alternative polyhedron",
    "minimum unsatisfiable subset implicit hitting sets disjoint cores correction subsets",
    "interval hypergraphs minimum transversal diameter ordered hitting sets",
    "smallest unsatisfiable subset local search replacement transition constraints",
    "Chebyshev approximation one point exchange algorithm multivariate discrete minimax",
    "coresets local search swaps active set minimum enclosing ball approximation",
    "finiteness principles bounded derivatives Lipschitz selections almost isometric extension",
    "localization lower norm band operators norm attaining vectors finite intervals",
]


def archive(dest, path):
    cr.queries = QUERIES
    cr.run(dest)
    seen = set()

    def doi(x):
        return x.strip().lower().removeprefix("https://doi.org/")

    for name in (
        "space18/literature.tsv",
        "space19/discovery.tsv",
        "space19e/discovery.tsv",
    ):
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
        w.writerow(("query", "rank", "DOI", "in_prior"))
        w.writerows(rows)
    print(len(rows), len(current), len(current - seen))


if __name__ == "__main__":
    archive(*map(Path, sys.argv[1:]))
