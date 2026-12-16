#!/usr/bin/env python3
"""Initialize or reset the Dhrubotara synthetic lab database and load fixtures."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from db import DEFAULT_DATA_DIR, DEFAULT_DB_PATH, init_db, load_synthetic_fixtures


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Initialize/reset the synthetic SQLite database for Dhrubotara lab."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"SQLite database path (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help=f"Synthetic fixture directory (default: {DEFAULT_DATA_DIR})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing database file before initializing and seeding.",
    )
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="Create schema only without loading synthetic records.",
    )
    args = parser.parse_args()

    db_path = init_db(args.db, reset=args.reset)
    print(f"Initialized database schema at {db_path}")

    if not args.schema_only:
        counts = load_synthetic_fixtures(db_path=db_path, data_dir=args.data_dir)
        print(
            "Seeded synthetic fixtures: "
            f"{counts['branches']} branches, "
            f"{counts['patients']} patients, "
            f"{counts['reports']} reports."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
