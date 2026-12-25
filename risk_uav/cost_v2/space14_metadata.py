"""Normalize Crossref DOI hits. Titles and abstracts are not redistributed."""

from pathlib import Path
import sys, csv, io, json
from space14_retrieve import queries


def export(root):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n", delimiter="\t")
    writer.writerow(["query", "rank", "doi", "first_seen"])
    seen = set()
    for i in range(1, len(queries) + 1):
        rows = json.loads((root / f"cr{i}.json").read_text(encoding="utf-8-sig"))
        for j, record in enumerate(rows, 1):
            doi = record["DOI"].strip().lower().removeprefix("https://doi.org/")
            assert doi.startswith("10.")
            writer.writerow([i, j, doi, int(doi not in seen)])
            seen.add(doi)
    p = root / "snapshot.tsv"
    if p.exists():
        assert p.read_text(encoding="utf8") == out.getvalue()
    else:
        p.write_text(out.getvalue(), encoding="utf8", newline="")
    print("distinct DOI", len(seen))


if __name__ == "__main__":
    export(Path(sys.argv[1]))
