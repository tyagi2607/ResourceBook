"""
fetch_filings.py — download new SEC, IR, and allowlisted filing documents.

Weekday job. A file already stored under the same content hash is skipped, so
Gemini is not asked to read the same PDF twice.

    python scripts/fetch_filings.py
    python scripts/fetch_filings.py --backfill
    python scripts/fetch_filings.py --symbol XYZ

Needs NEXT_PUBLIC_SUPABASE_URL, SUPABASE_SECRET_KEY, and a declared SEC_USER_AGENT.
Files go to Cloudflare R2 when the R2 settings exist, otherwise to the private
Supabase `filings` bucket. Needs migrations 20261222000000 and 20261228000000.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import filing_storage
from filing_http import download_bytes, sec_get, sha256_hex
from filing_presentations import find_newest_presentation
from supabase_rest import run_job, select_rows, upsert_rows

WATCH_FORMS = {"10-K", "10-Q", "40-F", "20-F", "6-K", "8-K", "10-K/A", "10-Q/A", "40-F/A"}
IR_KEYWORDS = (
    "result",
    "reserve",
    "resource",
    "annual",
    "aif",
    "md&a",
    "mda",
    "quarter",
    "technical",
    "feasibility",
    "pea",
    "pfs",
    "investment",
    "acquisition",
    "financial",
)
MAX_IR_DOCS = 8
BACKFILL_DAYS = 400
DAILY_DAYS = 21


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._href = href
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = None
            self._text = []


def _known_documents() -> tuple[set[str], set[str]]:
    """Every stored content hash and URL, read in pages past the REST row limit."""
    hashes: set[str] = set()
    urls: set[str] = set()
    offset = 0
    while True:
        rows = select_rows(
            "filing_documents",
            {
                "select": "content_hash,source_url",
                "order": "id.asc",
                "limit": "1000",
                "offset": str(offset),
            },
        )
        if not rows:
            return hashes, urls
        offset += len(rows)
        hashes.update(row["content_hash"] for row in rows if row.get("content_hash"))
        urls.update(row["source_url"] for row in rows if row.get("source_url"))


def upload_filing(path: str, payload: bytes, content_type: str) -> str:
    try:
        return filing_storage.upload(path, payload, content_type)
    except filing_storage.StorageError as error:
        sys.exit(str(error))


def store_document(
    *,
    symbol: str,
    source_system: str,
    source_url: str,
    payload: bytes,
    content_type: str,
    form_type: str | None,
    accession: str | None,
    title: str | None,
    filed_date: str | None,
    period_end: str | None,
    known_hashes: set[str],
) -> bool:
    digest = sha256_hex(payload)
    if digest in known_hashes:
        return False
    suffix = "pdf" if "pdf" in content_type or urlparse(source_url).path.lower().endswith(".pdf") else "html"
    storage_path = f"{symbol}/{digest}.{suffix}"
    backend = upload_filing(storage_path, payload, content_type)
    upsert_rows(
        "filing_documents",
        [
            {
                "company_symbol": symbol,
                "source_system": source_system,
                "form_type": form_type,
                "accession": accession,
                "source_url": source_url,
                "title": title,
                "period_end": period_end,
                "filed_date": filed_date,
                "content_hash": digest,
                "storage_path": storage_path,
                "storage_backend": backend,
                "mime_type": content_type,
                "extract_status": "pending",
            }
        ],
        on_conflict="company_symbol,source_url",
        ignore_duplicates=True,
    )
    known_hashes.add(digest)
    return True


def _recent_sec_filings(cik: str, since: date) -> list[dict]:
    padded = cik.zfill(10)
    response = sec_get(f"https://data.sec.gov/submissions/CIK{padded}.json")
    if not response.ok:
        print(f"  SEC submissions {padded}: HTTP {response.status_code}")
        return []
    recent = response.json().get("filings", {}).get("recent", {})
    rows = []
    for index, form in enumerate(recent.get("form", [])):
        if form not in WATCH_FORMS:
            continue
        filed = recent.get("filingDate", [None])[index]
        if not filed or date.fromisoformat(filed) < since:
            continue
        accession = recent.get("accessionNumber", [None])[index]
        primary = recent.get("primaryDocument", [None])[index]
        report = recent.get("reportDate", [None])[index]
        if not accession or not primary:
            continue
        rows.append(
            {
                "form": form,
                "filed": filed,
                "accession": accession,
                "primary": primary,
                "report": report or None,
                "cik": str(int(cik)),
            }
        )
    return rows


def _exhibit_urls(cik_unpadded: str, accession: str) -> list[tuple[str, str]]:
    nodash = accession.replace("-", "")
    index_url = f"https://www.sec.gov/Archives/edgar/data/{cik_unpadded}/{nodash}/index.json"
    response = sec_get(index_url)
    if not response.ok:
        return []
    items = response.json().get("directory", {}).get("item", [])
    found: list[tuple[str, str]] = []
    for item in items:
        name = item.get("name") or ""
        lowered = name.lower()
        if not (lowered.endswith(".pdf") or lowered.endswith(".htm") or lowered.endswith(".html")):
            continue
        if "index" in lowered:
            continue
        # Prefer exhibits and the primary financial document; skip tiny XBRL viewers.
        if lowered.endswith(".xml") or "filingsummary" in lowered:
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{cik_unpadded}/{nodash}/{name}"
        found.append((url, name))
    return found[:12]


def fetch_sec(symbol: str, cik: str, since: date, known_hashes: set[str], known_urls: set[str]) -> int:
    stored = 0
    for filing in _recent_sec_filings(cik, since):
        docs = _exhibit_urls(filing["cik"], filing["accession"])
        if not docs:
            nodash = filing["accession"].replace("-", "")
            primary_url = (
                f"https://www.sec.gov/Archives/edgar/data/{filing['cik']}/{nodash}/{filing['primary']}"
            )
            docs = [(primary_url, filing["primary"])]
        for url, name in docs:
            if url in known_urls:
                continue
            try:
                payload, content_type = download_bytes(url, sec=True)
            except Exception as error:  # noqa: BLE001 — one bad exhibit must not stop the company
                print(f"  skip {symbol} {url}: {error}")
                continue
            known_urls.add(url)
            if store_document(
                symbol=symbol,
                source_system="sec",
                source_url=url,
                payload=payload,
                content_type=content_type,
                form_type=filing["form"],
                accession=filing["accession"],
                title=name,
                filed_date=filing["filed"],
                period_end=filing["report"],
                known_hashes=known_hashes,
            ):
                stored += 1
                print(f"  stored {symbol} {filing['form']} {name}")
    return stored


def _ir_candidates(index_url: str) -> list[tuple[str, str]]:
    try:
        payload, _content_type = download_bytes(index_url, sec=False)
    except Exception as error:  # noqa: BLE001
        print(f"  IR index failed {index_url}: {error}")
        return []
    parser = _LinkParser()
    parser.feed(payload.decode("utf-8", errors="replace"))
    host = urlparse(index_url).netloc
    picked: list[tuple[str, str]] = []
    for href, text in parser.links:
        absolute = urljoin(index_url, href)
        blob = f"{absolute} {text}".lower()
        if not any(keyword in blob for keyword in IR_KEYWORDS):
            continue
        if not (absolute.lower().endswith(".pdf") or "news" in blob or "release" in blob):
            continue
        if urlparse(absolute).netloc and urlparse(absolute).netloc != host and "q4cdn" not in absolute and "sec.gov" not in absolute:
            # Still allow CDN and SEC copies linked from the IR page.
            if not absolute.lower().endswith(".pdf"):
                continue
        picked.append((absolute, text or absolute))
        if len(picked) >= MAX_IR_DOCS:
            break
    return picked


def fetch_ir(symbol: str, index_url: str, known_hashes: set[str], known_urls: set[str]) -> int:
    stored = 0
    for url, title in _ir_candidates(index_url):
        if url in known_urls:
            continue
        try:
            payload, content_type = download_bytes(url, sec="sec.gov" in url)
        except Exception as error:  # noqa: BLE001
            print(f"  skip {symbol} IR {url}: {error}")
            continue
        # HTML news pages are kept only when they look like a release; PDFs always.
        if "pdf" not in content_type and not url.lower().endswith(".pdf") and len(payload) < 1500:
            continue
        known_urls.add(url)
        if store_document(
            symbol=symbol,
            source_system="ir",
            source_url=url,
            payload=payload,
            content_type=content_type,
            form_type="IR",
            accession=None,
            title=title[:300],
            filed_date=None,
            period_end=None,
            known_hashes=known_hashes,
        ):
            stored += 1
            print(f"  stored {symbol} IR {title[:80]}")
    return stored


def fetch_allowlisted_sources(symbol: str, known_hashes: set[str], known_urls: set[str]) -> int:
    """Download direct PDF links already curated in company_sources."""
    rows = select_rows(
        "company_sources",
        {"select": "url,title,kind,as_of", "company_symbol": f"eq.{symbol}"},
    )
    stored = 0
    for row in rows:
        url = row.get("url") or ""
        if not url.lower().endswith(".pdf") or url in known_urls:
            continue
        try:
            payload, content_type = download_bytes(url, sec="sec.gov" in url)
        except Exception as error:  # noqa: BLE001
            print(f"  skip {symbol} source {url}: {error}")
            continue
        known_urls.add(url)
        if store_document(
            symbol=symbol,
            source_system="sedar" if "sedar" in url else "ir",
            source_url=url,
            payload=payload,
            content_type=content_type,
            form_type=(row.get("kind") or "IR").upper(),
            accession=None,
            title=row.get("title"),
            filed_date=row.get("as_of"),
            period_end=row.get("as_of"),
            known_hashes=known_hashes,
        ):
            stored += 1
    return stored


def fetch_presentation(symbol: str, page_url: str, known_hashes: set[str], known_urls: set[str]) -> int:
    """Store the newest investor presentation. Any failure here is logged and skipped."""
    try:
        presentation = find_newest_presentation(page_url)
        if presentation is None:
            print(f"  {symbol}: no presentation PDF found on {page_url}")
            return 0
        if presentation.url in known_urls:
            return 0
        payload, content_type = download_bytes(presentation.url, sec=False)
        if not payload.lstrip()[:5].startswith(b"%PDF"):
            print(f"  skip {symbol} presentation {presentation.url}: not a PDF ({content_type})")
            return 0
        stored = store_document(
            symbol=symbol,
            source_system="ir",
            source_url=presentation.url,
            payload=payload,
            content_type="application/pdf",
            form_type="PRESENTATION",
            accession=None,
            title=presentation.title[:300],
            filed_date=presentation.dated.isoformat() if presentation.dated else None,
            period_end=None,
            known_hashes=known_hashes,
        )
    except (Exception, SystemExit) as error:  # noqa: BLE001 — presentations must not stop the run
        print(f"  skip {symbol} presentations {page_url}: {error}")
        return 0
    known_urls.add(presentation.url)
    if stored:
        print(f"  stored {symbol} PRESENTATION {presentation.title[:80]}")
    return int(stored)


def filing_sources(symbol: str | None = None) -> list[dict]:
    params = {"select": "symbol,cik,ir_index_url,sedar_search_url,presentations_url"}
    if symbol:
        params["symbol"] = f"eq.{symbol}"
    sources = select_rows("company_filing_sources", params)
    if not sources:
        if symbol:
            sys.exit(
                f"{symbol} is not in company_filing_sources. Add it to data/seed/companies.csv and "
                "data/seed/company_filing_sources.csv, then run scripts/seed_database.py."
            )
        sys.exit("company_filing_sources is empty. Apply the filing migration and re-seed.")
    return sources


def main() -> None:
    parser = argparse.ArgumentParser(description="Download new company filings")
    parser.add_argument("--backfill", action="store_true", help="Look back about 400 days on EDGAR")
    parser.add_argument(
        "--symbol",
        help="Only this companies.symbol, looking back about 400 days so a new ticker is backfilled",
    )
    args = parser.parse_args()
    symbol_filter = args.symbol.strip().upper() if args.symbol else None
    lookback = BACKFILL_DAYS if args.backfill or symbol_filter else DAILY_DAYS
    since = date.today() - timedelta(days=lookback)

    def work() -> int:
        try:
            print(f"New files go to {filing_storage.default_backend()} storage.")
        except filing_storage.StorageError as error:
            sys.exit(str(error))
        sources = filing_sources(symbol_filter)
        known_hashes, known_urls = _known_documents()
        stored = 0
        for source in sources:
            symbol = source["symbol"]
            print(f"{symbol}")
            cik = (source.get("cik") or "").strip()
            if cik:
                stored += fetch_sec(symbol, cik, since, known_hashes, known_urls)
            # Before IR, so a presentation linked from the news page is stored as PRESENTATION.
            presentations_url = (source.get("presentations_url") or "").strip()
            if presentations_url:
                stored += fetch_presentation(symbol, presentations_url, known_hashes, known_urls)
            ir_url = (source.get("ir_index_url") or "").strip()
            if ir_url:
                stored += fetch_ir(symbol, ir_url, known_hashes, known_urls)
            stored += fetch_allowlisted_sources(symbol, known_hashes, known_urls)
            # SEDAR+ has no free API. The search URL is recorded for the operator;
            # downloads come from IR and curated source links.
            if not cik and source.get("sedar_search_url"):
                print(f"  {symbol}: no CIK; using IR and curated PDF links (SEDAR+ has no free API)")
        return stored

    run_job("filing_fetch", work)


if __name__ == "__main__":
    main()
