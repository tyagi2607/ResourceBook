"""
publish_fundamentals.py — promote candidate filing metrics and events after checks.

Writes accepted periods to company_fundamentals_history, updates the latest
companies snapshot, publishes cited events, and refreshes current holdings.
A rejected candidate does not blank the value already on the site.
Investor presentation observations and events are never published.

    python scripts/publish_fundamentals.py
"""

from __future__ import annotations

from collections import defaultdict

from publish_checks import annual_metric_allowed, citation_ok, move_too_large, sanity_ok
from supabase_rest import run_job, select_rows, update_row, upsert_rows

COMPANY_SNAPSHOT = {
    "cash_musd": ("point_in_time", "quarter", "year"),
    "debt_musd": ("point_in_time", "quarter", "year"),
    "shares_outstanding_m": ("point_in_time", "quarter", "year"),
    "aisc_per_oz": ("year",),
    "production_koz": ("year",),
    "reserves_moz": ("year",),
    "resources_mi_moz": ("year", "point_in_time"),
    "resources_inferred_moz": ("year", "point_in_time"),
    "aisc_gold_price_usd": ("year",),
    "npv_5pct_musd": ("year", "point_in_time"),
    "irr_pct": ("year", "point_in_time"),
    "initial_capex_musd": ("year", "point_in_time"),
    "study_gold_price_usd": ("year", "point_in_time"),
    "cash_runway_months": ("quarter", "point_in_time", "year"),
}

HISTORY_METRICS = [
    "cash_musd",
    "debt_musd",
    "shares_outstanding_m",
    "revenue_musd",
    "net_income_musd",
    "operating_cash_flow_musd",
    "capex_musd",
    "free_cash_flow_derived_musd",
    "free_cash_flow_reported_musd",
    "aisc_per_oz",
    "production_koz",
    "reserves_moz",
    "resources_mi_moz",
    "resources_inferred_moz",
    "npv_5pct_musd",
    "irr_pct",
    "initial_capex_musd",
    "cash_runway_months",
    "geo_sold",
    "cash_cost_per_geo",
]


def _prior_is_filing(source: str | None) -> bool:
    return bool(source and source.startswith("filing:"))


def _prefer(rows: list[dict]) -> dict | None:
    """SEC XBRL wins over Gemini for the same metric and period when both exist."""
    if not rows:
        return None
    ranked = sorted(rows, key=lambda row: (0 if row["source_kind"] == "sec_xbrl" else 1, row["id"]))
    return ranked[0]


def _all_rows(table: str, params: dict[str, str]) -> list[dict]:
    rows: list[dict] = []
    last_id = 0
    while True:
        page = select_rows(table, {**params, "id": f"gt.{last_id}", "order": "id.asc", "limit": "1000"})
        if not page:
            return rows
        rows.extend(page)
        last_id = page[-1]["id"]


def presentation_document_ids() -> set[int]:
    rows = _all_rows("filing_documents", {"select": "id", "form_type": "eq.PRESENTATION"})
    return {row["id"] for row in rows}


def is_presentation_row(row: dict, presentation_ids: set[int]) -> bool:
    return (
        row.get("source_kind") == "presentation"
        or row.get("status") == "narrative"
        or (row.get("document_id") is not None and row.get("document_id") in presentation_ids)
    )


def publish_observations() -> int:
    companies = {
        row["symbol"]: row
        for row in select_rows(
            "companies",
            {"select": "symbol,tier,fundamentals_source,cash_musd,debt_musd,shares_outstanding_m,aisc_per_oz,production_koz,reserves_moz"},
        )
    }
    candidates = select_rows(
        "company_metric_observations",
        {
            "select": "*",
            "status": "eq.candidate",
            "source_kind": "neq.presentation",
            "order": "period_end.asc",
        },
    )
    presentation_ids = presentation_document_ids()

    accepted: list[dict] = []
    for row in candidates:
        if is_presentation_row(row, presentation_ids):
            continue
        metric = row["metric"]
        value = float(row["value"])
        reason = None
        if not citation_ok(row.get("source_url"), row.get("source_quote"), row.get("period_end")):
            reason = "missing citation, quote, or period"
        elif not sanity_ok(metric, value):
            reason = "outside sanity band"
        elif metric in COMPANY_SNAPSHOT and row["period_type"] == "quarter" and metric in {
            "aisc_per_oz",
            "production_koz",
            "reserves_moz",
        }:
            # Quarterly operating figures stay in history; they do not replace the annual screener.
            reason = None
        company = companies.get(row["company_symbol"]) or {}
        prior = company.get(metric)
        prior_value = float(prior) if prior is not None else None
        if reason is None and metric in company and move_too_large(
            prior_value, value, prior_is_filing=_prior_is_filing(company.get("fundamentals_source"))
        ):
            reason = "move larger than 40% versus the published filing value"
        if reason:
            update_row(
                "company_metric_observations",
                {"id": str(row["id"])},
                {"status": "rejected", "reject_reason": reason},
            )
            print(f"  reject {row['company_symbol']} {metric} {row['period_end']}: {reason}")
            continue
        accepted.append(row)

    # One winner per symbol/metric/period.
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in accepted:
        grouped[(row["company_symbol"], row["metric"], row["period_end"], row["period_type"])].append(row)

    winners = []
    for rows in grouped.values():
        winner = _prefer(rows)
        if winner:
            winners.append(winner)
            for row in rows:
                if row["id"] != winner["id"]:
                    update_row(
                        "company_metric_observations",
                        {"id": str(row["id"])},
                        {"status": "rejected", "reject_reason": "superseded by preferred source"},
                    )

    history: dict[tuple, dict] = {}
    for row in winners:
        if row["period_type"] == "ytd":
            update_row("company_metric_observations", {"id": str(row["id"])}, {"status": "published"})
            continue
        key = (row["company_symbol"], row["period_end"], row["period_type"])
        bucket = history.setdefault(
            key,
            {
                "symbol": row["company_symbol"],
                "as_of_date": row["period_end"],
                "period_type": row["period_type"],
                "source": row["source_url"],
                "source_url": row["source_url"],
                "document_id": row.get("document_id"),
            },
        )
        if row["metric"] in HISTORY_METRICS or row["metric"] in {"aisc_gold_price_usd", "study_gold_price_usd"}:
            if row["metric"] in HISTORY_METRICS:
                bucket[row["metric"]] = row["value"]
        update_row("company_metric_observations", {"id": str(row["id"])}, {"status": "published", "reject_reason": None})

    # Derived free cash flow for periods that have both operating cash flow and capex.
    for bucket in history.values():
        ocf = bucket.get("operating_cash_flow_musd")
        capex = bucket.get("capex_musd")
        if ocf is not None and capex is not None and bucket.get("free_cash_flow_derived_musd") is None:
            bucket["free_cash_flow_derived_musd"] = float(ocf) - float(capex)

    if history:
        merged = []
        for bucket in history.values():
            existing = select_rows(
                "company_fundamentals_history",
                {
                    "select": "*",
                    "symbol": f"eq.{bucket['symbol']}",
                    "as_of_date": f"eq.{bucket['as_of_date']}",
                    "period_type": f"eq.{bucket['period_type']}",
                    "limit": "1",
                },
            )
            row = dict(existing[0]) if existing else {}
            row.pop("created_at", None)
            row.pop("id", None)
            for key, value in bucket.items():
                if value is not None:
                    row[key] = value
            merged.append(row)
        keys = sorted({key for row in merged for key in row})
        upsert_rows(
            "company_fundamentals_history",
            [{key: row.get(key) for key in keys} for row in merged],
            on_conflict="symbol,as_of_date,period_type",
        )

    _update_company_snapshots(winners, companies)
    _update_royalty_rows(winners)
    return len(winners)


def _latest(rows: list[dict], metric: str, period_types: tuple[str, ...]) -> dict | None:
    matched = [row for row in rows if row["metric"] == metric and row["period_type"] in period_types]
    if not matched:
        return None
    return sorted(matched, key=lambda row: row["period_end"])[-1]


def _update_company_snapshots(winners: list[dict], companies: dict[str, dict]) -> None:
    by_symbol: dict[str, list[dict]] = defaultdict(list)
    for row in winners:
        by_symbol[row["company_symbol"]].append(row)

    for symbol, rows in by_symbol.items():
        company = companies.get(symbol) or {}
        patch: dict = {}
        source_url = None
        as_of = None
        for metric, periods in COMPANY_SNAPSHOT.items():
            chosen = _latest(rows, metric, periods)
            if not chosen:
                continue
            if metric in {"aisc_per_oz", "production_koz", "reserves_moz"} and not annual_metric_allowed(
                metric, chosen["period_type"], None
            ):
                continue
            patch[metric] = chosen["value"]
            source_url = chosen["source_url"]
            as_of = chosen["period_end"]
        quarter_income = _latest(rows, "net_income_musd", ("quarter",))
        quarter_ocf = _latest(rows, "operating_cash_flow_musd", ("quarter",))
        quarter_capex = _latest(rows, "capex_musd", ("quarter",))
        quarter_reported = _latest(rows, "free_cash_flow_reported_musd", ("quarter",))
        if quarter_income:
            patch["quarter_end"] = quarter_income["period_end"]
            patch["quarter_net_income_musd"] = quarter_income["value"]
            patch["quarter_source"] = quarter_income["source_url"]
        if quarter_ocf:
            patch["quarter_operating_cash_flow_musd"] = quarter_ocf["value"]
            patch["quarter_end"] = quarter_ocf["period_end"]
        if quarter_capex:
            patch["quarter_capex_musd"] = quarter_capex["value"]
        if quarter_reported:
            patch["quarter_fcf_musd"] = quarter_reported["value"]
            patch["quarter_fcf_basis"] = "reported"
            patch["quarter_source"] = quarter_reported["source_url"]
        elif quarter_ocf and quarter_capex and quarter_ocf["period_end"] == quarter_capex["period_end"]:
            patch["quarter_fcf_musd"] = float(quarter_ocf["value"]) - float(quarter_capex["value"])
            patch["quarter_fcf_basis"] = "derived"
            patch["quarter_source"] = quarter_ocf["source_url"]
        if not patch:
            continue
        if source_url and as_of:
            patch["fundamentals_as_of"] = as_of
            patch["fundamentals_source"] = f"filing:{source_url}"
        update_row("companies", {"symbol": symbol}, patch)
        print(f"  snapshot {symbol}: {', '.join(sorted(patch))}")


def _update_royalty_rows(winners: list[dict]) -> None:
    by_symbol: dict[str, list[dict]] = defaultdict(list)
    for row in winners:
        by_symbol[row["company_symbol"]].append(row)
    for symbol, rows in by_symbol.items():
        geo = _latest(rows, "geo_sold", ("year",))
        cost = _latest(rows, "cash_cost_per_geo", ("year",))
        revenue = _latest(rows, "revenue_musd", ("year",))
        if not (geo or cost or revenue):
            continue
        patch = {
            "symbol": symbol,
            "fundamentals_source": f"filing:{(geo or cost or revenue)['source_url']}",
            "fundamentals_as_of": (geo or cost or revenue)["period_end"],
        }
        if geo:
            patch["geo_sold"] = geo["value"]
        if cost:
            patch["cash_cost_per_geo"] = cost["value"]
        if revenue:
            patch["revenue_musd"] = revenue["value"]
        upsert_rows("royalty_fundamentals", [patch], on_conflict="symbol")


def publish_events() -> int:
    events = select_rows("company_events", {"select": "*", "publish_status": "eq.candidate"})
    presentation_ids = presentation_document_ids()
    published = 0
    for event in events:
        if event.get("document_id") is not None and event["document_id"] in presentation_ids:
            update_row("company_events", {"id": str(event["id"])}, {"publish_status": "rejected"})
            continue
        if not citation_ok(event.get("source_url"), event.get("source_quote"), event.get("announced_date") or event.get("closed_date")):
            update_row(
                "company_events",
                {"id": str(event["id"])},
                {"publish_status": "rejected"},
            )
            continue
        update_row("company_events", {"id": str(event["id"])}, {"publish_status": "published"})
        published += 1
        if event["event_type"] == "equity_investment" and event["status"] == "closed" and event.get("counterparty_name"):
            upsert_rows(
                "company_holdings",
                [
                    {
                        "company_symbol": event["company_symbol"],
                        "counterparty_name": event["counterparty_name"],
                        "counterparty_ticker": event.get("counterparty_ticker"),
                        "shares": event.get("shares"),
                        "warrants": event.get("warrants"),
                        "ownership_basic_pct": event.get("ownership_basic_pct"),
                        "ownership_diluted_pct": event.get("ownership_diluted_pct"),
                        "cost_amount": event.get("cash_amount"),
                        "currency": event.get("currency"),
                        "project_name": event.get("project_name"),
                        "jurisdiction": event.get("jurisdiction"),
                        "as_of_date": event.get("closed_date") or event.get("announced_date"),
                        "source_event_id": event["id"],
                        "source_url": event["source_url"],
                    }
                ],
                on_conflict="company_symbol,counterparty_name",
            )
    return published


def main() -> None:
    def work() -> int:
        metrics = publish_observations()
        events = publish_events()
        return metrics + events

    run_job("filing_publish", work)


if __name__ == "__main__":
    main()
