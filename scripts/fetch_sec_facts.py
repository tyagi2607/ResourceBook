"""
fetch_sec_facts.py — cash, debt, shares, earnings, operating cash flow, and capex
from the free SEC company-facts feed.

Writes candidate rows to company_metric_observations. Missing tags are left for
the Gemini filing extract. Year-to-date cash-flow facts are stored, and a
standalone quarter is derived when the prior year-to-date fact exists.

    python scripts/fetch_sec_facts.py
"""

from __future__ import annotations

import sys

from filing_http import sec_get
from filing_periods import derive_standalone_quarters, period_type_for_span
from supabase_rest import delete_rows, run_job, select_rows

# metric -> list of (taxonomy, tag, unit, scale). Scale converts the raw fact
# into the unit the observation stores.
FACT_MAP: dict[str, list[tuple[str, str, str, float]]] = {
    "cash_musd": [
        ("us-gaap", "CashAndCashEquivalentsAtCarryingValue", "USD", 1e-6),
        ("us-gaap", "CashCashEquivalentsAndShortTermInvestments", "USD", 1e-6),
        ("ifrs-full", "CashAndCashEquivalents", "USD", 1e-6),
        ("ifrs-full", "Cash", "USD", 1e-6),
    ],
    "debt_musd": [
        ("us-gaap", "LongTermDebt", "USD", 1e-6),
        ("us-gaap", "LongTermDebtNoncurrent", "USD", 1e-6),
        ("ifrs-full", "LongtermBorrowings", "USD", 1e-6),
        ("ifrs-full", "Borrowings", "USD", 1e-6),
    ],
    "shares_outstanding_m": [
        ("dei", "EntityCommonStockSharesOutstanding", "shares", 1e-6),
        ("us-gaap", "CommonStockSharesOutstanding", "shares", 1e-6),
        ("ifrs-full", "NumberOfSharesOutstanding", "shares", 1e-6),
    ],
    "revenue_musd": [
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax", "USD", 1e-6),
        ("us-gaap", "Revenues", "USD", 1e-6),
        ("ifrs-full", "Revenue", "USD", 1e-6),
    ],
    "net_income_musd": [
        ("us-gaap", "NetIncomeLoss", "USD", 1e-6),
        ("ifrs-full", "ProfitLoss", "USD", 1e-6),
        ("ifrs-full", "ProfitLossAttributableToOwnersOfParent", "USD", 1e-6),
    ],
    "operating_cash_flow_musd": [
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivities", "USD", 1e-6),
        ("ifrs-full", "CashFlowsFromUsedInOperatingActivities", "USD", 1e-6),
    ],
    "capex_musd": [
        ("us-gaap", "PaymentsToAcquireProductiveAssets", "USD", 1e-6),
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment", "USD", 1e-6),
        ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "USD", 1e-6),
    ],
}

INSTANT_METRICS = {"cash_musd", "debt_musd", "shares_outstanding_m"}
FLOW_METRICS = {"revenue_musd", "net_income_musd", "operating_cash_flow_musd", "capex_musd"}


def _facts_for(companyfacts: dict, taxonomy: str, tag: str, unit: str) -> list[dict]:
    node = companyfacts.get("facts", {}).get(taxonomy, {}).get(tag)
    if not node:
        return []
    units = node.get("units", {})
    if unit in units:
        return units[unit]
    # Some share counts are filed without the expected unit key.
    if len(units) == 1:
        return next(iter(units.values()))
    return []


def _latest_by_period(rows: list[dict]) -> list[dict]:
    chosen: dict[tuple, dict] = {}
    for row in rows:
        key = (row.get("start"), row.get("end"), row.get("form"))
        prior = chosen.get(key)
        if prior is None or (row.get("filed") or "") >= (prior.get("filed") or ""):
            chosen[key] = row
    return list(chosen.values())


def observations_from_facts(symbol: str, cik: str, companyfacts: dict) -> list[dict]:
    source_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik.zfill(10)}.json"
    observations: list[dict] = []
    for metric, candidates in FACT_MAP.items():
        picked: list[dict] | None = None
        picked_tag = ""
        scale = 1.0
        latest_end = ""
        # A company can keep an old US-GAAP tag and a current IFRS tag. Use the
        # tag whose newest period is the latest, not the first tag that exists.
        for taxonomy, tag, unit, tag_scale in candidates:
            rows = _facts_for(companyfacts, taxonomy, tag, unit)
            if not rows:
                continue
            tag_latest = max((row.get("end") or "") for row in rows)
            if picked is None or tag_latest > latest_end:
                picked = rows
                picked_tag = f"{taxonomy}:{tag}"
                scale = tag_scale
                latest_end = tag_latest
        if not picked:
            continue
        instant = metric in INSTANT_METRICS
        prepared: list[dict] = []
        for row in _latest_by_period(picked):
            end = row.get("end")
            if not end or row.get("val") is None:
                continue
            form = row.get("form") or ""
            if form not in {"10-K", "10-Q", "40-F", "20-F", "6-K", "8-K", "10-K/A", "10-Q/A", "40-F/A"}:
                continue
            period_type = period_type_for_span(row.get("start"), end, instant=instant or not row.get("start"))
            if period_type is None:
                continue
            prepared.append(
                {
                    "period_start": row.get("start"),
                    "period_end": end,
                    "period_type": period_type,
                    "value": float(row["val"]) * scale,
                    "form": form,
                    "filed": row.get("filed"),
                    "accession": row.get("accn"),
                }
            )
        if metric in FLOW_METRICS:
            ytd = [row for row in prepared if row["period_type"] == "ytd"]
            prepared.extend(derive_standalone_quarters(ytd))
        for row in prepared:
            observations.append(
                {
                    "company_symbol": symbol,
                    "document_id": None,
                    "metric": metric,
                    "value": round(float(row["value"]), 6),
                    "unit": "USD_m" if metric != "shares_outstanding_m" else "million_shares",
                    "currency": "USD" if metric != "shares_outstanding_m" else None,
                    "period_end": row["period_end"],
                    "period_type": row["period_type"] if row["period_type"] != "ytd" else "ytd",
                    "basis": row.get("basis") or "reported",
                    "source_kind": "sec_xbrl",
                    "source_url": source_url,
                    "source_quote": f"{picked_tag} {row.get('form')} filed {row.get('filed')} accession {row.get('accession')}",
                    "status": "candidate",
                }
            )
    return observations


def main() -> None:
    def work() -> int:
        sources = select_rows("company_filing_sources", {"select": "symbol,cik"})
        written = 0
        for source in sources:
            cik = (source.get("cik") or "").strip()
            symbol = source["symbol"]
            if not cik:
                print(f"{symbol}: no CIK, SEC facts skipped")
                continue
            padded = cik.zfill(10)
            response = sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{padded}.json")
            if not response.ok:
                print(f"{symbol}: companyfacts HTTP {response.status_code}")
                continue
            rows = observations_from_facts(symbol, padded, response.json())
            # Keep the newest few years so the table does not grow without bound
            # on every run. Upsert key includes period and source.
            rows = [row for row in rows if row["period_end"] >= "2023-01-01"]
            if not rows:
                print(f"{symbol}: no mapped facts")
                continue
            delete_rows(
                "company_metric_observations",
                {
                    "company_symbol": f"eq.{symbol}",
                    "source_kind": "eq.sec_xbrl",
                    "status": "eq.candidate",
                },
            )
            # Plain insert after deleting prior candidates. The XBRL unique
            # index is partial (document_id is null), which PostgREST upsert
            # cannot target.
            from supabase_rest import headers, request_with_retries, table_url

            for start in range(0, len(rows), 500):
                response = request_with_retries(
                    "POST",
                    table_url("company_metric_observations"),
                    fail_label="Insert SEC observations",
                    headers={**headers("secret"), "Prefer": "return=minimal"},
                    json=rows[start : start + 500],
                    timeout=30,
                )
                if not response.ok:
                    sys.exit(f"Insert SEC observations failed ({response.status_code}): {response.text[:300]}")
            written += len(rows)
            print(f"{symbol}: {len(rows)} SEC fact observations")
        if written == 0:
            print("No SEC facts written.")
        return written

    run_job("sec_company_facts", work)


if __name__ == "__main__":
    main()
