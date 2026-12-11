"""
seed_database.py — load the starter CSVs in data/seed/ into Supabase.

Run from the repo root (after the schema migration has been applied):
    .venv\\Scripts\\python scripts\\seed_database.py

Safe to re-run: rows are UPSERTed (matched on their key and updated), so editing
a CSV and running this again updates the database instead of duplicating rows.

Load order matters: `commodities` first, because the other tables reference it
(foreign keys), the same way you load dimension tables before fact tables.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import requests

from supabase_rest import REPO_ROOT, count_rows, headers, table_url, upsert_rows

SEED_DIR = REPO_ROOT / "data" / "seed"

# (table, csv file, conflict key used to match existing rows)
# Load order: commodities first (FK parent), then companies before mine/people/sources.
SEED_TABLES = [
    ("commodities", "commodities.csv", "slug"),
    ("vehicles", "vehicles.csv", "symbol"),
    ("miner_etfs", "miner_etfs.csv", "symbol"),
    ("companies", "companies.csv", "symbol"),
    ("dealers", "dealers.csv", "name,country"),
    ("company_mines", "company_mines.csv", "company_symbol,mine_slug"),
    ("company_people", "company_people.csv", "company_symbol,role,name"),
    ("company_sources", "company_sources.csv", "company_symbol,kind,url"),
]

# Prefer real columns (migration 20261211000000_*). Until applied, stash in metadata.
COMPANY_OPTIONAL_COLUMNS = (
    "study_gold_price_usd",
    "resources_mi_moz",
    "resources_inferred_moz",
)


def read_csv(path: Path) -> list[dict]:
    """
    Read a CSV into a list of dicts.

    Blank cells become None (SQL NULL). "true"/"false" become booleans. Numbers stay
    as text — Postgres converts them to the column's numeric type on insert.
    """
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for line_no, raw in enumerate(reader, start=2):
            # Extra commas produce a list under key None — fail with a clear line number.
            if None in raw:
                sys.exit(
                    f"{path.name} line {line_no}: too many fields "
                    f"(extra={raw[None]!r}). Check commas / quoting."
                )
            row = {}
            for column, value in raw.items():
                value = (value or "").strip()
                if value == "":
                    row[column] = None
                elif value.lower() in ("true", "false"):
                    row[column] = value.lower() == "true"
                else:
                    row[column] = value
            rows.append(row)
        return rows


def companies_has_column(column: str) -> bool:
    response = requests.get(
        table_url("companies"),
        params={"select": column, "limit": "1"},
        headers=headers("secret"),
        timeout=30,
    )
    if response.status_code == 200:
        return True
    if response.status_code == 400 and "does not exist" in response.text:
        return False
    sys.exit(f"Could not probe companies.{column}: {response.status_code} {response.text}")


def prepare_company_rows(rows: list[dict]) -> list[dict]:
    """
    Map CSV fields onto live schema.

    New developer/explorer columns land in metadata until the SQL migration is applied.
    Construction study_stage falls back to FS (+ metadata flag) if the check constraint
    has not been widened yet.
    """
    present = {col: companies_has_column(col) for col in COMPANY_OPTIONAL_COLUMNS}
    missing = [col for col, ok in present.items() if not ok]
    if missing:
        print(f"  (note) companies missing columns {missing} — storing in metadata until migration")

    # Construction is added in the same migration as study_gold_price_usd.
    allow_construction = present.get("study_gold_price_usd", False)

    prepared: list[dict] = []
    for raw in rows:
        row = dict(raw)
        meta: dict = {}

        for col in COMPANY_OPTIONAL_COLUMNS:
            value = row.pop(col, None)
            if value is None:
                continue
            # Always mirror into metadata so the app can read before/without migration select.
            meta[col] = float(value)
            if present[col]:
                row[col] = value

        stage = row.get("study_stage")
        if stage == "Construction" and not allow_construction:
            meta["study_stage_detail"] = "Construction"
            row["study_stage"] = "FS"

        # PostgREST batch upsert requires identical keys on every object.
        row["metadata"] = meta
        prepared.append(row)

    keys = sorted({key for row in prepared for key in row})
    return [{key: row.get(key) for key in keys} for row in prepared]

def main() -> None:
    print("Seeding Supabase from data/seed/ ...\n")
    for table, filename, conflict_key in SEED_TABLES:
        rows = read_csv(SEED_DIR / filename)
        if table == "companies":
            rows = prepare_company_rows(rows)
        upsert_rows(table, rows, on_conflict=conflict_key)
        total = count_rows(table, key_kind="secret")
        print(f"  {table:<12} {len(rows):>3} rows from CSV  ->  {total:>3} rows in table")
    print("\nDone. Run scripts\\check_database.py to verify public read access.")
    print(
        "If developer columns were stashed in metadata, apply "
        "supabase/migrations/20261211000000_developer_explorer_metrics.sql then re-seed."
    )


if __name__ == "__main__":
    main()
