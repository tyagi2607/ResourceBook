"""
fetch_vehicle_nav.py — dated issuer NAVs for PHYS and MNT into Supabase.

Yahoo's fund NAV is undated and is never stored (docs/10-gold-physical.md).
This job loads the issuer's published NAV *with its date* for the two funds
where premium/discount can meaningfully drift from zero:

    PHYS / PHYS.TO   Sprott Physical Gold Trust   (sprott.com fund page)
    MNT.TO           Royal Canadian Mint gold ETR (reserves.mint.ca SwapNav JSON)

For each fund it:
    1. updates vehicles.nav_per_share + vehicles.nav_as_of
    2. patches vehicle_daily.nav_per_share on that same as_of_date
       (Postgres then computes premium_discount_pct from that day's close)

Run from the repo root (after yahoo_daily so the daily close row exists):
    .venv\\Scripts\\python scripts\\fetch_vehicle_nav.py

Safe to re-run: updates are keyed by symbol / (symbol, as_of_date).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

import requests

from supabase_rest import run_job, select_rows, update_row

JOB = "vehicle_nav_daily"
USER_AGENT = "ResourceBook/0.1 (educational; contact via GitHub tyagi2607/ResourceBook)"

SPROTT_PHYS_URL = (
    "https://sprott.com/investment-strategies/exchange-listed-products/"
    "physical-bullion-funds/gold/"
)
MINT_SWAP_NAV_URL = "https://www.reserves.mint.ca/umbraco/surface/home/SwapNav"

# Sprott publishes one USD NAV and one CAD NAV for the same trust.
SPROTT_TARGETS = (
    {"symbol": "PHYS", "currency": "USD", "section": "Previous Close NYSE Arca"},
    {"symbol": "PHYS.TO", "currency": "CAD", "section": "Previous Close TSX"},
)


@dataclass(frozen=True)
class IssuerNav:
    symbol: str
    nav_per_share: float
    as_of: str  # YYYY-MM-DD
    source: str


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*"})
    return session


def _parse_money(text: str) -> float | None:
    match = re.search(r"\$([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)", text)
    if not match:
        return None
    return float(match.group(1).replace(",", ""))


def _parse_sprott_date(html: str) -> str | None:
    """
    Prefer the NYSE 'Data last updated <Weekday, Month Day, Year>' line;
    fall back to the page 'As of <Month Day, Year>' headline.
    """
    patterns = [
        r"Data last updated\s+[A-Za-z]+,\s+([A-Za-z]+ \d{1,2}, \d{4})",
        r"As of\s+([A-Za-z]+ \d{1,2}, \d{4})",
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if not match:
            continue
        try:
            return datetime.strptime(match.group(1), "%B %d, %Y").date().isoformat()
        except ValueError:
            continue
    return None


def _nav_from_sprott_section(html: str, section_heading: str) -> float | None:
    """
    Inside the named pricing section, take the first 'Net Asset Value per Unit'
    dollar amount. Sections are delimited by <h2>…</h2> blocks on the Sprott page.
    """
    heading = re.search(
        re.escape(section_heading) + r".{0,80}?</h2>(.*?)(?:<h2\b|$)",
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not heading:
        return None
    block = heading.group(1)
    nav_label = re.search(
        r"Net Asset Value per Unit</h3>\s*<h4>\s*(\$[0-9,]+\.[0-9]+)",
        block,
        flags=re.IGNORECASE,
    )
    if not nav_label:
        return None
    return _parse_money(nav_label.group(1))


def fetch_sprott_phys(session: requests.Session) -> list[IssuerNav]:
    response = session.get(SPROTT_PHYS_URL, timeout=45)
    response.raise_for_status()
    html = response.text
    as_of = _parse_sprott_date(html)
    if not as_of:
        raise RuntimeError("Sprott PHYS page: could not parse NAV date")

    rows: list[IssuerNav] = []
    for target in SPROTT_TARGETS:
        nav = _nav_from_sprott_section(html, target["section"])
        if nav is None or nav <= 0:
            raise RuntimeError(
                f"Sprott PHYS page: missing {target['currency']} NAV "
                f"(section {target['section']!r})"
            )
        rows.append(
            IssuerNav(
                symbol=target["symbol"],
                nav_per_share=round(nav, 4),
                as_of=as_of,
                source="sprott",
            )
        )
    return rows


def fetch_mint_mnt(session: requests.Session) -> IssuerNav:
    """
    Mint SwapNav JSON returns a dated CAD NAV for MNT when Currency=CAD.
    (Currency=USD returns the MNT.U figure; we only seed MNT.TO.)
    """
    response = session.get(
        MINT_SWAP_NAV_URL,
        params={"Currency": "CAD", "Metal": "Gold", "MetalExchange": "Tsx_Gold"},
        timeout=45,
    )
    response.raise_for_status()
    payload = response.json()
    nav = _parse_money(str(payload.get("nav") or ""))
    as_of = str(payload.get("date") or "").strip()
    if nav is None or nav <= 0:
        raise RuntimeError(f"Mint SwapNav: bad nav payload {payload!r}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        raise RuntimeError(f"Mint SwapNav: bad date {as_of!r}")
    return IssuerNav(symbol="MNT.TO", nav_per_share=round(nav, 4), as_of=as_of, source="mint")


def _active_symbols() -> set[str]:
    rows = select_rows(
        "vehicles",
        {"select": "symbol", "is_active": "eq.true", "commodity_slug": "eq.gold"},
    )
    return {row["symbol"] for row in rows}


def _apply_nav(nav: IssuerNav) -> int:
    """Write current + daily NAV. Returns number of tables touched (1 or 2)."""
    update_row(
        "vehicles",
        {"symbol": nav.symbol},
        {"nav_per_share": nav.nav_per_share, "nav_as_of": nav.as_of},
    )
    written = 1

    daily = select_rows(
        "vehicle_daily",
        {
            "select": "symbol,as_of_date,close_price",
            "symbol": f"eq.{nav.symbol}",
            "as_of_date": f"eq.{nav.as_of}",
            "limit": "1",
        },
    )
    if daily:
        update_row(
            "vehicle_daily",
            {"symbol": nav.symbol, "as_of_date": nav.as_of},
            {"nav_per_share": nav.nav_per_share},
        )
        written += 1
        print(
            f"  {nav.symbol:<8} NAV {nav.nav_per_share:>8.4f}  "
            f"as_of {nav.as_of}  ({nav.source})  +daily"
        )
    else:
        print(
            f"  {nav.symbol:<8} NAV {nav.nav_per_share:>8.4f}  "
            f"as_of {nav.as_of}  ({nav.source})  "
            f"(no vehicle_daily row yet — run etl_yahoo.py first)"
        )
    return written


def refresh() -> int:
    session = _session()
    active = _active_symbols()
    fetched = [*fetch_sprott_phys(session), fetch_mint_mnt(session)]

    written = 0
    for nav in fetched:
        if nav.symbol not in active:
            print(f"  (skip) {nav.symbol} not an active gold vehicle")
            continue
        written += _apply_nav(nav)
    if written == 0:
        raise RuntimeError("No issuer NAVs written (no matching active vehicles?)")
    return written


def main() -> None:
    run_job(JOB, refresh)


if __name__ == "__main__":
    main()
