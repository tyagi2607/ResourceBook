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

from supabase_rest import REPO_ROOT, count_rows, headers, select_rows, table_url, upsert_rows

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
    ("company_filing_sources", "company_filing_sources.csv", "symbol"),
    ("royalty_fundamentals", "royalty_fundamentals.csv", "symbol"),
    ("company_events", "company_events.csv", "company_symbol,deal_key,status"),
    ("company_holdings", "company_holdings.csv", "company_symbol,counterparty_name"),
]

# Filing pipeline owns these once companies.fundamentals_source starts with "filing:".
FILING_OWNED_COMPANY_COLUMNS = {
    "production_koz",
    "aisc_per_oz",
    "aisc_gold_price_usd",
    "study_gold_price_usd",
    "reserves_moz",
    "resources_mi_moz",
    "resources_inferred_moz",
    "cash_musd",
    "debt_musd",
    "shares_outstanding_m",
    "npv_5pct_musd",
    "irr_pct",
    "initial_capex_musd",
    "cash_runway_months",
    "latest_assay",
    "fundamentals_as_of",
    "fundamentals_source",
    "notes",
}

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

def filing_locked_symbols() -> set[str]:
    """Companies whose fundamentals were published from a filing stay locked."""
    try:
        rows = select_rows("companies", {"select": "symbol,fundamentals_source"})
    except SystemExit:
        return set()
    locked = set()
    for row in rows:
        source = row.get("fundamentals_source") or ""
        if source.startswith("filing:"):
            locked.add(row["symbol"])
    return locked


def protect_filing_fundamentals(rows: list[dict], locked: set[str]) -> list[dict]:
    protected = []
    for row in rows:
        if row.get("symbol") not in locked:
            protected.append(row)
            continue
        kept = {key: value for key, value in row.items() if key not in FILING_OWNED_COMPANY_COLUMNS}
        protected.append(kept)
        print(f"  keeping filing fundamentals for {row.get('symbol')}")
    if not protected:
        return []
    keys = sorted({key for row in protected for key in row})
    return [{key: row.get(key) for key in keys} for row in protected]


def protect_royalty_fundamentals(rows: list[dict]) -> list[dict]:
    try:
        existing = select_rows("royalty_fundamentals", {"select": "symbol,fundamentals_source"})
    except SystemExit:
        return rows
    locked = {
        row["symbol"]
        for row in existing
        if (row.get("fundamentals_source") or "").startswith("filing:")
    }
    if not locked:
        return rows
    kept = [row for row in rows if row.get("symbol") not in locked]
    for symbol in sorted(locked):
        print(f"  keeping filing royalty fundamentals for {symbol}")
    return kept


def main() -> None:
    print("Seeding Supabase from data/seed/ ...\n")
    locked = filing_locked_symbols()
    for table, filename, conflict_key in SEED_TABLES:
        path = SEED_DIR / filename
        if not path.exists():
            print(f"  skip {table}: {filename} is missing")
            continue
        rows = read_csv(path)
        if table == "companies":
            rows = prepare_company_rows(rows)
            # Locked and unlocked rows have different columns. Upsert them apart
            # so a re-seed cannot write NULL over a filing-published fundamental.
            unlocked = [row for row in rows if row.get("symbol") not in locked]
            locked_rows = protect_filing_fundamentals(
                [row for row in rows if row.get("symbol") in locked],
                locked,
            )
            if unlocked:
                upsert_rows(table, unlocked, on_conflict=conflict_key)
            if locked_rows:
                upsert_rows(table, locked_rows, on_conflict=conflict_key)
            total = count_rows(table, key_kind="secret")
            print(f"  {table:<12} {len(rows):>3} rows from CSV  ->  {total:>3} rows in table")
            continue
        if table == "royalty_fundamentals":
            rows = protect_royalty_fundamentals(rows)
        if table in {"company_filing_sources", "royalty_fundamentals", "company_events", "company_holdings"}:
            company_symbols = {row["symbol"] for row in read_csv(SEED_DIR / "companies.csv")}
            key = "symbol" if table in {"company_filing_sources", "royalty_fundamentals"} else "company_symbol"
            missing = sorted({row.get(key) for row in rows if row.get(key) not in company_symbols})
            if missing:
                sys.exit(
                    f"{filename} uses symbols that are not in companies.csv: {', '.join(missing)}. "
                    "Use the companies.symbol value, such as SGD.TO, not the display ticker."
                )
        if not rows:
            print(f"  {table:<24} 0 rows to write")
            continue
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
