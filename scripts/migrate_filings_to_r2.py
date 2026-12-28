"""
migrate_filings_to_r2.py — copy filing files from Supabase Storage to Cloudflare R2.

Each file is copied, read back from R2, and checked against its content_hash before
the filing_documents row is switched to r2. Safe to re-run: rows already on r2 are
skipped.

    python scripts/migrate_filings_to_r2.py
    python scripts/migrate_filings_to_r2.py --delete-supabase-copies

--delete-supabase-copies also removes the Supabase copy of every file whose R2 copy
matches its hash, including files moved by an earlier run.
"""

from __future__ import annotations

import argparse
import sys

import filing_storage as storage
from filing_http import sha256_hex
from supabase_rest import run_job, select_rows, update_row

PAGE_SIZE = 500


def _documents(backend: str):
    last_id = 0
    while True:
        page = select_rows(
            "filing_documents",
            {
                "select": "id,company_symbol,storage_path,storage_backend,content_hash,mime_type",
                "storage_backend": f"eq.{backend}",
                "id": f"gt.{last_id}",
                "order": "id.asc",
                "limit": str(PAGE_SIZE),
            },
        )
        if not page:
            return
        yield from page
        last_id = page[-1]["id"]


def _r2_matches(path: str, digest: str) -> bool:
    return storage.exists(path, storage.R2) and sha256_hex(storage.download(path, storage.R2)) == digest


def migrate_document(document: dict) -> bool:
    path = document.get("storage_path")
    digest = document.get("content_hash")
    if not path or not digest:
        print(f"  skip {document['id']}: no storage path or hash")
        return False
    if not _r2_matches(path, digest):
        payload = storage.download(path, storage.SUPABASE)
        if sha256_hex(payload) != digest:
            print(f"  skip {document['id']} {path}: Supabase copy does not match content_hash")
            return False
        storage.upload(path, payload, document.get("mime_type"), storage.R2)
        if sha256_hex(storage.download(path, storage.R2)) != digest:
            print(f"  skip {document['id']} {path}: R2 copy does not match content_hash")
            return False
    update_row(
        "filing_documents",
        {"id": str(document["id"]), "storage_backend": storage.SUPABASE},
        {"storage_backend": storage.R2},
    )
    return True


def delete_copy(document: dict) -> bool:
    path = document.get("storage_path")
    if not path or not storage.exists(path, storage.SUPABASE):
        return False
    if not _r2_matches(path, document.get("content_hash") or ""):
        print(f"  keep Supabase copy of {path}: R2 copy is missing or does not match")
        return False
    storage.delete_supabase_copy(path)
    return True


def _is_setup_failure(error: storage.StorageError) -> bool:
    return error.status in (401, 403)


def migrate(delete_supabase_copies: bool = False) -> int:
    if storage.default_backend() != storage.R2:
        sys.exit(f"Set {', '.join(storage.R2_SETTINGS)} before moving filings to R2.")
    moved = 0
    failed = 0
    for document in _documents(storage.SUPABASE):
        try:
            if migrate_document(document):
                moved += 1
                print(f"  moved {document['storage_path']}")
            else:
                failed += 1
        except storage.StorageError as error:
            if _is_setup_failure(error):
                sys.exit(str(error))
            failed += 1
            print(f"  skip {document['id']}: {error}")
    print(f"Moved {moved} files to R2.")

    if delete_supabase_copies:
        deleted = 0
        for document in _documents(storage.R2):
            try:
                deleted += delete_copy(document)
            except storage.StorageError as error:
                if _is_setup_failure(error):
                    sys.exit(str(error))
                failed += 1
                print(f"  keep {document['id']}: {error}")
        print(f"Deleted {deleted} Supabase copies.")

    if failed:
        sys.exit(f"{failed} files were left as they were. See the messages above.")
    return moved


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy stored filing files from Supabase to Cloudflare R2")
    parser.add_argument(
        "--delete-supabase-copies",
        action="store_true",
        help="After copying, delete Supabase copies whose R2 copy matches the stored hash",
    )
    args = parser.parse_args()
    run_job("filing_r2_migration", lambda: migrate(args.delete_supabase_copies))


if __name__ == "__main__":
    main()
