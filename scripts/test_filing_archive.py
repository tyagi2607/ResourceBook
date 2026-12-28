"""Unit tests for SEC fact updates, filing storage, summaries, and presentations."""

import os
import unittest
from datetime import date, datetime, timezone
from unittest import mock

import extract_filings_gemini as extract
import fetch_filings
import fetch_sec_facts as sec
import filing_presentations as presentations
import filing_storage as storage
import migrate_filings_to_r2 as migrate
import publish_fundamentals as publish
from filing_http import sha256_hex

R2_ENV = {
    "R2_ACCOUNT_ID": "acct",
    "R2_ACCESS_KEY_ID": "key",
    "R2_SECRET_ACCESS_KEY": "secret",
    "R2_BUCKET": "filings",
}
NO_R2_ENV = {name: "" for name in R2_ENV}


def fact(value=100.0, metric="cash_musd", period_end="2026-03-31", period_type="point_in_time", **extra):
    row = {
        "company_symbol": "ABC",
        "document_id": None,
        "metric": metric,
        "value": value,
        "period_end": period_end,
        "period_type": period_type,
        "basis": "reported",
        "source_kind": "sec_xbrl",
        "source_quote": "us-gaap:Cash 10-Q filed 2026-05-01 accession 1",
        "status": "candidate",
    }
    row.update(extra)
    return row


class SecFactTests(unittest.TestCase):
    def test_unchanged_fact_is_skipped(self) -> None:
        existing = [{**fact(100), "id": 1, "status": "published"}]
        self.assertEqual(sec.plan_fact_writes([fact(100.0)], existing), ([], []))

    def test_new_fact_is_a_candidate(self) -> None:
        inserts, replaced = sec.plan_fact_writes([fact()], [])
        self.assertEqual(replaced, [])
        self.assertEqual([row["status"] for row in inserts], ["candidate"])

    def test_restated_fact_replaces_the_old_row(self) -> None:
        existing = [{**fact(100), "id": 7, "status": "rejected"}]
        inserts, replaced = sec.plan_fact_writes([fact(120)], existing)
        self.assertEqual(replaced, [7])
        self.assertEqual((inserts[0]["value"], inserts[0]["status"]), (120, "candidate"))

    def test_duplicates_in_one_batch_keep_the_best_fact(self) -> None:
        older = fact(90, source_quote="t 10-Q filed 2026-05-01 accession 1")
        newer = fact(95, source_quote="t 10-Q/A filed 2026-06-01 accession 2")
        derived = fact(1, basis="derived_from_ytd", source_quote="t 10-K filed 2027-01-01 accession 3")
        inserts, _ = sec.plan_fact_writes([older, derived, newer], [])
        self.assertEqual([row["value"] for row in inserts], [95])

    def test_existing_facts_are_read_past_one_page(self) -> None:
        stored = [{**fact(i, metric=f"m{i}"), "id": i} for i in range(1, 2501)]

        def fake_select(_table, params):
            after = int(params["id"].removeprefix("gt."))
            return [row for row in stored if row["id"] > after][: int(params["limit"])]

        with mock.patch.object(sec, "select_rows", fake_select):
            self.assertEqual(len(sec.existing_facts("ABC")), 2500)


class StorageTests(unittest.TestCase):
    def test_backend_choice(self) -> None:
        with mock.patch.dict(os.environ, NO_R2_ENV):
            self.assertEqual(storage.default_backend(), "supabase")
        with mock.patch.dict(os.environ, R2_ENV):
            self.assertEqual(storage.default_backend(), "r2")
        with mock.patch.dict(os.environ, {**NO_R2_ENV, "R2_BUCKET": "filings"}):
            with self.assertRaises(storage.StorageError):
                storage.default_backend()

    def test_new_upload_goes_to_r2_and_old_files_stay_on_supabase(self) -> None:
        ok = mock.Mock(ok=True, status_code=200, content=b"data")
        with mock.patch.dict(os.environ, R2_ENV), mock.patch.object(storage.requests, "request", return_value=ok) as r2:
            self.assertEqual(storage.upload("ABC/x.pdf", b"data", "application/pdf"), "r2")
            self.assertEqual(r2.call_args.args[:2], ("PUT", "https://acct.r2.cloudflarestorage.com/filings/ABC/x.pdf"))
            with mock.patch.object(storage, "_supabase_download", return_value=b"old") as old:
                self.assertEqual(extract.download_stored("ABC/y.pdf", "supabase"), b"old")
                old.assert_called_once_with("ABC/y.pdf")

    def test_r2_file_without_settings_is_a_setup_problem(self) -> None:
        with mock.patch.dict(os.environ, NO_R2_ENV):
            with self.assertRaises(extract.ExtractError) as caught:
                extract.download_stored("ABC/x.pdf", "r2")
        self.assertEqual(caught.exception.kind, extract.CONFIG)

    def test_store_document_records_backend(self) -> None:
        with mock.patch.object(storage, "upload", return_value="r2"), mock.patch.object(fetch_filings, "upsert_rows") as upsert:
            fetch_filings.store_document(
                symbol="ABC", source_system="ir", source_url="https://x/a.pdf?v=1", payload=b"%PDF",
                content_type="application/pdf", form_type="PRESENTATION", accession=None, title="t",
                filed_date=None, period_end=None, known_hashes=set(),
            )
        row = upsert.call_args.args[1][0]
        self.assertEqual(row["storage_backend"], "r2")
        self.assertTrue(row["storage_path"].endswith(".pdf"))

    def test_signature_matches_aws_example(self) -> None:
        signed = storage.sign_s3_request(
            "GET", "examplebucket.s3.amazonaws.com", "/test.txt", sha256_hex(b""),
            "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
            region="us-east-1", now=datetime(2013, 5, 24), extra_headers={"range": "bytes=0-9"},
        )
        self.assertTrue(signed["Authorization"].endswith("f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41"))


class MigrateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.buckets = {"supabase": {"ABC/a.pdf": b"file"}, "r2": {}}
        self.rows = [{"id": 1, "company_symbol": "ABC", "storage_path": "ABC/a.pdf", "storage_backend": "supabase",
                      "content_hash": sha256_hex(b"file"), "mime_type": "application/pdf"}]

        def select(_table, params):
            backend = params["storage_backend"].removeprefix("eq.")
            after = int(params["id"].removeprefix("gt."))
            return [dict(row) for row in self.rows if row["storage_backend"] == backend and row["id"] > after]

        def update(_table, match, values):
            for row in self.rows:
                if str(row["id"]) == match["id"]:
                    row.update(values)

        def upload(path, payload, _content_type=None, backend=None):
            self.buckets[backend][path] = payload
            return backend

        patches = [
            mock.patch.dict(os.environ, R2_ENV),
            mock.patch.object(migrate, "select_rows", select),
            mock.patch.object(migrate, "update_row", update),
            mock.patch.object(storage, "upload", upload),
            mock.patch.object(storage, "download", lambda path, backend: self.buckets[backend][path]),
            mock.patch.object(storage, "exists", lambda path, backend: path in self.buckets[backend]),
            mock.patch.object(storage, "delete_supabase_copy", lambda path: self.buckets["supabase"].pop(path)),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def test_rerun_and_opt_in_delete(self) -> None:
        self.assertEqual(migrate.migrate(), 1)
        self.assertEqual(self.rows[0]["storage_backend"], "r2")
        self.assertIn("ABC/a.pdf", self.buckets["supabase"])
        self.assertEqual(migrate.migrate(), 0)
        migrate.migrate(delete_supabase_copies=True)
        self.assertEqual(self.buckets["supabase"], {})
        migrate.migrate(delete_supabase_copies=True)

    def test_hash_mismatch_leaves_the_row(self) -> None:
        self.buckets["supabase"]["ABC/a.pdf"] = b"corrupt"
        with self.assertRaises(SystemExit):
            migrate.migrate()
        self.assertEqual(self.rows[0]["storage_backend"], "supabase")
        self.assertEqual(self.buckets["r2"], {})


DOC = {"id": 5, "company_symbol": "ABC", "source_url": "https://x/f.pdf", "form_type": "10-Q",
       "storage_path": "ABC/f.pdf", "storage_backend": "supabase", "period_end": "2026-09-30"}


class SummaryTests(unittest.TestCase):
    def test_points_without_quote_or_known_topic_are_dropped(self) -> None:
        row = extract.validate_summary(DOC, {
            "period_end": "2026-09-30",
            "period_type": "quarter",
            "summary": {"text": "A good quarter.", "points": [
                {"topic": "Results", "point": "Output rose.", "quote": "Production rose 10%"},
                {"topic": "risks", "point": "No quote."},
                {"topic": "deals", "point": "Blank.", "quote": "  "},
                {"topic": "weather", "point": "Odd.", "quote": "sunny"},
            ]},
        })
        self.assertEqual(row["points"], [{"topic": "results", "point": "Output rose.", "quote": "Production rose 10%"}])
        self.assertEqual((row["document_id"], row["company_symbol"], row["period_type"]), (5, "ABC", "quarter"))

    def test_nothing_useful_gives_no_summary(self) -> None:
        for summary in (None, "text", {"text": "", "points": [{"topic": "results", "quote": "q"}]},
                        {"text": "Something.", "points": [{"topic": "results", "point": "p"}]}):
            with self.subTest(summary=summary):
                self.assertIsNone(extract.validate_summary(DOC, {"summary": summary}))

    def test_bad_period_falls_back_to_document(self) -> None:
        row = extract.validate_summary(DOC, {"period_end": "Q3", "period_type": "half",
                                             "summary": {"text": "S", "points": [{"topic": "deals", "quote": "q"}]}})
        self.assertEqual((row["period_end"], row["period_type"]), ("2026-09-30", None))

    def _run_summaries(self, answer):
        writes, updates = [], []
        with mock.patch.object(extract, "download_stored", return_value=b"x"), \
             mock.patch.object(extract, "ask_gemini", side_effect=answer), \
             mock.patch.object(extract, "upsert_rows", lambda table, rows, on_conflict: writes.append(table)), \
             mock.patch.object(extract, "update_row", lambda table, match, values: updates.append((table, values))):
            try:
                extract.summarize_documents([DOC], object())
            except SystemExit:
                pass
        return writes, updates

    def test_summaries_only_leaves_observations_alone(self) -> None:
        parsed = {"period_end": "2026-09-30", "metrics": [{"metric": "cash_musd", "value": 1, "quote": "q"}],
                  "summary": {"text": "S", "points": [{"topic": "results", "quote": "q"}]}}
        writes, updates = self._run_summaries(lambda *a, **k: parsed)
        self.assertEqual(writes, ["filing_summaries"])
        self.assertEqual([set(values) for _t, values in updates], [{"summary_checked_at"}])

    def test_empty_summary_is_still_marked_checked(self) -> None:
        writes, updates = self._run_summaries(lambda *a, **k: {"summary": None})
        self.assertEqual(writes, [])
        self.assertEqual(len(updates), 1)

    def test_quota_leaves_document_unchecked(self) -> None:
        def quota(*_a, **_k):
            raise RuntimeError("429 RESOURCE_EXHAUSTED.")
        self.assertEqual(self._run_summaries(quota), ([], []))


class PresentationTests(unittest.TestCase):
    PAGE = "https://example.com/investors/presentations/"

    def find(self, pages, probe=lambda _url: None):
        return presentations.find_newest_presentation(self.PAGE, fetch=lambda url: pages[url].encode(), probe=probe)

    def test_dates_in_names(self) -> None:
        cases = {
            "BYN-Dec-14-2026-WEB.pdf": date(2026, 12, 14),
            "6b130a602b2ae3870fa06550_2026-12-Seabridge Investor Presentation.pdf": date(2026, 12, 1),
            "Investor Presentation - Q3.2026.V3.pdf": date(2026, 9, 1),
            "CorporateDeck_01Nov2024.pdf": date(2024, 11, 1),
            "Overview-Jun26.pdf": date(2026, 6, 1),
            "Investor-Presentation.pdf": None,
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(presentations.find_date(name), expected)

    def test_newest_presentation_ignores_other_documents(self) -> None:
        html = """
        <a href="/f/Fact-Sheet-December-2026.pdf">Fact Sheet</a>
        <a href="/f/Corporate-Presentation-March-2026.pdf">Presentation</a>
        <a href="/f/Corporate-Presentation-November-2026.pdf">Presentation</a>
        <a href="/f/2026-12-01-News-Release.pdf">Press Release – Presentation</a>
        """
        found = self.find({self.PAGE: html})
        self.assertEqual(found.url, "https://example.com/f/Corporate-Presentation-November-2026.pdf")

    def test_unlabeled_pdf_uses_nearby_heading(self) -> None:
        html = """<h3>Corporate Presentation</h3><a href="/m/BYN-Dec-14-2026-WEB.pdf"><img src="a.jpg"></a>
        <a href="/m/Technical-Presentation-Sept-2026.pdf">Technical Presentation</a>"""
        self.assertTrue(self.find({self.PAGE: html}).url.endswith("BYN-Dec-14-2026-WEB.pdf"))

    def test_undated_pdf_uses_last_modified(self) -> None:
        html = """<a href="/p/Investor-Presentation.pdf">Investor Presentation</a>
        <a href="/p/Study-Presentation-April-2025.pdf">Study</a>"""
        found = self.find({self.PAGE: html}, probe=lambda _url: datetime(2026, 11, 24, tzinfo=timezone.utc))
        self.assertTrue(found.url.endswith("Investor-Presentation.pdf"))

    def test_follows_newer_detail_page(self) -> None:
        detail = "https://example.com/reports/investor-presentation-july-2026"
        pages = {
            self.PAGE: f"""<a href="{detail}">Investor Presentation July 2026</a>
            <a href="/p/Investor-Presentation-May-2026.pdf">Investor Presentation May 2026</a>""",
            detail: '<a href="https://cdn.example.net/July-2026.pdf">View</a>',
        }
        self.assertEqual(self.find(pages).url, "https://cdn.example.net/July-2026.pdf")

    def test_rss_feed(self) -> None:
        feed = """<?xml version="1.0"?><rss><channel>
        <item><title>Old</title><pubDate>Tue, 01 Dec 2026 00:00:00 -0500</pubDate>
          <description>&lt;a href="http://s1.q4cdn.com/old.pdf"&gt;PDF&lt;/a&gt;</description></item>
        <item><title>New</title><pubDate>Tue, 08 Dec 2026 00:00:00 -0500</pubDate>
          <description>&lt;a href="http://s1.q4cdn.com/new.pdf"&gt;PDF&lt;/a&gt;</description></item>
        </channel></rss>"""
        found = self.find({self.PAGE: feed})
        self.assertEqual((found.url, found.title, found.dated), ("https://s1.q4cdn.com/new.pdf", "New", date(2026, 12, 8)))

    def test_known_url_is_skipped_and_failures_are_contained(self) -> None:
        known = presentations.Presentation("https://x/p.pdf", "P")
        with mock.patch.object(fetch_filings, "find_newest_presentation", return_value=known), \
             mock.patch.object(fetch_filings, "download_bytes") as download:
            self.assertEqual(fetch_filings.fetch_presentation("ABC", self.PAGE, set(), {known.url}), 0)
            download.assert_not_called()
        with mock.patch.object(fetch_filings, "find_newest_presentation", side_effect=RuntimeError("403")):
            self.assertEqual(fetch_filings.fetch_presentation("ABC", self.PAGE, set(), set()), 0)

    def test_presentations_lead_the_queue(self) -> None:
        rows = [{"id": 1, "filed_date": "2026-12-01", "form_type": "8-K"},
                {"id": 2, "filed_date": "2026-01-01", "form_type": "PRESENTATION"}]
        self.assertEqual([row["id"] for row in extract.newest_documents(rows, 2)], [2, 1])

    def test_presentation_numbers_are_narrative_only(self) -> None:
        writes = []
        parsed = {"period_end": "2026-09-30", "period_type": "year",
                  "metrics": [{"metric": "cash_musd", "value": 10, "quote": "q"}],
                  "events": [{"event_type": "equity_investment", "status": "closed", "deal_key": "d",
                              "headline": "h", "quote": "q"}]}
        with mock.patch.object(extract, "upsert_rows", lambda table, rows, on_conflict: writes.append((table, rows))):
            extract.save_extract({**DOC, "form_type": "PRESENTATION"}, parsed)
        self.assertEqual([table for table, _rows in writes], ["company_metric_observations"])
        row = writes[0][1][0]
        self.assertEqual((row["source_kind"], row["status"]), ("presentation", "narrative"))

    def test_publish_skips_presentation_rows(self) -> None:
        observation = {"id": 1, "company_symbol": "ABC", "document_id": 9, "metric": "cash_musd", "value": 10,
                       "period_end": "2026-09-30", "period_type": "point_in_time", "source_kind": "gemini",
                       "source_url": "https://x/p.pdf", "source_quote": "q", "status": "candidate"}
        event = {"id": 3, "company_symbol": "ABC", "document_id": 9, "event_type": "equity_investment",
                 "status": "closed", "counterparty_name": "Z", "closed_date": "2026-09-01",
                 "source_url": "https://x/p.pdf", "source_quote": "q"}

        def select(table, params):
            if table == "companies":
                return [{"symbol": "ABC"}]
            if table == "filing_documents":
                return [{"id": 9}] if params["id"] == "gt.0" else []
            if table == "company_metric_observations":
                return [observation]
            if table == "company_events":
                return [event]
            return []

        with mock.patch.object(publish, "select_rows", select), \
             mock.patch.object(publish, "update_row") as update, \
             mock.patch.object(publish, "upsert_rows") as upsert:
            self.assertEqual(publish.publish_observations(), 0)
            update.assert_not_called()
            self.assertEqual(publish.publish_events(), 0)
            upsert.assert_not_called()
            update.assert_called_once_with("company_events", {"id": "3"}, {"publish_status": "rejected"})


class SymbolTests(unittest.TestCase):
    def test_symbol_filters_sources(self) -> None:
        with mock.patch.object(fetch_filings, "select_rows", return_value=[{"symbol": "XYZ"}]) as select:
            fetch_filings.filing_sources("XYZ")
        self.assertEqual(select.call_args.args[1]["symbol"], "eq.XYZ")
        with mock.patch.object(fetch_filings, "select_rows", return_value=[]):
            with self.assertRaises(SystemExit):
                fetch_filings.filing_sources("XYZ")


if __name__ == "__main__":
    unittest.main()
