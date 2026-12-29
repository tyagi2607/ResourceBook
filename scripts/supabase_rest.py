"""
supabase_rest.py — tiny shared helper for talking to Supabase from Python.

Supabase exposes every table as a REST endpoint:
    https://<project>.supabase.co/rest/v1/<table>

We call it with plain HTTP (the `requests` library) instead of an SDK so every
request is visible and easy to debug. Keys are read from `.env.local` at the
repo root, the same file the Next.js app uses. Keys are never printed.

Two keys, two roles:
    publishable key -> read-only (what website visitors get)
    secret key      -> full write access, bypasses Row Level Security (scripts only)
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import requests
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(REPO_ROOT / ".env.local")

# Free-tier Supabase pauses when idle. While Cloudflare is waiting for the
# project to wake it often returns 526 (Invalid SSL certificate) against the
# hibernation pool. Retries must cover a multi-minute cold start — #47 failed
# after ~30s of sleep despite the earlier 5-attempt helper.
_TRANSIENT_STATUS = {408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524, 525, 526}
_MAX_ATTEMPTS = 8  # mid-job blips: ~2+4+8+16+30+30+30s of sleep
_WAKE_DEADLINE_SECONDS = 180  # dedicated cold-start budget before each job
_MAX_WAIT_SECONDS = 30


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or "..." in value or "your-project" in value:
        sys.exit(
            f"Missing {name}. Open .env.local at the repo root and paste the value "
            "from Supabase -> Project Settings -> API Keys."
        )
    return value


def supabase_url() -> str:
    return _require_env("NEXT_PUBLIC_SUPABASE_URL").rstrip("/")


def headers(key_kind: str) -> dict[str, str]:
    """
    Build request headers for either the 'publishable' or 'secret' key.

    New-style keys (sb_publishable_... / sb_secret_...) go in the `apikey` header only.
    Legacy JWT keys (start with 'eyJ') also need an Authorization header.
    """
    env_name = (
        "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"
        if key_kind == "publishable"
        else "SUPABASE_SECRET_KEY"
    )
    key = _require_env(env_name)
    result = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):
        result["Authorization"] = f"Bearer {key}"
    return result


def table_url(table: str) -> str:
    return f"{supabase_url()}/rest/v1/{table}"


def _short_body(response: requests.Response) -> str:
    """Keep Action logs readable when Cloudflare returns an HTML error page."""
    text = (response.text or "").strip()
    lower = text.lower()
    if "error code 526" in lower or "hibernation-pool" in lower:
        return (
            f"HTTP {response.status_code} Cloudflare 526 "
            "(Supabase free-tier still waking from pause)"
        )
    if "<html" in lower or "<!doctype" in lower:
        return f"HTTP {response.status_code} HTML error page from {response.url}"
    return text[:500]


def _backoff_seconds(attempt: int) -> int:
    return min(2**attempt, _MAX_WAIT_SECONDS)


def request_with_retries(
    method: str,
    url: str,
    *,
    fail_label: str,
    timeout: int = 30,
    max_attempts: int = _MAX_ATTEMPTS,
    **kwargs,
) -> requests.Response:
    """HTTP call with backoff for transient Supabase / Cloudflare outages."""
    last: requests.Response | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.request(method, url, timeout=timeout, **kwargs)
        except requests.RequestException as error:
            if attempt >= max_attempts:
                sys.exit(f"{fail_label} failed after {max_attempts} attempts: {error}")
            wait = _backoff_seconds(attempt)
            print(f"  (retry {attempt}/{max_attempts}) {fail_label}: {error}; sleep {wait}s")
            time.sleep(wait)
            continue

        last = response
        if response.ok or response.status_code not in _TRANSIENT_STATUS:
            return response
        if attempt >= max_attempts:
            break
        wait = _backoff_seconds(attempt)
        print(
            f"  (retry {attempt}/{max_attempts}) {fail_label}: "
            f"HTTP {response.status_code}; sleep {wait}s"
        )
        time.sleep(wait)

    assert last is not None
    return last


def ensure_supabase_awake(deadline_seconds: float = _WAKE_DEADLINE_SECONDS) -> None:
    """
    Ping REST until the project answers, or fail after deadline_seconds.

    Scheduled Actions often hit a paused free-tier project. One short retry loop
    per upsert is not enough; wait here once before the real work starts.
    """
    url = table_url("data_refresh_log")
    params = {"select": "job", "limit": "1"}
    request_headers = headers("secret")
    started = time.monotonic()
    attempt = 0
    while True:
        attempt += 1
        elapsed = time.monotonic() - started
        try:
            response = requests.get(url, params=params, headers=request_headers, timeout=30)
        except requests.RequestException as error:
            if elapsed >= deadline_seconds:
                sys.exit(
                    f"Supabase still unreachable after {int(deadline_seconds)}s "
                    f"({attempt} probes): {error}"
                )
            wait = _backoff_seconds(min(attempt, 5))
            print(f"  (wake {attempt}) {error}; sleep {wait}s")
            time.sleep(wait)
            continue

        if response.ok:
            if attempt > 1:
                print(f"  Supabase awake after {attempt} probes ({elapsed:.0f}s).")
            return

        if response.status_code not in _TRANSIENT_STATUS:
            sys.exit(f"Supabase wake check failed ({response.status_code}): {_short_body(response)}")

        if elapsed >= deadline_seconds:
            sys.exit(
                f"Supabase still waking after {int(deadline_seconds)}s "
                f"({attempt} probes): {_short_body(response)}"
            )
        wait = _backoff_seconds(min(attempt, 5))
        print(
            f"  (wake {attempt}) HTTP {response.status_code} "
            f"after {elapsed:.0f}s; sleep {wait}s"
        )
        time.sleep(wait)


def upsert_rows(table: str, rows: list[dict], on_conflict: str, ignore_duplicates: bool = False) -> None:
    """Insert rows, or update them if a row with the same key already exists.

    With ignore_duplicates, an existing row is left as it is.
    """
    resolution = "ignore-duplicates" if ignore_duplicates else "merge-duplicates"
    response = request_with_retries(
        "POST",
        table_url(table),
        fail_label=f"Upsert into {table}",
        params={"on_conflict": on_conflict},
        headers={
            **headers("secret"),
            "Prefer": f"resolution={resolution},return=minimal",
        },
        json=rows,
        timeout=30,
    )
    if not response.ok:
        sys.exit(f"Upsert into {table} failed ({response.status_code}): {_short_body(response)}")


def upsert_in_batches(
    table: str, rows: list[dict], on_conflict: str, batch_size: int = 1000
) -> int:
    """Upsert a large list in chunks (one HTTP request per chunk). Returns rows sent."""
    for start in range(0, len(rows), batch_size):
        upsert_rows(table, rows[start : start + batch_size], on_conflict)
    return len(rows)


def delete_rows(table: str, filters: dict[str, str]) -> None:
    """
    DELETE with PostgREST filters, e.g. delete_rows("t", {"source": "eq.imf"}).
    PostgREST refuses a DELETE with no filter, which guards against wiping a table.
    """
    if not filters:
        sys.exit("delete_rows needs at least one filter")
    response = request_with_retries(
        "DELETE",
        table_url(table),
        fail_label=f"Delete from {table}",
        params=filters,
        headers={**headers("secret"), "Prefer": "return=minimal"},
        timeout=60,
    )
    if not response.ok:
        sys.exit(f"Delete from {table} failed ({response.status_code}): {_short_body(response)}")


def select_rows(table: str, params: dict[str, str]) -> list[dict]:
    """
    Read rows using PostgREST filters, e.g.
        select_rows("vehicles", {"select": "symbol", "is_active": "eq.true"})
    is the same as SELECT symbol FROM vehicles WHERE is_active = true.
    """
    response = request_with_retries(
        "GET",
        table_url(table),
        fail_label=f"Reading {table}",
        params=params,
        headers=headers("secret"),
        timeout=30,
    )
    if not response.ok:
        sys.exit(f"Reading {table} failed ({response.status_code}): {_short_body(response)}")
    return response.json()


def update_row(table: str, match: dict[str, str], values: dict) -> None:
    """
    UPDATE one existing row, e.g. update_row("commodities", {"slug": "gold"}, {...}).
    Unlike upsert, this never inserts, so required columns we don't send are left alone.
    """
    response = request_with_retries(
        "PATCH",
        table_url(table),
        fail_label=f"Update of {table}",
        params={column: f"eq.{value}" for column, value in match.items()},
        headers={**headers("secret"), "Prefer": "return=minimal"},
        json=values,
        timeout=30,
    )
    if not response.ok:
        sys.exit(f"Update of {table} failed ({response.status_code}): {_short_body(response)}")


def log_refresh(job: str, status: str, rows_written: int, message: str = "") -> None:
    """Append one row to data_refresh_log so the site can show "Updated <date>"."""
    response = request_with_retries(
        "POST",
        table_url("data_refresh_log"),
        fail_label="data_refresh_log write",
        headers={**headers("secret"), "Prefer": "return=minimal"},
        json={"job": job, "status": status, "rows_written": rows_written, "message": message or None},
        timeout=30,
    )
    if not response.ok:
        print(f"  (warning) could not write data_refresh_log: {_short_body(response)}")


def run_job(job: str, work: Callable[[], int]) -> None:
    """
    Run a script's main work and record the outcome in data_refresh_log.
    `work` returns the number of rows written. Failures are logged, then re-raised
    so the command (and a scheduled GitHub Action) still shows as failed.
    """
    ensure_supabase_awake()
    try:
        rows = work()
    except BaseException as error:  # includes sys.exit() from the helpers above
        log_refresh(job, "error", 0, str(error)[:500])
        raise
    log_refresh(job, "ok", rows)
    print(f"Done: {rows} rows written ({job}).")


def count_rows(table: str, key_kind: str) -> int:
    """Return the number of rows in a table, as seen by the given key."""
    response = request_with_retries(
        "GET",
        table_url(table),
        fail_label=f"Counting {table}",
        params={"select": "*", "limit": "1"},
        headers={**headers(key_kind), "Prefer": "count=exact"},
        timeout=30,
    )
    if not response.ok:
        sys.exit(f"Reading {table} failed ({response.status_code}): {_short_body(response)}")
    # Content-Range looks like "0-0/12" — the number after "/" is the total.
    return int(response.headers.get("Content-Range", "*/0").split("/")[-1])
