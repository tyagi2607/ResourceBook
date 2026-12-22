"""
publish_checks.py — citation, unit, period, and sanity rules before a number goes live.

A failed check keeps the previously published value. Seed or provisional figures
are not treated as a filing baseline for the 40% move test, so the first filing
backfill can replace them. Later filing-to-filing moves above 40% are rejected.
"""

from __future__ import annotations

# Wide bands. Values outside these are treated as a unit or extraction error.
SANITY_BANDS: dict[str, tuple[float, float]] = {
    "cash_musd": (0, 80_000),
    "debt_musd": (0, 80_000),
    "shares_outstanding_m": (1, 20_000),
    "revenue_musd": (-100, 80_000),
    "net_income_musd": (-20_000, 40_000),
    "operating_cash_flow_musd": (-20_000, 40_000),
    "capex_musd": (0, 40_000),
    "free_cash_flow_derived_musd": (-40_000, 40_000),
    "free_cash_flow_reported_musd": (-40_000, 40_000),
    "aisc_per_oz": (200, 4_000),
    "production_koz": (0, 20_000),
    "reserves_moz": (0, 500),
    "resources_mi_moz": (0, 500),
    "resources_inferred_moz": (0, 500),
    "geo_sold": (0, 5_000_000),
    "cash_cost_per_geo": (0, 3_000),
    "npv_5pct_musd": (-5_000, 50_000),
    "irr_pct": (0, 200),
    "initial_capex_musd": (0, 40_000),
}

# Annual screener fields must not be replaced by a single quarter.
ANNUAL_SCREENER_METRICS = {
    "aisc_per_oz",
    "production_koz",
    "reserves_moz",
    "geo_sold",
    "cash_cost_per_geo",
}


def sanity_ok(metric: str, value: float) -> bool:
    band = SANITY_BANDS.get(metric)
    if band is None:
        return True
    low, high = band
    return low <= value <= high


def move_too_large(prior: float | None, new: float, *, prior_is_filing: bool) -> bool:
    if not prior_is_filing or prior is None or prior == 0:
        return False
    return abs(new - prior) / abs(prior) > 0.40


def citation_ok(source_url: str | None, quote: str | None, period_end: str | None) -> bool:
    return bool(source_url and source_url.startswith("http") and quote and quote.strip() and period_end)


def annual_metric_allowed(metric: str, period_type: str, form_type: str | None) -> bool:
    """Quarterly production/AISC may be stored in history; the screener annual fields may not."""
    if metric not in ANNUAL_SCREENER_METRICS:
        return True
    if period_type == "year":
        return True
    form = (form_type or "").upper()
    return form in {"10-K", "40-F", "20-F", "AIF", "ANNUAL"}
