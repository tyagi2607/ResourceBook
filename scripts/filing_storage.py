"""
filing_storage.py — read and write filing file bytes in Supabase Storage or Cloudflare R2.

New files go to R2 when R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and
R2_BUCKET are all set, and to the private Supabase `filings` bucket otherwise.
Each filing_documents row records its backend in `storage_backend`, and reads use
that value, so files stored before R2 keep working.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from datetime import datetime, timezone
from urllib.parse import quote

import requests

from supabase_rest import headers, request_with_retries, supabase_url

SUPABASE = "supabase"
R2 = "r2"
R2_SETTINGS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
_R2_ATTEMPTS = 4
_R2_TRANSIENT = {408, 429, 500, 502, 503, 504}


class StorageError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def _setting(name: str) -> str:
    return os.environ.get(name, "").strip()


def default_backend() -> str:
    """Where new files go. A half-filled R2 setup is an error."""
    present = [name for name in R2_SETTINGS if _setting(name)]
    if not present:
        return SUPABASE
    if len(present) < len(R2_SETTINGS):
        missing = ", ".join(name for name in R2_SETTINGS if name not in present)
        raise StorageError(f"R2 is partly configured. Missing {missing}.", 401)
    return R2


def _backend(backend: str | None) -> str:
    chosen = backend or SUPABASE
    if chosen not in (SUPABASE, R2):
        raise StorageError(f"Unknown storage backend {chosen!r}", 401)
    if chosen == R2 and default_backend() != R2:
        raise StorageError(f"This file is in R2, but {', '.join(R2_SETTINGS)} are not set.", 401)
    return chosen


# -----------------------------------------------------------------------------
# Supabase Storage
# -----------------------------------------------------------------------------
def _supabase_object(path: str) -> str:
    return f"{supabase_url()}/storage/v1/object/filings/{quote(path, safe='/')}"


def _supabase_missing(response: requests.Response) -> bool:
    if response.status_code == 404:
        return True
    if response.status_code != 400:
        return False
    body = (response.text or "").lower()
    return not body or "not_found" in body or "not found" in body or '"404"' in body


def _supabase_upload(path: str, payload: bytes, content_type: str) -> None:
    response = request_with_retries(
        "POST",
        _supabase_object(path),
        fail_label=f"Upload {path}",
        headers={**headers("secret"), "Content-Type": content_type, "x-upsert": "true"},
        data=payload,
        timeout=60,
    )
    if not response.ok:
        raise StorageError(f"Upload {path} failed ({response.status_code}): {response.text[:300]}", response.status_code)


def _supabase_download(path: str) -> bytes:
    response = request_with_retries(
        "GET", _supabase_object(path), fail_label=f"Download {path}", headers=headers("secret"), timeout=60
    )
    if not response.ok:
        raise StorageError(f"Download {path} failed ({response.status_code})", response.status_code)
    return response.content


def _supabase_exists(path: str) -> bool:
    response = request_with_retries(
        "HEAD", _supabase_object(path), fail_label=f"Check {path}", headers=headers("secret"), timeout=30
    )
    if response.ok:
        return True
    if _supabase_missing(response):
        return False
    raise StorageError(f"Check {path} failed ({response.status_code})", response.status_code)


def delete_supabase_copy(path: str) -> None:
    response = request_with_retries(
        "DELETE",
        f"{supabase_url()}/storage/v1/object/filings",
        fail_label=f"Delete {path}",
        headers=headers("secret"),
        json={"prefixes": [path]},
        timeout=30,
    )
    if not response.ok:
        raise StorageError(f"Delete {path} failed ({response.status_code}): {response.text[:300]}", response.status_code)


# -----------------------------------------------------------------------------
# Cloudflare R2 (S3 API, Signature Version 4)
# -----------------------------------------------------------------------------
def _hmac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).digest()


def sign_s3_request(
    method: str,
    host: str,
    uri: str,
    payload_hash: str,
    access_key: str,
    secret_key: str,
    *,
    region: str = "auto",
    now: datetime | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    day = stamp[:8]
    signed = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": stamp,
        **{key.lower(): value for key, value in (extra_headers or {}).items()},
    }
    names = sorted(signed)
    canonical_headers = "".join(f"{name}:{signed[name].strip()}\n" for name in names)
    signed_headers = ";".join(names)
    canonical = "\n".join([method, uri, "", canonical_headers, signed_headers, payload_hash])
    scope = f"{day}/{region}/s3/aws4_request"
    to_sign = "\n".join(
        ["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode("utf-8")).hexdigest()]
    )
    key = _hmac(("AWS4" + secret_key).encode("utf-8"), day)
    for part in (region, "s3", "aws4_request"):
        key = _hmac(key, part)
    signature = hmac.new(key, to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    result = {name: value for name, value in signed.items() if name != "host"}
    result["Authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return result


def _r2_request(method: str, path: str, payload: bytes = b"", content_type: str | None = None) -> requests.Response:
    host = f"{_setting('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"
    uri = "/" + quote(f"{_setting('R2_BUCKET')}/{path}", safe="/-_.~")
    payload_hash = hashlib.sha256(payload).hexdigest()
    extra = {"content-type": content_type} if content_type else None
    for attempt in range(1, _R2_ATTEMPTS + 1):
        request_headers = sign_s3_request(
            method,
            host,
            uri,
            payload_hash,
            _setting("R2_ACCESS_KEY_ID"),
            _setting("R2_SECRET_ACCESS_KEY"),
            extra_headers=extra,
        )
        try:
            response = requests.request(
                method, f"https://{host}{uri}", headers=request_headers, data=payload or None, timeout=60
            )
        except requests.RequestException as error:
            if attempt == _R2_ATTEMPTS:
                raise StorageError(f"R2 {method} {path} failed: {error}", 503) from error
        else:
            if response.status_code not in _R2_TRANSIENT or attempt == _R2_ATTEMPTS:
                return response
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def _r2_failure(action: str, path: str, response: requests.Response) -> StorageError:
    status = response.status_code
    body = response.text or ""
    # A wrong bucket or key is a setup problem, not a problem with this file.
    if "NoSuchBucket" in body or "InvalidAccessKeyId" in body or "SignatureDoesNotMatch" in body:
        return StorageError(f"R2 {action} {path} failed ({status}): check the R2 settings", 403)
    return StorageError(f"R2 {action} {path} failed ({status})", status)


# -----------------------------------------------------------------------------
# Public API
# -----------------------------------------------------------------------------
def upload(path: str, payload: bytes, content_type: str | None = None, backend: str | None = None) -> str:
    """Store the bytes and return the backend used. Defaults to default_backend()."""
    chosen = _backend(backend or default_backend())
    content_type = content_type or "application/octet-stream"
    if chosen == SUPABASE:
        _supabase_upload(path, payload, content_type)
        return chosen
    response = _r2_request("PUT", path, payload, content_type)
    if not response.ok:
        raise _r2_failure("upload", path, response)
    return chosen


def download(path: str, backend: str | None = SUPABASE) -> bytes:
    if _backend(backend) == SUPABASE:
        return _supabase_download(path)
    response = _r2_request("GET", path)
    if not response.ok:
        raise _r2_failure("download", path, response)
    return response.content


def exists(path: str, backend: str | None = SUPABASE) -> bool:
    if _backend(backend) == SUPABASE:
        return _supabase_exists(path)
    response = _r2_request("HEAD", path)
    if response.ok:
        return True
    if response.status_code == 404:
        return False
    raise _r2_failure("check", path, response)
