"""
filing_periods.py — turn SEC fact periods into quarter, year-to-date, or year.

Cash-flow lines on a 10-Q are usually cumulative. The standalone quarter is the
current year-to-date figure minus the prior year-to-date figure in the same
fiscal year, when that prior figure exists.
"""

from __future__ import annotations

from datetime import date


def period_type_for_span(start: str | None, end: str | None, instant: bool = False) -> str | None:
    """Classify a fact by its start/end dates. Instant facts are point-in-time."""
    if instant or not start or not end:
        return "point_in_time" if end else None
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days
    if 60 <= days <= 120:
        return "quarter"
    if 150 <= days <= 200 or 240 <= days <= 300:
        return "ytd"
    if 330 <= days <= 400:
        return "year"
    return None


def derive_standalone_quarters(ytd_rows: list[dict]) -> list[dict]:
    """
    Build standalone quarter rows from year-to-date facts.

    Each input row needs period_end, value, and fiscal-year start when known.
    Q1 year-to-date is already a standalone quarter. Later quarters subtract the
    previous year-to-date value that shares the same fiscal-year start.
    """
    by_start: dict[str, list[dict]] = {}
    for row in ytd_rows:
        start = row.get("period_start")
        if not start:
            continue
        by_start.setdefault(start, []).append(row)

    derived: list[dict] = []
    for start, rows in by_start.items():
        ordered = sorted(rows, key=lambda item: item["period_end"])
        previous_end = start
        previous_value = 0.0
        for row in ordered:
            span = (date.fromisoformat(row["period_end"]) - date.fromisoformat(previous_end)).days
            if previous_end == start and 60 <= span <= 120:
                quarter_value = float(row["value"])
            elif 60 <= span <= 120:
                quarter_value = float(row["value"]) - previous_value
            else:
                previous_end = row["period_end"]
                previous_value = float(row["value"])
                continue
            derived.append(
                {
                    **row,
                    "value": quarter_value,
                    "period_type": "quarter",
                    "basis": "derived_from_ytd",
                }
            )
            previous_end = row["period_end"]
            previous_value = float(row["value"])
    return derived
