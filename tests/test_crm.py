import tempfile
import time
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from app import create_app
from company_brain.config import Settings
from company_brain.crm import CRM, CRMError, FIELDS, SOURCES, NotionReader, classify
from company_brain.store import Store


def property_value(kind, value):
    if kind in ("title", "rich_text"):
        return {"type": kind, kind: [{"plain_text": value}]}
    if kind == "relation":
        return {"type": kind, kind: [{"id": identifier} for identifier in value]}
    return {"type": kind, kind: value}


def sample_records():
    return {
        "deals": [{"id": "deal-1", "url": "https://app.notion.com/p/deal-1", "properties": {
            "Deal": property_value("title", "Example deal"),
            "Deal status": property_value("status", {"name": "Open"}),
            "Primary owner": property_value("people", [{"name": "Owner"}]),
            "Next action": property_value("rich_text", "Confirm assessment"),
            "Next action date": property_value("date", {"start": "2026-10-30"}),
            "Company": property_value("relation", ["company-1"]),
            "Sales pipeline": property_value("relation", ["pipeline-1"]),
            "Pipeline stage": property_value("relation", ["stage-1"]),
        }}],
        "pipelines": [{"id": "pipeline-1", "properties": {
            "Sales pipeline": property_value("title", "BMS"),
            "Status": property_value("select", {"name": "Active"}),
        }}],
        "stages": [{"id": "stage-1", "properties": {
            "Pipeline stage": property_value("title", "Assessment"),
            "Sales pipeline": property_value("relation", ["pipeline-1"]),
            "Reporting status": property_value("select", {"name": "Open"}),
        }}],
    }


class Reader:
    def __init__(self):
        self.records = sample_records()
        self.calls = []
        self.failure = False

    def request(self, source_id, payload, deadline):
        self.calls.append((source_id, payload))
        if self.failure:
            raise CRMError("Notion rejected the dashboard token (401).")
        name = next(name for name, identifier in SOURCES.items() if identifier == source_id)
        if payload is None:
            return {"properties": {field: {"type": kind} for field, kind in FIELDS[name].items()}}
        return {"results": self.records[name], "has_more": False}


class CRMTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(database=str(Path(self.directory.name) / "brain.sqlite3"))
        self.store = Store(self.settings)
        self.reader = Reader()
        self.crm = CRM(self.store, reader=self.reader, token="test-token")
        self.sleep = patch("company_brain.crm.time.sleep")
        self.sleep.start()
        self.addCleanup(self.sleep.stop)
        self.addCleanup(self.directory.cleanup)
        self.now = datetime(2026, 10, 31, 10, tzinfo=ZoneInfo("Europe/Helsinki"))

    def test_unavailable_is_not_empty(self):
        self.assertIsNone(self.crm.state()["deals"])
        self.assertFalse(self.crm.state()["has_snapshot"])
        missing = CRM(self.store, reader=self.reader, token="")
        self.assertEqual(missing.refresh()[1], 503)
        self.assertEqual(self.reader.calls, [])

    def test_success_and_restart_recovery(self):
        state, code = self.crm.refresh()
        self.assertEqual(code, 200)
        self.assertEqual(state["deals"][0]["pipeline"], "BMS")
        recovered = CRM(Store(self.settings), reader=self.reader, token="test-token")
        self.assertEqual(recovered.state()["deals"], state["deals"])
        self.assertEqual(len(self.reader.calls), 6)

    def test_failed_refresh_keeps_snapshot(self):
        saved, _ = self.crm.refresh()
        self.reader.failure = True
        failed, code = self.crm.refresh()
        self.assertEqual(code, 503)
        self.assertEqual(failed["deals"], saved["deals"])
        self.assertEqual(failed["refreshed_at"], saved["refreshed_at"])
        self.assertTrue(failed["stale"])
        self.assertNotIn("test-token", str(failed))

    def test_atomic_refresh_after_partial_read(self):
        saved, _ = self.crm.refresh()
        original = self.reader.request
        def fail_stage(source_id, payload, deadline):
            if source_id == SOURCES["stages"]:
                raise CRMError("Stage read failed")
            return original(source_id, payload, deadline)
        self.reader.records["deals"] = []
        self.reader.request = fail_stage
        failed, code = self.crm.refresh()
        self.assertEqual(code, 503)
        self.assertEqual(saved["deals"], failed["deals"])

    def test_successful_empty_snapshot(self):
        self.reader.records = {name: [] for name in SOURCES}
        state, code = self.crm.refresh()
        self.assertEqual(code, 200)
        self.assertTrue(state["has_snapshot"])
        self.assertEqual(state["deals"], [])

    def test_schema_drift_fails_closed(self):
        self.reader.request = Mock(return_value={"properties": {}})
        self.assertEqual(self.crm.refresh()[1], 503)
        self.assertFalse(self.crm.state()["has_snapshot"])

    def test_provider_capped_query_rejected(self):
        original = self.reader.request
        def capped(source_id, payload, deadline):
            response = original(source_id, payload, deadline)
            if payload is not None:
                response["request_status"] = {"type": "incomplete"}
            return response
        self.reader.request = capped
        self.assertEqual(self.crm.refresh()[1], 503)
        self.assertFalse(self.crm.state()["has_snapshot"])

    def test_pagination_collects_all_pages(self):
        original = self.reader.request
        def paginated(source_id, payload, deadline):
            response = original(source_id, payload, deadline)
            if source_id == SOURCES["deals"] and payload is not None:
                if not payload.get("start_cursor"):
                    response.update(has_more=True, next_cursor="second")
                else:
                    response["results"] = []
            return response
        self.reader.request = paginated
        self.assertEqual(self.crm.refresh()[1], 200)
        self.assertTrue(any(payload and payload.get("start_cursor") == "second" for _, payload in self.reader.calls))

    def test_repeated_cursor_and_truncated_property_rejected(self):
        original = self.reader.request
        def repeated(source_id, payload, deadline):
            response = original(source_id, payload, deadline)
            if payload is not None:
                response.update(has_more=True, next_cursor="repeat")
            return response
        self.reader.request = repeated
        self.assertEqual(self.crm.refresh()[1], 503)
        self.reader.request = original
        self.reader.records["deals"][0]["properties"]["Company"]["has_more"] = True
        self.assertEqual(self.crm.refresh()[1], 503)

    def test_date_only_and_timestamp_rules(self):
        records = sample_records()
        properties = records["deals"][0]["properties"]
        self.assertTrue(classify(records, self.now)[0]["overdue"])
        properties["Next action date"]["date"]["start"] = "2026-10-31"
        self.assertFalse(classify(records, self.now)[0]["overdue"])
        properties["Next action date"]["date"]["start"] = "2026-10-31T06:00:00Z"
        self.assertTrue(classify(records, self.now)[0]["overdue"])
        properties["Next action date"]["date"]["start"] = "2026-10-31T06:00:00"
        self.assertIn("Valid next action date", classify(records, self.now)[0]["missing"])

    def test_closed_and_on_hold_not_overdue(self):
        for status in ("Closed won", "Closed lost", "On hold"):
            records = sample_records()
            records["deals"][0]["properties"]["Deal status"]["status"]["name"] = status
            self.assertFalse(classify(records, self.now)[0]["overdue"])
            if status.startswith("Closed"):
                self.assertEqual(classify(records, self.now)[0]["missing"], [])

    def test_missing_fields_and_stage_mismatch(self):
        records = sample_records()
        properties = records["deals"][0]["properties"]
        properties["Primary owner"]["people"] = []
        properties["Next action date"]["date"] = None
        properties["Next action"]["rich_text"] = []
        records["stages"][0]["properties"]["Sales pipeline"]["relation"] = []
        missing = classify(records, self.now)[0]["missing"]
        self.assertEqual(missing, ["Next action", "Next action date", "Owner", "Stage / pipeline match"])

    def test_concurrent_refresh_does_not_read(self):
        self.crm.lock.acquire()
        try:
            self.assertEqual(self.crm.refresh()[1], 409)
            self.assertEqual(self.reader.calls, [])
        finally:
            self.crm.lock.release()

    def test_get_cached_only_and_refresh_csrf_guard(self):
        application = create_app(self.settings)
        application.extensions["brain_crm"].reader = self.reader
        client = application.test_client()
        self.assertEqual(client.get("/api/crm").status_code, 200)
        self.assertEqual(self.reader.calls, [])
        self.assertEqual(client.post("/api/crm/refresh").status_code, 403)
        self.assertEqual(client.post("/api/crm/refresh", headers={"X-Company-Brain": "1", "Origin": "https://evil.example"}).status_code, 403)

    def test_http_auth_failure_sanitized(self):
        reader = NotionReader("secret-test")
        reader.opener = Mock()
        reader.opener.open.side_effect = urllib.error.HTTPError("https://api.notion.com", 401, "secret-test", {}, None)
        with self.assertRaises(CRMError) as raised:
            reader.request(SOURCES["deals"], None, time.monotonic() + 90)
        self.assertIn("401", str(raised.exception))
        self.assertNotIn("secret-test", str(raised.exception))
        request = reader.opener.open.call_args[0][0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.host, "api.notion.com")
