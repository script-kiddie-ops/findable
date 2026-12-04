"""Container liveness: schema revision only."""

from __future__ import annotations

import sys
from pathlib import Path

from findable.store import open_writer, read_ontology_revision

EXPECTED_ONTOLOGY_REVISION = "2026-11-23"


def check_database(db_path: Path | str) -> bool:
    path = Path(db_path)
    if not path.is_file():
        return False
    conn = open_writer(path)
    try:
        revision = read_ontology_revision(conn)
        return revision == EXPECTED_ONTOLOGY_REVISION
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        return 2
    return 0 if check_database(args[0]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
