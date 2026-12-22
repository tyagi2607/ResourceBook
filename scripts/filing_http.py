"""
filing_http.py — polite HTTP for SEC, company IR pages, and filing downloads.

SEC asks for a declared User-Agent and stays under about 10 requests a second.
"""

from __future__ import annotations

import hashlib
import os
import time

import requests

SEC_PAUSE_SECONDS = 0.15
_last_sec_call = 0.0


def sec_user_agent() -> str:
    value = os.environ.get("SEC_USER_AGENT", "").strip()
    if value:
        return value
    return "ResourceBook filing watch (contact: resourcebook-data@example.com)"


def sec_get(url: str, *, timeout: int = 40) -> requests.Response:
    global _last_sec_call
    wait = SEC_PAUSE_SECONDS - (time.monotonic() - _last_sec_call)
    if wait > 0:
        time.sleep(wait)
    response = requests.get(
        url,
        headers={"User-Agent": sec_user_agent(), "Accept-Encoding": "gzip, deflate"},
        timeout=timeout,
    )
    _last_sec_call = time.monotonic()
    return response


def download_bytes(url: str, *, sec: bool, timeout: int = 60) -> tuple[bytes, str]:
    if sec:
        response = sec_get(url, timeout=timeout)
    else:
        response = requests.get(
            url,
            headers={"User-Agent": sec_user_agent()},
            timeout=timeout,
        )
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "application/octet-stream").split(";")[0].strip()
    return response.content, content_type


def sha256_hex(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
