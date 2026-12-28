"""Unit tests for which filing extract statuses are retried."""

import json
import unittest
from unittest import mock

import extract_filings_gemini as extract
from extract_filings_gemini import classify_error, error_message, should_extract


class ShouldExtractTests(unittest.TestCase):
    def test_pending_only_among_non_errors(self) -> None:
        self.assertTrue(should_extract("pending"))
        self.assertFalse(should_extract("extracted"))
        self.assertFalse(should_extract("skipped"))

    def test_quota_and_temporary_errors_are_retried(self) -> None:
        for message in (
            "429 RESOURCE_EXHAUSTED. {'error': {'code': 429}}",
            "429 Too Many Requests",
            "RESOURCE_EXHAUSTED",
            "503 UNAVAILABLE. {'error': {'code': 503}}",
            "Download ABC/file.pdf failed (500)",
            "The read operation timed out",
            "retryable: ReadTimeout",
        ):
            with self.subTest(message=message):
                self.assertTrue(should_extract("error", message))

    def test_other_errors_are_left_alone(self) -> None:
        for message in (
            None,
            "",
            "missing storage path",
            "Expecting value: line 1 column 500 (char 499)",
            "invalid input syntax for type date: \"1429\"",
            "400 INVALID_ARGUMENT. {'error': {'code': 400}}",
            "permanent: invalid payload near 503 Service Unavailable",
        ):
            with self.subTest(message=message):
                self.assertFalse(should_extract("error", message))


class ClassifyErrorTests(unittest.TestCase):
    def test_empty_timeout_is_retried_next_run(self) -> None:
        error = TimeoutError()
        kind = classify_error(error)
        self.assertEqual(kind, extract.TEMPORARY)
        self.assertTrue(should_extract("error", error_message(kind, error)))

    def test_parse_failure_is_permanent(self) -> None:
        error = json.JSONDecodeError("Expecting value", "", 0)
        kind = classify_error(error)
        self.assertEqual(kind, extract.PERMANENT)
        self.assertFalse(should_extract("error", error_message(kind, error)))

    def test_setup_failures(self) -> None:
        self.assertEqual(classify_error(RuntimeError("400 INVALID_ARGUMENT. API key not valid.")), extract.CONFIG)
        self.assertEqual(classify_error(RuntimeError("404 NOT_FOUND. models/nope is not found")), extract.CONFIG)


class SelectionTests(unittest.TestCase):
    def test_permanent_errors_do_not_crowd_out_retryable_ones(self) -> None:
        pending = [{"id": 1, "filed_date": "2026-01-01", "extract_status": "pending"}]
        errors = [
            {"id": 10 + i, "filed_date": "2026-03-01", "extract_status": "error", "extract_message": "bad json"}
            for i in range(extract.ERROR_PAGE_SIZE)
        ]
        errors.append(
            {"id": 2, "filed_date": "2026-02-01", "extract_status": "error", "extract_message": "429 RESOURCE_EXHAUSTED."}
        )

        def fake_select(_table: str, params: dict) -> list[dict]:
            rows = pending if params["extract_status"] == "eq.pending" else errors
            start = int(params.get("offset", 0))
            return rows[start : start + int(params["limit"])]

        with mock.patch.object(extract, "select_rows", fake_select):
            self.assertEqual([row["id"] for row in extract.documents_to_extract(2)], [2, 1])
            self.assertEqual([row["id"] for row in extract.documents_to_extract(1)], [2])


if __name__ == "__main__":
    unittest.main()
