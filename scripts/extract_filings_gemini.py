"""
extract_filings_gemini.py — read pending filings and write candidate metrics and events.

Uses GEMINI_API_KEY. The model must return null rather than estimate, and every
number needs a quote. A missing key or a quota error stops this job and leaves
already published fundamentals unchanged.

    python scripts/extract_filings_gemini.py
"""

from __future__ import annotations

import json
import os
import re
import sys

from supabase_rest import (
    headers,
    request_with_retries,
    run_job,
    select_rows,
    supabase_url,
    update_row,
    upsert_rows,
)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
MAX_DOCS = int(os.environ.get("GEMINI_MAX_DOCS", "40"))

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
  ]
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


def download_stored(path: str) -> bytes:
    url = f"{supabase_url()}/storage/v1/object/filings/{path}"
    response = request_with_retries(
        "GET",
        url,
        fail_label=f"Download {path}",
        headers=headers("secret"),
        timeout=60,
    )
    if not response.ok:
        raise RuntimeError(f"Download {path} failed ({response.status_code})")
    return response.content


def html_to_text(payload: bytes) -> str:
    text = payload.decode("utf-8", errors="replace")
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text[:120_000]


def ask_gemini(document: dict, payload: bytes) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        sys.exit("Missing GEMINI_API_KEY. Add it to .env.local or the Actions secret.")
    import io

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    mime = document.get("mime_type") or ""
    prompt = (
        f"Company symbol {document['company_symbol']}. Form {document.get('form_type')}. "
        f"Filed {document.get('filed_date')}. Source {document['source_url']}.\n"
        + SCHEMA_HINT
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
    text = response.text or ""
    return json.loads(text)


def save_extract(document: dict, parsed: dict) -> int:
    period_end = parsed.get("period_end")
    period_type = parsed.get("period_type") or "year"
    currency = parsed.get("currency")
    written = 0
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
                "source_kind": "gemini",
                "source_url": document["source_url"],
                "source_quote": quote[:1000],
                "status": "candidate",
            }
        )
    if metric_rows:
        upsert_rows(
            "company_metric_observations",
            metric_rows,
            on_conflict="company_symbol,metric,period_end,period_type,source_kind,document_id",
        )
        written += len(metric_rows)

    for event in parsed.get("events") or []:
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
        upsert_rows(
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
    return written


def main() -> None:
    def work() -> int:
        pending = select_rows(
            "filing_documents",
            {
                "select": "id,company_symbol,source_url,form_type,filed_date,storage_path,mime_type,extract_status",
                "extract_status": "eq.pending",
                "order": "filed_date.desc.nullslast",
                "limit": str(MAX_DOCS),
            },
        )
        written = 0
        for document in pending:
            path = document.get("storage_path")
            if not path:
                update_row(
                    "filing_documents",
                    {"id": str(document["id"])},
                    {"extract_status": "error", "extract_message": "missing storage path"},
                )
                continue
            try:
                payload = download_stored(path)
                parsed = ask_gemini(document, payload)
                written += save_extract(document, parsed)
                update_row(
                    "filing_documents",
                    {"id": str(document["id"])},
                    {"extract_status": "extracted", "extract_message": None},
                )
                print(f"  extracted {document['company_symbol']} {document['source_url']}")
            except SystemExit:
                raise
            except Exception as error:  # noqa: BLE001 — keep going; leave this document marked
                message = str(error)[:400]
                print(f"  extract failed {document['id']}: {message}")
                update_row(
                    "filing_documents",
                    {"id": str(document["id"])},
                    {"extract_status": "error", "extract_message": message},
                )
                if "429" in message or "RESOURCE_EXHAUSTED" in message:
                    sys.exit("Gemini quota reached. Published fundamentals were left unchanged.")
        return written

    run_job("gemini_filing_extract", work)


if __name__ == "__main__":
    main()
