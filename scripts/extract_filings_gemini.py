"""
extract_filings_gemini.py — read pending filings and write candidate metrics and events.

Uses GEMINI_API_KEY. The model must return null rather than estimate, and every
number needs a quote. A missing key, a bad key or model, or a quota error stops
this job, leaves that document pending, and leaves already published
fundamentals unchanged. Temporary failures are retried on the next run.

The same Gemini call also returns a short summary for filing_summaries.

    python scripts/extract_filings_gemini.py
    python scripts/extract_filings_gemini.py --summaries-only
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import date, datetime, timezone

import filing_storage
from supabase_rest import run_job, select_rows, update_row, upsert_rows

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_DOCS = int(os.environ.get("GEMINI_MAX_DOCS", "40"))
# Free Flash-Lite allows about 15 requests and 250,000 input tokens a minute.
# One read every 10 seconds is at most 6 a minute and about 7 minutes for 40 documents.
READ_INTERVAL_SECONDS = 10.0
MAX_READ_INTERVAL_SECONDS = 20.0
INPUT_TOKENS_PER_MINUTE = 200_000
GEMINI_TIMEOUT_MS = 120_000

DOCUMENT_COLUMNS = (
    "id,company_symbol,source_url,form_type,filed_date,period_end,storage_path,storage_backend,"
    "mime_type,extract_status,extract_message"
)
PRESENTATION = "PRESENTATION"
SUMMARY_TOPICS = ("results", "guidance", "projects", "risks", "deals")
MAX_SUMMARY_POINTS = 12
DOCUMENT_ORDER = "filed_date.desc.nullslast,id.desc"
ERROR_PAGE_SIZE = 200

RETRYABLE_PREFIX = "retryable: "
PERMANENT_PREFIX = "permanent: "

QUOTA = "quota"
TEMPORARY = "temporary"
CONFIG = "config"
PERMANENT = "permanent"

# Only numbers written as an HTTP status count, so "column 500" or "1500" do not.
_HTTP_STATUS_PATTERNS = (
    re.compile(r"^\s*([45]\d\d)(?:\s*$|\s+[A-Z]|\s*[:.\-])"),
    re.compile(
        r"(?i)\b(?:http(?:/\d(?:\.\d)?)?|status(?:[_ ]?code)?|error[_ ]?code|code|failed)"
        r"[\"']?\s*[:=(]?\s*([45]\d\d)(?![\d.])"
    ),
    re.compile(
        r"(?i)(?<![\w.])([45]\d\d)\s+(?:too many requests|request timeout|internal server error|"
        r"bad gateway|service unavailable|gateway time-?out|server error|client error|"
        r"resource_exhausted|unavailable|deadline_exceeded|internal)\b"
    ),
)
_TIMEOUT_PATTERN = re.compile(r"(?i)\b(?:time[d]?[ _-]?out|timeout|deadline[_ ]exceeded|readtimeout|connecttimeout)")
_TRANSIENT_STATUS_PATTERN = re.compile(r"\b(?:UNAVAILABLE|DEADLINE_EXCEEDED)\b")
_CONFIG_PATTERN = re.compile(
    r"(?i)api[_ ]key[_ ](?:not valid|invalid|expired)|invalid api key|API_KEY_INVALID|API_KEY_EXPIRED|"
    r"\bUNAUTHENTICATED\b|\bPERMISSION_DENIED\b|\bFAILED_PRECONDITION\b|"
    r"user location is not supported|models/[\w.-]+ is not found|is not found for API version|"
    r"model .{0,80}(?:not found|not supported|no longer available|does not exist)|"
    r"unexpected model name format"
)
_TRANSPORT_ERRORS = {"TimeoutException", "TransportError", "NetworkError", "RemoteProtocolError"}
_SCHEMA_ERROR_PATTERN = re.compile(r"\b(?:PGRST2\d\d|42P01|42703|42501|42P10)\b")
_UPSERT_FAILURE = re.compile(r"Upsert into \w+ failed \((\d{3})\): (.*)", re.S)

SCHEMA_HINT = """
Return JSON only with this shape:
{
  "period_end": "YYYY-MM-DD or null",
  "period_type": "quarter" | "year" | "point_in_time" | null,
  "currency": "USD or CAD or null",
  "metrics": [
    {"metric": "cash_musd", "value": 0, "unit": "USD_m", "quote": "short quote from the document"}
  ],
  "events": [
    {
      "event_type": "equity_investment",
      "status": "announced" | "closed" | "cancelled",
      "deal_key": "short-stable-key",
      "announced_date": "YYYY-MM-DD or null",
      "closed_date": "YYYY-MM-DD or null",
      "counterparty_name": "name or null",
      "counterparty_ticker": "ticker or null",
      "headline": "one sentence",
      "cash_amount": 0,
      "currency": "CAD",
      "shares": 0,
      "warrants": 0,
      "ownership_basic_pct": 0,
      "ownership_diluted_pct": 0,
      "project_name": "name or null",
      "jurisdiction": "place or null",
      "quote": "short quote"
    }
  ],
  "summary": {
    "text": "two or three plain-language sentences",
    "points": [
      {"topic": "results", "point": "one sentence", "quote": "short quote from the document"}
    ]
  } or null
}
Allowed metrics: cash_musd, debt_musd, shares_outstanding_m, revenue_musd, net_income_musd,
operating_cash_flow_musd, capex_musd, free_cash_flow_reported_musd, aisc_per_oz,
aisc_gold_price_usd, production_koz, reserves_moz, resources_mi_moz, resources_inferred_moz,
geo_sold, cash_cost_per_geo, npv_5pct_musd, irr_pct, initial_capex_musd, study_gold_price_usd,
cash_runway_months.
Rules:
- Use millions for money metrics ending in _musd.
- production_koz is thousands of ounces. geo_sold is ounces, not thousands.
- If a figure is not stated, omit it. Do not estimate.
- Prefer consolidated company figures over a single mine.
- An equity investment is an event. Do not put the investee's reserves into the investor's reserves.
- Every metric and event needs a quote copied from the document.
"""

SUMMARY_RULES = """
Summary rules:
- Write for a reader who is new to mining. Use only what the document says.
- Each point's topic is one of results, guidance, projects, risks, deals.
- Every point needs a quote copied from the document.
- Skip boilerplate such as forward-looking statement disclaimers.
- Return "summary": null when the document has nothing useful to report.
"""

SUMMARY_ONLY_HINT = """
Return JSON only with this shape:
{
  "period_end": "YYYY-MM-DD or null",
  "period_type": "quarter" | "year" | "point_in_time" | null,
  "summary": {
    "text": "two or three plain-language sentences",
    "points": [
      {"topic": "results", "point": "one sentence", "quote": "short quote from the document"}
    ]
  } or null
}
"""


class ExtractError(Exception):
    """A failure whose kind is already known."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


def http_status(message: str) -> int | None:
    for pattern in _HTTP_STATUS_PATTERNS:
        match = pattern.search(message)
        if match:
            return int(match.group(1))
    return None


def _kind_for_status(status: int, message: str) -> str | None:
    if status in (402, 429):
        return QUOTA
    if status == 408 or 500 <= status <= 599:
        return TEMPORARY
    if status in (401, 403) or _CONFIG_PATTERN.search(message):
        return CONFIG
    if status == 404 and re.search(r"(?i)\bmodels?\b", message):
        return CONFIG
    return None


def _kind_for_message(message: str) -> str:
    if "RESOURCE_EXHAUSTED" in message:
        return QUOTA
    status = http_status(message)
    if status is not None:
        return _kind_for_status(status, message) or PERMANENT
    if _CONFIG_PATTERN.search(message):
        return CONFIG
    if _TIMEOUT_PATTERN.search(message) or _TRANSIENT_STATUS_PATTERN.search(message):
        return TEMPORARY
    return PERMANENT


def classify_error(error: BaseException) -> str:
    if isinstance(error, ExtractError):
        return error.kind
    if isinstance(error, json.JSONDecodeError):
        return PERMANENT
    message = str(error)
    status = getattr(error, "code", None)
    if isinstance(status, int) and 400 <= status <= 599:
        if getattr(error, "status", None) == "RESOURCE_EXHAUSTED":
            return QUOTA
        return _kind_for_status(status, message) or PERMANENT
    if isinstance(error, (TimeoutError, ConnectionError)):
        return TEMPORARY
    if any(cls.__name__ in _TRANSPORT_ERRORS for cls in type(error).__mro__):
        return TEMPORARY
    return _kind_for_message(message)


def error_message(kind: str, error: BaseException) -> str:
    text = str(error).strip() or type(error).__name__
    prefix = RETRYABLE_PREFIX if kind == TEMPORARY else PERMANENT_PREFIX
    return f"{prefix}{text}"[:400]


def should_extract(status: str | None, message: str | None = None) -> bool:
    """Pending documents, and errors left by a quota or temporary failure."""
    if status == "pending":
        return True
    if status != "error" or not message:
        return False
    if message.startswith(RETRYABLE_PREFIX):
        return True
    if message.startswith(PERMANENT_PREFIX):
        return False
    return _kind_for_message(message) in (QUOTA, TEMPORARY)


def is_presentation(document: dict) -> bool:
    return (document.get("form_type") or "").upper() == PRESENTATION


def newest_documents(documents: list[dict], limit: int) -> list[dict]:
    """Presentations first, then everything else, newest first within each group."""
    unique = {row.get("id"): row for row in documents}
    ordered = sorted(
        unique.values(),
        key=lambda row: (is_presentation(row), row.get("filed_date") or "", row.get("id") or 0),
        reverse=True,
    )
    return ordered[: max(limit, 0)]


def _queue(filters: dict[str, str], limit: int) -> list[dict]:
    base = {"select": DOCUMENT_COLUMNS, **filters, "order": DOCUMENT_ORDER, "limit": str(limit)}
    presentations = [
        row
        for row in select_rows("filing_documents", {**base, "form_type": f"eq.{PRESENTATION}"})
        if is_presentation(row)
    ]
    if len(presentations) >= limit:
        return presentations
    return presentations + select_rows("filing_documents", base)


def documents_to_extract(limit: int) -> list[dict]:
    if limit <= 0:
        return []
    pending = _queue({"extract_status": "eq.pending"}, limit)
    retryable: list[dict] = [
        row
        for row in select_rows(
            "filing_documents",
            {
                "select": DOCUMENT_COLUMNS,
                "extract_status": "eq.error",
                "form_type": f"eq.{PRESENTATION}",
                "order": DOCUMENT_ORDER,
                "limit": str(ERROR_PAGE_SIZE),
            },
        )
        if is_presentation(row) and should_extract(row.get("extract_status"), row.get("extract_message"))
    ]
    offset = 0
    while len(retryable) < limit:
        page = select_rows(
            "filing_documents",
            {
                "select": DOCUMENT_COLUMNS,
                "extract_status": "eq.error",
                "order": DOCUMENT_ORDER,
                "limit": str(ERROR_PAGE_SIZE),
                "offset": str(offset),
            },
        )
        if not page:
            break
        offset += len(page)
        retryable.extend(
            row for row in page if should_extract(row.get("extract_status"), row.get("extract_message"))
        )
    return newest_documents(pending + retryable, limit)


def documents_to_summarize(limit: int) -> list[dict]:
    if limit <= 0:
        return []
    rows = _queue({"extract_status": "eq.extracted", "summary_checked_at": "is.null"}, limit)
    return newest_documents(rows, limit)


def read_interval(input_tokens: int | None) -> float:
    """Seconds between the starts of two Gemini reads."""
    token_wait = (input_tokens or 0) / INPUT_TOKENS_PER_MINUTE * 60
    return min(max(READ_INTERVAL_SECONDS, token_wait), MAX_READ_INTERVAL_SECONDS)


def download_stored(path: str, backend: str | None = None) -> bytes:
    try:
        return filing_storage.download(path, backend or filing_storage.SUPABASE)
    except filing_storage.StorageError as error:
        status = error.status or 0
        message = str(error)
        if status in (408, 429) or status >= 500:
            raise ExtractError(TEMPORARY, message) from error
        if status in (401, 403):
            raise ExtractError(CONFIG, message) from error
        raise ExtractError(PERMANENT, message) from error


def html_to_text(payload: bytes) -> str:
    text = payload.decode("utf-8", errors="replace")
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text[:120_000]


def gemini_client():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        sys.exit("Missing GEMINI_API_KEY. Add it to .env.local or the Actions secret.")
    try:
        from google import genai
        from google.genai import types

        http_options: dict = {"timeout": GEMINI_TIMEOUT_MS}
        if hasattr(types, "HttpRetryOptions"):
            # One attempt only: a 429 must stop this job instead of being retried.
            http_options["retry_options"] = {"attempts": 1}
        return genai.Client(api_key=api_key, http_options=http_options)
    except Exception as error:  # noqa: BLE001 — setup problems affect every document
        sys.exit(f"Could not start the Gemini client: {str(error)[:300]}")


def ask_gemini(
    client, document: dict, payload: bytes, usage: dict | None = None, summaries_only: bool = False
) -> dict:
    import io

    from google.genai import types

    mime = document.get("mime_type") or ""
    prompt = (
        f"Company symbol {document['company_symbol']}. Form {document.get('form_type')}. "
        f"Filed {document.get('filed_date')}. Source {document['source_url']}.\n"
        + (SUMMARY_ONLY_HINT if summaries_only else SCHEMA_HINT)
        + SUMMARY_RULES
    )
    if "pdf" in mime or (document.get("storage_path") or "").endswith(".pdf"):
        uploaded = client.files.upload(
            file=io.BytesIO(payload),
            config=types.UploadFileConfig(mime_type="application/pdf", display_name="filing.pdf"),
        )
        contents: list = [uploaded, prompt]
    else:
        contents = [prompt, html_to_text(payload)]
    response = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config={"response_mime_type": "application/json"},
    )
    if usage is not None:
        usage["input_tokens"] = getattr(getattr(response, "usage_metadata", None), "prompt_token_count", None)
    text = response.text or ""
    return json.loads(text)


def write_extract(table: str, rows: list[dict], on_conflict: str) -> None:
    """Upsert, turning a rejected payload into a failure of this document only."""
    try:
        upsert_rows(table, rows, on_conflict=on_conflict)
    except SystemExit as error:
        match = _UPSERT_FAILURE.match(str(error))
        if match and int(match.group(1)) in (400, 409, 422) and not _SCHEMA_ERROR_PATTERN.search(match.group(2)):
            raise ExtractError(PERMANENT, str(error)) from error
        raise


def _text(value) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _iso_date(value) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        return None


def validate_summary(document: dict, parsed: dict) -> dict | None:
    """A filing_summaries row, or None when the document has nothing useful."""
    summary = parsed.get("summary")
    if not isinstance(summary, dict):
        return None
    text = _text(summary.get("text"))
    raw_points = summary.get("points")
    if not text or not isinstance(raw_points, list):
        return None
    points: list[dict] = []
    for item in raw_points:
        if not isinstance(item, dict):
            continue
        topic = _text(item.get("topic")).lower()
        quote = _text(item.get("quote"))
        if not quote or topic not in SUMMARY_TOPICS:
            continue
        point = _text(item.get("point")) or quote
        points.append({"topic": topic, "point": point[:500], "quote": quote[:1000]})
        if len(points) >= MAX_SUMMARY_POINTS:
            break
    if not points:
        return None
    period_type = parsed.get("period_type")
    return {
        "document_id": document["id"],
        "company_symbol": document["company_symbol"],
        "period_end": _iso_date(parsed.get("period_end")) or _iso_date(document.get("period_end")),
        "period_type": period_type if period_type in ("quarter", "year", "point_in_time") else None,
        "summary": text[:1500],
        "points": points,
    }


def save_summary(document: dict, parsed: dict) -> int:
    if not isinstance(parsed, dict):
        raise ExtractError(PERMANENT, "Gemini response is not a JSON object")
    row = validate_summary(document, parsed)
    if row is None:
        return 0
    write_extract("filing_summaries", [row], on_conflict="document_id")
    return 1


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def mark_summary_checked(document: dict) -> None:
    update_row("filing_documents", {"id": str(document["id"])}, {"summary_checked_at": _now()})


def save_extract(document: dict, parsed: dict) -> int:
    if not isinstance(parsed, dict):
        raise ExtractError(PERMANENT, "Gemini response is not a JSON object")
    for key in ("metrics", "events"):
        items = parsed.get(key) or []
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ExtractError(PERMANENT, f"Gemini response field {key} is not a list of objects")
    period_end = parsed.get("period_end")
    period_type = parsed.get("period_type") or "year"
    currency = parsed.get("currency")
    written = 0
    presentation = is_presentation(document)
    metric_rows = []
    for item in parsed.get("metrics") or []:
        metric = item.get("metric")
        value = item.get("value")
        quote = (item.get("quote") or "").strip()
        if not metric or value is None or not quote or not period_end:
            continue
        metric_rows.append(
            {
                "company_symbol": document["company_symbol"],
                "document_id": document["id"],
                "metric": metric,
                "value": value,
                "unit": item.get("unit") or "reported",
                "currency": currency,
                "period_end": period_end,
                "period_type": period_type if period_type in {"quarter", "year", "point_in_time"} else "year",
                "basis": "reported",
                "source_kind": "presentation" if presentation else "gemini",
                "source_url": document["source_url"],
                "source_quote": quote[:1000],
                "status": "narrative" if presentation else "candidate",
            }
        )
    if metric_rows:
        write_extract(
            "company_metric_observations",
            metric_rows,
            on_conflict="company_symbol,metric,period_end,period_type,source_kind,document_id",
        )
        written += len(metric_rows)

    # Presentation deals stay in the summary. Writing them to company_events could
    # overwrite a filing's event and change company_holdings.
    for event in [] if presentation else parsed.get("events") or []:
        quote = (event.get("quote") or "").strip()
        headline = (event.get("headline") or "").strip()
        deal_key = (event.get("deal_key") or "").strip()
        status = event.get("status")
        event_type = event.get("event_type")
        if not quote or not headline or not deal_key or status not in {"announced", "closed", "cancelled"}:
            continue
        if event_type not in {
            "equity_investment",
            "acquisition",
            "asset_sale",
            "royalty_purchase",
            "equity_financing",
            "debt_issuance",
            "other",
        }:
            event_type = "other"
        write_extract(
            "company_events",
            [
                {
                    "company_symbol": document["company_symbol"],
                    "document_id": document["id"],
                    "deal_key": deal_key[:120],
                    "event_type": event_type,
                    "status": status,
                    "announced_date": event.get("announced_date"),
                    "closed_date": event.get("closed_date"),
                    "counterparty_name": event.get("counterparty_name"),
                    "counterparty_ticker": event.get("counterparty_ticker"),
                    "headline": headline[:500],
                    "cash_amount": event.get("cash_amount"),
                    "currency": event.get("currency"),
                    "shares": event.get("shares"),
                    "warrants": event.get("warrants"),
                    "ownership_basic_pct": event.get("ownership_basic_pct"),
                    "ownership_diluted_pct": event.get("ownership_diluted_pct"),
                    "project_name": event.get("project_name"),
                    "jurisdiction": event.get("jurisdiction"),
                    "source_url": document["source_url"],
                    "source_quote": quote[:1000],
                    "publish_status": "candidate",
                }
            ],
            on_conflict="company_symbol,deal_key,status",
        )
        written += 1

    try:
        written += save_summary(document, parsed)
    except ExtractError as error:
        # A bad summary does not undo the numbers already saved.
        print(f"  summary skipped {document['id']}: {error}")
    return written


def set_status(document: dict, status: str, message: str | None = None) -> None:
    values: dict = {"extract_status": status, "extract_message": message}
    if status == "extracted":
        values["summary_checked_at"] = _now()
    update_row("filing_documents", {"id": str(document["id"])}, values)


def extract_documents(documents: list[dict], client) -> int:
    written = 0
    next_read = 0.0
    for document in documents:
        path = document.get("storage_path")
        if not path:
            set_status(document, "error", f"{PERMANENT_PREFIX}missing storage path")
            continue
        usage: dict = {}
        try:
            payload = download_stored(path, document.get("storage_backend"))
            wait = next_read - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            started = time.monotonic()
            try:
                parsed = ask_gemini(client, document, payload, usage)
            finally:
                next_read = started + read_interval(usage.get("input_tokens"))
            try:
                written += save_extract(document, parsed)
            except ExtractError:
                raise
            except Exception as error:  # noqa: BLE001 — a malformed payload is this document's failure
                raise ExtractError(PERMANENT, f"Invalid extract payload: {error}") from error
        except Exception as error:  # noqa: BLE001 — keep going; leave this document marked
            kind = classify_error(error)
            detail = (str(error).strip() or type(error).__name__)[:400]
            if kind == QUOTA:
                set_status(document, "pending", detail)
                sys.exit("Gemini quota reached. Published fundamentals were left unchanged.")
            if kind == CONFIG:
                set_status(document, "pending", detail)
                sys.exit(f"Gemini extract stopped by a setup problem: {detail}")
            message = error_message(kind, error)
            print(f"  extract failed {document['id']}: {message}")
            set_status(document, "error", message)
            continue
        set_status(document, "extracted")
        print(f"  extracted {document['company_symbol']} {document['source_url']}")
    return written


def summarize_documents(documents: list[dict], client) -> int:
    """Fill in summaries for documents already extracted. Observations are not touched."""
    written = 0
    next_read = 0.0
    for document in documents:
        path = document.get("storage_path")
        if not path:
            mark_summary_checked(document)
            continue
        usage: dict = {}
        try:
            payload = download_stored(path, document.get("storage_backend"))
            wait = next_read - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            started = time.monotonic()
            try:
                parsed = ask_gemini(client, document, payload, usage, summaries_only=True)
            finally:
                next_read = started + read_interval(usage.get("input_tokens"))
            try:
                saved = save_summary(document, parsed)
            except ExtractError:
                raise
            except Exception as error:  # noqa: BLE001 — a malformed payload is this document's failure
                raise ExtractError(PERMANENT, f"Invalid summary payload: {error}") from error
        except Exception as error:  # noqa: BLE001 — keep going; leave extract_status alone
            kind = classify_error(error)
            detail = (str(error).strip() or type(error).__name__)[:400]
            if kind == QUOTA:
                sys.exit("Gemini quota reached. The next --summaries-only run carries on from here.")
            if kind == CONFIG:
                sys.exit(f"Gemini summaries stopped by a setup problem: {detail}")
            print(f"  summary failed {document['id']}: {error_message(kind, error)}")
            if kind != TEMPORARY:
                mark_summary_checked(document)
            continue
        written += saved
        mark_summary_checked(document)
        print(f"  {'summarized' if saved else 'no summary'} {document['company_symbol']} {document['source_url']}")
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract metrics, events, and summaries from filings")
    parser.add_argument(
        "--summaries-only",
        action="store_true",
        help="Only add summaries for documents extracted before summaries existed",
    )
    args = parser.parse_args()

    def work() -> int:
        client = gemini_client()
        if args.summaries_only:
            return summarize_documents(documents_to_summarize(MAX_DOCS), client)
        return extract_documents(documents_to_extract(MAX_DOCS), client)

    run_job("gemini_filing_summaries" if args.summaries_only else "gemini_filing_extract", work)


if __name__ == "__main__":
    main()
