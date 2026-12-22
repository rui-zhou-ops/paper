"""Fetch the MDPI ACS release linked by Mathematics and prepare local dependencies."""

from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
URL = "https://res.mdpi.com/data/MDPI_template_ACS.zip?v=20261215"
SHA256 = "de5e6c4b0f9c815c873912566f05a1177ad3333f3ae652bdf5a82ada7871133b"
UPSTREAM_EXAMPLE = "template_ACS_2027.tex"
REQUIRED_FILES = {"Definitions/mdpi.cls", "Definitions/mdpi.bst", "Definitions/journalnames.tex"}


def read_release(archive_path):
    if archive_path is not None:
        return archive_path.read_bytes()
    request = Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=40) as response:
        return response.read()


def install_release(contents, destination):
    if hashlib.sha256(contents).hexdigest() != SHA256:
        raise ValueError("The archive does not match the verified MDPI ACS release dated 2026-12-15.")

    files = {}
    with ZipFile(BytesIO(contents)) as archive:
        if not REQUIRED_FILES.issubset(archive.namelist()):
            raise ValueError("The archive is missing required MDPI class or bibliography files.")
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if path.parts[0] == "Definitions" and not entry.is_dir():
                if ".." in path.parts or "\\" in entry.filename:
                    raise ValueError(f"Unexpected archive path: {entry.filename}")
                files[destination.joinpath(*path.parts)] = archive.read(entry)
        files[destination / "official-example.tex"] = archive.read(UPSTREAM_EXAMPLE)

    for path, data in files.items():
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Existing file differs from the official release: {path}")
    for path, data in files.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print(f"Prepared {len(files)} MDPI files in {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use the matching official ZIP from disk.")
    args = parser.parse_args()
    try:
        install_release(read_release(args.archive), ROOT)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Template preparation failed: {error}\n")


if __name__ == "__main__":
    main()
