import os
import json
import hashlib
import hmac
import tempfile
import time
import unittest
import urllib.error
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from app import create_app
from company_brain.config import Settings
from company_brain.crm import CRM, CRMError, FIELDS, SOURCES, NotionReader, classify
from company_brain.store import Store
from ossi_repository import OssiCustomerRepository, OssiRepositoryError, PostgresOssiCustomerRepository, SQLiteOssiCustomerRepository
from ossi_import import normalize_row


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

    def test_postgres_repository_implements_every_public_ossi_repository_operation(self):
        required = {
            name for name, value in OssiCustomerRepository.__dict__.items()
            if not name.startswith("_") and callable(value)
        }
        implemented = {
            name for name, value in PostgresOssiCustomerRepository.__dict__.items()
            if not name.startswith("_") and callable(value)
        }
        self.assertEqual(required - implemented, set())
        self.assertTrue(callable(PostgresOssiCustomerRepository.create_follow_up))
        self.assertTrue(callable(PostgresOssiCustomerRepository.complete_follow_up))

    def test_import_maps_call_reason_separately_from_follow_up(self):
        imported = normalize_row({"Yritys": "Example Oy", "Soittosyy": "Tarkista uusi tuotantolinja", "Seuraava tehtävä": "Sovi demo", "Määräpäivä": "2031-02-11"})
        self.assertEqual(imported["call_prompt"], "Tarkista uusi tuotantolinja")
        self.assertEqual(imported["task"], "Sovi demo")
        self.assertEqual(imported["due_date"], "2031-02-11")

    def test_call_prompt_persists_without_creating_a_follow_up(self):
        application = create_app(self.settings)
        repository = application.extensions["ossi_customer_repository"]
        customer_id = repository.import_customers([{"name": "Prompt Oy", "call_prompt": "Valmistautumisohje", "source": "Test"}])[0]
        customer = next(item for item in repository.list_customers() if item["id"] == customer_id)
        self.assertEqual(customer["call_prompt"], "Valmistautumisohje")
        repository.update_customer(customer_id, {"call_prompt": "Päivitetty valmistautumisohje"})
        customer = next(item for item in repository.list_customers() if item["id"] == customer_id)
        self.assertEqual(customer["call_prompt"], "Päivitetty valmistautumisohje")
        self.assertEqual(customer["task"], "")
        self.assertEqual(customer["tasks"], [])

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

    def test_local_call_cockpit_mutations_persist(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post("/api/crm/leads", json={"name": "Call Cockpit Oy"}, headers=headers)
        self.assertEqual(created.status_code, 201)
        lead_id = created.json["id"]
        self.assertEqual(client.patch(f"/api/crm/leads/{lead_id}", json={"notes": "Muistiinpano"}, headers=headers).status_code, 200)
        self.assertEqual(client.post(f"/api/crm/leads/{lead_id}/activities", json={"type": "Puhelu", "summary": "Vastasi", "stage": "Vastasi"}, headers=headers).status_code, 201)
        self.assertEqual(client.post(f"/api/crm/leads/{lead_id}/booking", json={"slot": "Ti 22.12 · 09:00"}, headers=headers).status_code, 201)
        imported = client.post("/api/crm/leads/batch", json={"leads": [{"name": "Tuonti Oy", "area": "Uusimaa"}]}, headers=headers)
        self.assertEqual(imported.status_code, 201)
        leads = {lead["id"]: lead for lead in client.get("/api/crm/leads").json["leads"]}
        self.assertEqual(leads[lead_id]["notes"], "Muistiinpano")
        self.assertEqual(leads[lead_id]["stage"], "Varaus tehty")
        self.assertTrue(any(activity["type"] == "Tapaaminen" for activity in leads[lead_id]["activities"]))
        self.assertEqual(leads[imported.json["ids"][0]]["name"], "Tuonti Oy")

    def test_macro_origin_is_allowed_for_crm_adapter(self):
        application = create_app(self.settings)
        response = application.test_client().get(
            "/api/crm/leads",
            headers={"Origin": "http://127.0.0.1:3000"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            "http://127.0.0.1:3000",
        )
        ossi_write = application.test_client().post(
            "/api/ossi/v1/customers",
            json={"name": "Dev Frontend Origin Oy"},
            headers={"Origin": "http://127.0.0.1:5174", "X-Company-Brain": "1"},
        )
        self.assertEqual(ossi_write.status_code, 201)

    def test_remote_ossi_rejects_development_origin(self):
        with patch.dict(os.environ, {"OSSI_ALLOW_REMOTE": "true"}):
            application = create_app(self.settings)
            response = application.test_client().post(
                "/api/ossi/v1/auth/login",
                json={"email": "admin@example.test", "password": "invalid"},
                headers={"Origin": "http://127.0.0.1:5174", "X-Company-Brain": "1"},
                environ_base={"REMOTE_ADDR": "10.0.0.7"},
            )
            self.assertEqual(response.status_code, 403)
            self.assertIsNone(response.headers.get("Access-Control-Allow-Origin"))

    def test_versioned_ossi_customer_contract_delegates_to_local_store(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        self.assertEqual(client.get("/api/ossi/v1/health").json["version"], "v1")
        created = client.post("/api/ossi/v1/customers", json={"name": "Ossi API Oy"}, headers=headers)
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]
        updated = client.patch(
            f"/api/ossi/v1/customers/{customer_id}",
            json={"notes": "Ossi contract works"},
            headers=headers,
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(client.get("/api/ossi/v1/customers").json["leads"][0]["notes"], "Ossi contract works")

    def test_ossi_configuration_is_public_and_secret_free(self):
        application = create_app(self.settings)
        response = application.test_client().get("/api/ossi/v1/config")
        self.assertEqual(response.status_code, 200)
        configuration = response.json
        self.assertEqual(configuration["version"], "v1")
        self.assertEqual(configuration["name"], "Ossi Customer CRM")
        self.assertEqual(len(configuration["functions"]), 5)
        self.assertEqual(
            {function["key"] for function in configuration["functions"]},
            {"account-contact-crm", "outreach-activity", "qualification-pipeline", "pilot-tracking", "analytics-reporting"},
        )
        self.assertIn("operational, tested, documented", configuration["launch_definition"])
        self.assertIn("pain_points", {field["key"] for field in configuration["fields"]})
        self.assertTrue({"pilot_agreement_status", "pilot_responsibilities", "pilot_results", "pilot_feedback", "pilot_conversion_decision"}.issubset({field["key"] for field in configuration["fields"]}))
        self.assertIn("Tarjous / pilotti", {stage["label"] for stage in configuration["stages"]})
        self.assertIn("email.approve", configuration["roles"]["manager"]["permissions"])
        self.assertIn("reports.read", configuration["roles"]["manager"]["permissions"])
        self.assertIn("manager", configuration["email_approval"]["permitted_approvers"])
        self.assertIn("email.send", configuration["roles"]["sales"]["permissions"])
        self.assertNotIn("admin.configure", configuration["roles"]["manager"]["permissions"])
        self.assertNotIn("email.send", configuration["roles"]["manager"]["permissions"])
        self.assertEqual(configuration["notion_column_map"]["Pain points"], "pain_points")
        self.assertNotIn("client_secret", json.dumps(configuration).lower())

    def test_ossi_configuration_is_admin_editable_and_tenant_scoped(self):
        application = create_app(self.settings)
        client = application.test_client()
        admin = {"X-Company-Brain": "1", "X-Ossi-User": "admin-user", "X-Ossi-Organization": "panmentis", "X-Ossi-Role": "admin"}
        other_admin = {**admin, "X-Ossi-Organization": "other-company"}
        viewer = {**admin, "X-Ossi-Role": "viewer"}
        configuration = client.get("/api/ossi/v1/config", headers=admin).json
        stages = [dict(stage) for stage in configuration["stages"]]
        stages[0]["label"] = "Uusi liidi"
        stages[0]["follow_up_days"] = 4
        updated = client.patch("/api/ossi/v1/config", json={"stages": stages}, headers=admin)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(client.get("/api/ossi/v1/config", headers=admin).json["stages"][0]["label"], "Uusi liidi")
        created = client.post("/api/ossi/v1/customers", json={"name": "Configured Follow-up Oy", "stage": "Uusi liidi"}, headers=admin)
        self.assertEqual(created.status_code, 201)
        follow_up = client.post("/api/ossi/v1/automation/follow-ups/run", json={"today": "2026-12-21"}, headers=admin)
        self.assertEqual(follow_up.status_code, 200)
        self.assertEqual(follow_up.json["tasks"][0]["due_date"], "2026-12-25")
        self.assertEqual(client.get("/api/ossi/v1/config", headers=other_admin).json["stages"][0]["label"], "Varaamaton")
        self.assertEqual(client.patch("/api/ossi/v1/config", json={"name": "Denied"}, headers=viewer).status_code, 403)

    def test_legacy_ossi_configuration_gains_manager_role_without_losing_labels(self):
        application = create_app(self.settings)
        repository = application.extensions["ossi_customer_repository"]
        legacy = repository.get_configuration("legacy-role-tenant")
        legacy["roles"].pop("manager")
        legacy["roles"]["admin"]["label"] = "Panmentis admin"
        legacy["roles"]["sales"]["permissions"] = ["crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send"]
        with application.extensions["brain_store"].transaction() as connection:
            connection.execute(
                "INSERT INTO local_ossi_configurations(organization_id,config_json,updated_by,updated_at) VALUES(?,?,?,?)",
                ("legacy-role-tenant", json.dumps(legacy), "test", time.time()),
            )
        upgraded = repository.get_configuration("legacy-role-tenant")
        self.assertIn("manager", upgraded["roles"])
        self.assertEqual(upgraded["roles"]["admin"]["label"], "Panmentis admin")
        self.assertIn("reports.read", upgraded["roles"]["sales"]["permissions"])

    def test_ossi_team_members_are_admin_managed_and_tenant_scoped(self):
        application = create_app(self.settings)
        client = application.test_client()
        admin = {"X-Company-Brain": "1", "X-Ossi-User": "admin-user", "X-Ossi-Organization": "panmentis", "X-Ossi-Role": "admin"}
        sales = {**admin, "X-Ossi-Role": "sales"}
        other_admin = {**admin, "X-Ossi-Organization": "other-company"}
        self.assertEqual(client.get("/api/ossi/v1/team/members", headers=admin).json["members"], [])
        manager_created = client.post(
            "/api/ossi/v1/team/members",
            json={"user_id": "commercial-lead", "display_name": "Leevi Commercial Lead", "email": "leevi@panmentis.test", "role": "manager"},
            headers=admin,
        )
        self.assertEqual(manager_created.status_code, 201)
        self.assertEqual(manager_created.json["member"]["role"], "manager")
        manager = {**admin, "X-Ossi-User": "commercial-lead", "X-Ossi-Role": "manager"}
        self.assertEqual(client.get("/api/ossi/v1/reports/pipeline", headers=manager).status_code, 200)
        self.assertEqual(client.patch("/api/ossi/v1/config", json={"name": "Denied"}, headers=manager).status_code, 403)
        created = client.post(
            "/api/ossi/v1/team/members",
            json={"user_id": "sales-user", "display_name": "Salla Sales", "email": "salla@panmentis.com", "role": "sales"},
            headers=admin,
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json["member"]["role"], "sales")
        self.assertEqual(client.post("/api/ossi/v1/team/members", json={"user_id": "sales-user", "display_name": "Duplicate", "role": "sales"}, headers=admin).status_code, 409)
        updated = client.patch("/api/ossi/v1/team/members/sales-user", json={"role": "viewer", "active": False}, headers=admin)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json["member"]["role"], "viewer")
        self.assertEqual(updated.json["member"]["active"], 0)
        self.assertEqual(client.patch("/api/ossi/v1/team/members/sales-user", json={"role": "admin"}, headers=sales).status_code, 403)
        self.assertEqual(client.get("/api/ossi/v1/team/members", headers=other_admin).json["members"], [])

    def test_ossi_import_preview_maps_notion_and_keeps_duplicates_out(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        existing = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Existing Oy", "domain": "existing.fi", "external_id": "page-existing"},
            headers=headers,
        )
        self.assertEqual(existing.status_code, 201)
        rows = [
            {"Yritys": "Existing Oy", "Verkkotunnus": "existing.fi", "Notion page ID": "page-existing"},
            {
                "id": "page-new",
                "url": "https://www.notion.so/page-new",
                "properties": {
                    "Yritys": {"type": "title", "title": [{"plain_text": "Notion Systems Oy"}]},
                    "Alue": {"type": "select", "select": {"name": "Helsinki"}},
                    "Segmentti": {"type": "multi_select", "multi_select": [{"name": "Ohjelmisto"}]},
                    "Kipupisteet": {"type": "rich_text", "rich_text": [{"plain_text": "Manuaalinen raportointi"}]},
                    "Pilot agreement status": {"type": "select", "select": {"name": "Allekirjoitettu"}},
                    "Pilot responsibilities": {"type": "rich_text", "rich_text": [{"plain_text": "Customer supplies sample data."}]},
                    "Next action": {"type": "rich_text", "rich_text": [{"plain_text": "Varaa esittely"}]},
                    "Next follow-up": {"type": "date", "date": {"start": "2031-02-03"}},
                },
            },
            {"Yritys": ""},
        ]
        preview = client.post(
            "/api/ossi/v1/customers/import/preview",
            json={"leads": rows, "source": "Notion/JSON-tuonti"},
            headers=headers,
        )
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json["valid_count"], 1)
        self.assertEqual(preview.json["duplicate_count"], 1)
        self.assertEqual(preview.json["invalid_count"], 1)
        self.assertEqual(preview.json["valid"][0]["name"], "Notion Systems Oy")
        self.assertEqual(preview.json["valid"][0]["external_id"], "page-new")
        self.assertEqual(preview.json["valid"][0]["pain_points"], "Manuaalinen raportointi")

        imported = client.post(
            "/api/ossi/v1/customers/batch",
            json={"leads": rows, "source": "Notion/JSON-tuonti"},
            headers=headers,
        )
        self.assertEqual(imported.status_code, 201)
        self.assertEqual(imported.json["created"], 1)
        self.assertEqual(imported.json["duplicate_count"], 1)
        customers = client.get("/api/ossi/v1/customers", headers=headers).json["leads"]
        imported_customer = next(item for item in customers if item["name"] == "Notion Systems Oy")
        self.assertEqual(imported_customer["external_id"], "page-new")
        self.assertEqual(imported_customer["source"], "Notion/JSON-tuonti")
        self.assertEqual(imported_customer["tasks"][0]["title"], "Varaa esittely")
        self.assertEqual(imported_customer["tasks"][0]["due_date"], "2031-02-03")
        self.assertEqual(imported_customer["pilot_agreement_status"], "Allekirjoitettu")
        self.assertEqual(imported_customer["pilot_responsibilities"], "Customer supplies sample data.")

    def test_ossi_follow_up_rules_create_idempotent_tasks_and_reports(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {
            "X-Company-Brain": "1",
            "X-Ossi-User": "sales-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "sales",
        }
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Rule Engine Oy", "source": "Tapahtuma"},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]
        first_run = client.post(
            "/api/ossi/v1/automation/follow-ups/run",
            json={"today": "2026-12-21"},
            headers=headers,
        )
        self.assertEqual(first_run.status_code, 200)
        self.assertEqual(first_run.json["created"], 1)
        self.assertEqual(first_run.json["tasks"][0]["rule"], "new-lead")
        self.assertEqual(first_run.json["tasks"][0]["due_date"], "2026-12-22")
        second_run = client.post(
            "/api/ossi/v1/automation/follow-ups/run",
            json={"today": "2026-12-21"},
            headers=headers,
        )
        self.assertEqual(second_run.status_code, 200)
        self.assertEqual(second_run.json["created"], 0)
        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual(customer["task"], "Seuraa uutta liidiä: Rule Engine Oy")
        self.assertEqual(customer["due_date"], "2026-12-22")

        inactive = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Inactive Rule Oy", "source": "Tapahtuma", "stage": "Vastasi"},
            headers=headers,
        )
        self.assertEqual(inactive.status_code, 201)
        inactive_id = inactive.json["id"]
        with application.extensions["brain_store"].transaction() as connection:
            connection.execute(
                "UPDATE local_crm_activities SET created_at=? WHERE lead_id=?",
                (time.time() - 15 * 86400, inactive_id),
            )
        inactive_report = client.get("/api/ossi/v1/reports/inactive-open", headers=headers)
        self.assertEqual(inactive_report.status_code, 200)
        self.assertTrue(any(item["id"] == inactive_id for item in inactive_report.json["customers"]))
        run_after_inactive = client.post(
            "/api/ossi/v1/automation/follow-ups/run",
            json={"today": "2026-12-21"},
            headers=headers,
        )
        self.assertEqual(run_after_inactive.status_code, 200)
        self.assertTrue(any(item["customer_id"] == inactive_id and item["rule"] == "inactive-open" for item in run_after_inactive.json["tasks"]))

        source_report = client.get("/api/ossi/v1/reports/source-conversion", headers=headers)
        self.assertEqual(source_report.status_code, 200)
        self.assertEqual(source_report.json["by_source"]["Tapahtuma"]["total"], 2)
        self.assertEqual(source_report.json["by_source"]["Tapahtuma"]["open"], 2)

    def test_ossi_customer_can_be_archived_and_restored(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post("/api/ossi/v1/customers", json={"name": "Archiveable Oy"}, headers=headers)
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]
        archived = client.patch(
            f"/api/ossi/v1/customers/{customer_id}",
            json={"done": 1},
            headers=headers,
        )
        self.assertEqual(archived.status_code, 200)
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["done"], 1)
        restored = client.patch(
            f"/api/ossi/v1/customers/{customer_id}",
            json={"done": 0},
            headers=headers,
        )
        self.assertEqual(restored.status_code, 200)
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["done"], 0)

    def test_ossi_integration_status_is_safe_and_configuration_driven(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {
            "X-Ossi-User": "sales-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "sales",
        }
        response = client.get("/api/ossi/v1/integrations", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item["key"] for item in response.json["integrations"]}, {"calendar", "email", "notetaker"})
        self.assertNotIn("client_secret", response.get_data(as_text=True))
        with patch.dict(
            os.environ,
            {
                "OSSI_GRAPH_TENANT_ID": "tenant",
                "OSSI_GRAPH_CLIENT_ID": "client",
                "OSSI_GRAPH_CLIENT_SECRET": "secret-value",
                "OSSI_GRAPH_ORGANIZER_EMAIL": "sales@panmentis.com",
                "OSSI_NOTETAKER_WEBHOOK_URL": "https://notetaker.example.test/webhook",
                "OSSI_NOTETAKER_WEBHOOK_SECRET": "notetaker-secret",
            },
        ):
            configured = client.get("/api/ossi/v1/integrations", headers=headers)
        self.assertTrue(all(item["status"] == "configured" for item in configured.json["integrations"]))
        self.assertNotIn("secret-value", configured.get_data(as_text=True))

    def test_ossi_notetaker_webhook_is_signed_and_idempotent(self):
        with patch.dict(os.environ, {"OSSI_NOTETAKER_WEBHOOK_SECRET": "webhook-secret"}):
            application = create_app(self.settings)
            client = application.test_client()
            headers = {
                "X-Company-Brain": "1",
                "X-Ossi-User": "notetaker-webhook",
                "X-Ossi-Organization": "panmentis",
                "X-Ossi-Role": "member",
            }
            created = client.post("/api/ossi/v1/customers", json={"name": "Webhook Oy"}, headers={**headers, "X-Ossi-Role": "sales"})
            customer_id = created.json["id"]
            payload = {"provider": "fathom", "event_id": "call-123", "customer_id": customer_id, "summary": "Asiakas kertoi raportoinnin olevan manuaalista."}
            raw = json.dumps(payload, ensure_ascii=False).encode()
            signature = hmac.new(b"webhook-secret", raw, hashlib.sha256).hexdigest()
            response = client.post(
                "/api/ossi/v1/webhooks/notetaker",
                data=raw,
                content_type="application/json",
                headers={**headers, "X-Ossi-Signature": signature},
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.json["duplicate"])
            duplicate = client.post(
                "/api/ossi/v1/webhooks/notetaker",
                data=raw,
                content_type="application/json",
                headers={**headers, "X-Ossi-Signature": f"sha256={signature}"},
            )
            self.assertEqual(duplicate.status_code, 200)
            self.assertTrue(duplicate.json["duplicate"])
            customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
            self.assertEqual(len([item for item in customer["activities"] if item["type"] == "Notetaker"]), 1)
            invalid = client.post(
                "/api/ossi/v1/webhooks/notetaker",
                data=raw,
                content_type="application/json",
                headers={**headers, "X-Ossi-Signature": "bad"},
            )
            self.assertEqual(invalid.status_code, 401)

    def test_ossi_customer_fields_and_organization_isolation(self):
        application = create_app(self.settings)
        client = application.test_client()
        panmentis = {
            "X-Company-Brain": "1",
            "X-Ossi-User": "sales-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "sales",
        }
        other_company = {
            **panmentis,
            "X-Ossi-User": "sales-2",
            "X-Ossi-Organization": "other-company",
        }
        created = client.post(
            "/api/ossi/v1/customers",
            json={
                "name": "Scoped Customer Oy",
                "pain_points": "Raportointi on manuaalista",
                "source_url": "https://example.test/source",
                "next_action": "Varaa demo",
                "next_follow_up": "2026-12-29",
            },
            headers=panmentis,
        )
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]

        customer = client.get("/api/ossi/v1/customers", headers=panmentis).json["leads"][0]
        self.assertEqual(customer["pain_points"], "Raportointi on manuaalista")
        self.assertEqual(customer["source_url"], "https://example.test/source")
        self.assertEqual(customer["next_action"], "Varaa demo")
        self.assertEqual(customer["next_follow_up"], "2026-12-29")
        self.assertEqual(customer["activities"][0]["actor"], "sales-1")
        self.assertEqual(
            client.patch(
                f"/api/ossi/v1/customers/{customer_id}",
                json={"name": "Scoped Customer Renamed Oy"},
                headers=panmentis,
            ).status_code,
            200,
        )
        self.assertEqual(
            client.get("/api/ossi/v1/customers", headers=panmentis).json["leads"][0]["name"],
            "Scoped Customer Renamed Oy",
        )
        self.assertEqual(client.get("/api/ossi/v1/customers", headers=other_company).json["leads"], [])
        self.assertEqual(
            client.patch(
                f"/api/ossi/v1/customers/{customer_id}",
                json={"notes": "Cross-tenant write must fail"},
                headers=other_company,
            ).status_code,
            404,
        )

    def test_ossi_mutations_keep_actor_and_stage_updates_in_tenant(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {
            "X-Company-Brain": "1",
            "X-Ossi-User": "sales-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "sales",
        }
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Audit trail Oy"},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]

        self.assertEqual(
            client.post(
                f"/api/ossi/v1/customers/{customer_id}/activities",
                json={"type": "call", "summary": "Vastasi", "stage": "Vastasi"},
                headers=headers,
            ).status_code,
            201,
        )
        self.assertEqual(
            client.post(
                f"/api/ossi/v1/customers/{customer_id}/bookings",
                json={"slot": "2026-12-22T09:00"},
                headers=headers,
            ).status_code,
            201,
        )
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["stage"], "Tapaaminen sovittu")
        self.assertTrue(all(activity["actor"] == "sales-1" for activity in customer["activities"]))

    def test_ossi_email_draft_is_editable_and_requires_approval(self):
        application = create_app(self.settings)
        client = application.test_client()
        sales = {
            "X-Company-Brain": "1",
            "X-Ossi-User": "sales-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "sales",
        }
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Email follow-up Oy", "contact": "Laura", "email": "laura@example.test"},
            headers=sales,
        )
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]

        draft = client.post(
            f"/api/ossi/v1/customers/{customer_id}/email-drafts",
            json={},
            headers=sales,
        )
        self.assertEqual(draft.status_code, 201)
        draft_id = draft.json["draft"]["id"]
        self.assertEqual(draft.json["draft"]["to_email"], "laura@example.test")
        self.assertEqual(draft.json["draft"]["status"], "draft")

        edited = client.patch(
            f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}",
            json={"subject": "Sovitaan seuraava askel", "body": "Hei Laura,\n\nSopiiko ensi viikko?"},
            headers=sales,
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json["draft"]["subject"], "Sovitaan seuraava askel")

        approved = client.post(
            f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}/approve",
            headers=sales,
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json["draft"]["status"], "approved")
        self.assertEqual(approved.json["draft"]["approved_by"], "sales-1")
        class FakeGraph:
            def send_email(self, draft):
                self.draft = draft
                return {"provider": "fake-graph", "status": "sent"}

        application.extensions["ossi_graph"] = FakeGraph()
        sent = client.post(
            f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}/send",
            headers=sales,
        )
        self.assertEqual(sent.status_code, 200)
        self.assertEqual(sent.json["draft"]["status"], "sent")
        self.assertEqual(sent.json["delivery"]["provider"], "fake-graph")
        self.assertEqual(
            client.patch(
                f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}",
                json={"subject": "Muutos hyväksynnän jälkeen", "body": "Ei saa muuttua"},
                headers=sales,
            ).status_code,
            400,
        )
        viewer = {**sales, "X-Ossi-User": "viewer-1", "X-Ossi-Role": "viewer"}
        self.assertEqual(
            client.post(
                f"/api/ossi/v1/customers/{customer_id}/email-drafts",
                json={},
                headers=viewer,
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}/approve",
                headers=viewer,
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                f"/api/ossi/v1/customers/{customer_id}/email-drafts/{draft_id}/send",
                headers=viewer,
            ).status_code,
            403,
        )

    def test_ossi_demo_seed_is_explicit_and_uses_real_repository_rows(self):
        with patch.dict(os.environ, {"OSSI_SEED_DEMO_DATA": "true"}):
            application = create_app(self.settings)
            leads = application.test_client().get("/api/ossi/v1/customers").json["leads"]
        self.assertEqual(len(leads), 3)
        self.assertTrue(all(lead["organization_id"] == "panmentis-demo" for lead in leads))
        self.assertTrue(any(lead["name"] == "Rakennusliike Kallio Oy" for lead in leads))

    def test_ossi_api_requires_identity_and_enforces_role_permissions(self):
        application = create_app(self.settings)
        client = application.test_client()
        self.assertEqual(client.get("/api/ossi/v1/customers", environ_base={"REMOTE_ADDR": "10.0.0.8"}).status_code, 403)
        viewer = {
            "X-Ossi-User": "viewer-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "viewer",
        }
        self.assertEqual(client.get("/api/ossi/v1/customers", headers=viewer).status_code, 200)
        self.assertEqual(client.post("/api/ossi/v1/customers", json={"name": "Denied Oy"}, headers=viewer).status_code, 403)

    def test_ossi_role_can_be_resolved_from_active_roster_when_gateway_role_is_absent(self):
        application = create_app(self.settings)
        client = application.test_client()
        admin = {"X-Company-Brain": "1", "X-Ossi-User": "bootstrap-admin", "X-Ossi-Organization": "panmentis", "X-Ossi-Role": "admin"}
        created = client.post(
            "/api/ossi/v1/team/members",
            json={"user_id": "rostered-admin", "display_name": "Roster Admin", "role": "admin"},
            headers=admin,
        )
        self.assertEqual(created.status_code, 201)
        no_role = {"X-Company-Brain": "1", "X-Ossi-User": "rostered-admin", "X-Ossi-Organization": "panmentis"}
        with patch.dict(os.environ, {"OSSI_AUTH_MODE": "gateway"}):
            self.assertEqual(client.get("/api/ossi/v1/config", headers=no_role).status_code, 200)
            self.assertEqual(client.patch("/api/ossi/v1/config", json={"name": "Roster-managed Ossi"}, headers=no_role).status_code, 200)
        deactivated = client.patch("/api/ossi/v1/team/members/rostered-admin", json={"active": False}, headers=admin)
        self.assertEqual(deactivated.status_code, 200)
        with patch.dict(os.environ, {"OSSI_AUTH_MODE": "gateway"}):
            self.assertEqual(client.get("/api/ossi/v1/config", headers=no_role).status_code, 401)

    def test_ossi_reports_use_the_customer_repository(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        client.post("/api/ossi/v1/customers", json={"name": "Pipeline Oy"}, headers=headers)
        report = client.get("/api/ossi/v1/reports/pipeline", headers=headers)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json["report"], "pipeline")
        self.assertEqual(report.json["total"], 1)
        self.assertEqual(report.json["by_stage"]["Varaamaton"], 1)

    def test_ossi_activity_booking_and_overdue_report_are_persistent(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Seuranta Oy"},
            headers=headers,
        )
        customer_id = created.json["id"]
        client.patch(
            f"/api/ossi/v1/customers/{customer_id}",
            json={"due_date": "2020-01-01"},
            headers=headers,
        )

        activity = client.post(
            f"/api/ossi/v1/customers/{customer_id}/activities",
            json={"type": "call", "summary": "Puhelu kirjattu", "stage": "Vastasi"},
            headers=headers,
        )
        self.assertEqual(activity.status_code, 201)
        # Test failed booking that should not advance stage
        booking_data = {
            "slot": "2026-12-22T09:00:00",
            "accepted": False
        }
        response = client.post(
            f"/api/ossi/v1/customers/{customer_id}/bookings",
            json=booking_data,
            headers=headers
        )
        self.assertEqual(response.status_code, 409)

        # Verify stage remains unchanged
        response = client.get(
            "/api/ossi/v1/customers",
            headers=headers
        )
        data = response.json
        leads = data["leads"]
        customer = next((c for c in leads if c["id"] == customer_id), None)
        self.assertIsNotNone(customer)
        self.assertEqual(customer["stage"], "Vastasi")
        booking = client.post(
            f"/api/ossi/v1/customers/{customer_id}/bookings",
            json={"slot": "2026-12-22T09:00"},
            headers=headers,
        )
        self.assertEqual(booking.status_code, 201)

        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["stage"], "Tapaaminen sovittu")
        self.assertTrue(any(item["type"] == "Tapaaminen" for item in customer["activities"]))
        # A booked meeting from yesterday is represented as an overdue open task.
        overdue_report = client.get("/api/ossi/v1/reports/overdue-follow-ups", headers=headers).json
        self.assertEqual(overdue_report["total"], 1)
        self.assertTrue(overdue_report["customers"][0]["overdue_tasks"])
        overdue_task = client.post(
            f"/api/ossi/v1/customers/{customer_id}/follow-ups",
            json={"title": "Soita takaisin", "due_date": "2020-01-02", "owner": "Leevi"},
            headers=headers,
        )
        self.assertEqual(overdue_task.status_code, 201)
        overdue_report = client.get("/api/ossi/v1/reports/overdue-follow-ups", headers=headers).json
        self.assertEqual(overdue_report["total"], 1)
        self.assertEqual(
            {task["title"] for task in overdue_report["customers"][0]["overdue_tasks"]},
            {"Soita takaisin", "Teams-tapaaminen vahvistettu: 2026-12-22T09:00"},
        )

    def test_ossi_follow_up_create_complete_and_next_task_sync(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        customer_id = client.post("/api/ossi/v1/customers", json={"name": "Follow-up Oy"}, headers=headers).json["id"]
        invalid_date = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups", json={"title": "Invalid date", "due_date": "2030-W01-2"}, headers=headers)
        self.assertEqual(invalid_date.status_code, 400)
        first = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups", json={"title": "Soita yhteyshenkilölle", "due_date": "2030-01-02", "owner": "Leevi"}, headers=headers)
        second = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups", json={"title": "Lähetä esittely", "due_date": "2030-01-04", "owner": "Leevi"}, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["task"], "Soita yhteyshenkilölle")
        self.assertEqual(len(customer["tasks"]), 2)
        completed = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups/{first.json['id']}/complete", headers=headers)
        self.assertEqual(completed.status_code, 200)
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["task"], "Lähetä esittely")
        self.assertEqual([task["id"] for task in customer["tasks"]], [second.json["id"]])
        self.assertTrue(any("Tehtävä valmis" in activity["summary"] for activity in customer["activities"]))
        completed = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups/{first.json['id']}/complete", headers=headers)
        self.assertEqual(completed.status_code, 404)
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(len([act for act in customer["activities"] if "Tehtävä valmis" in act["summary"]]), 1)

    def test_ossi_opportunity_fields_validate_persist_and_import(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post("/api/ossi/v1/customers", json={"name": "Pipeline Value Oy"}, headers=headers)
        customer_id = created.json["id"]
        update = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Tarjous / pilotti", "opportunity_value": 12500.5, "expected_close_date": "2031-02-01"}, headers=headers)
        self.assertEqual(update.status_code, 200)
        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual(customer["opportunity_value"], 12500.5)
        self.assertEqual(customer["expected_close_date"], "2031-02-01")
        bad_value = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"opportunity_value": -1}, headers=headers)
        bad_date = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"expected_close_date": "not-a-date"}, headers=headers)
        self.assertEqual(bad_value.status_code, 400)
        self.assertEqual(bad_date.status_code, 400)
        missing_lost_reason = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Ei kiinnostunut"}, headers=headers)
        self.assertEqual(missing_lost_reason.status_code, 400)
        lost = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Ei kiinnostunut", "lost_reason": "Budjetti puuttuu"}, headers=headers)
        self.assertEqual(lost.status_code, 200)
        reopened = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Työstettävä"}, headers=headers)
        self.assertEqual(reopened.status_code, 200)
        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual(customer["lost_reason"], "")
        imported = client.post("/api/ossi/v1/customers/batch", json={"leads": [{"Yritys": "Imported Pipeline Oy", "Myyntimahdollisuuden arvo": "7500", "Arvioitu sulkeutumispäivä": "2031-03-01", "Hävitty syy": "Ei ajankohtainen"}]}, headers=headers)
        self.assertEqual(imported.status_code, 201)
        imported_customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["name"] == "Imported Pipeline Oy")
        self.assertEqual(imported_customer["opportunity_value"], 7500)
        self.assertEqual(imported_customer["expected_close_date"], "2031-03-01")

    def test_ossi_pilot_tracking_fields_persist(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        customer_id = client.post("/api/ossi/v1/customers", json={"name": "Pilot Account Oy"}, headers=headers).json["id"]
        response = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"pilot_status": "Käynnissä", "pilot_agreement_status": "Allekirjoitettu", "pilot_data_status": "Tarkistettu", "pilot_start_date": "2031-04-01", "pilot_end_date": "2031-05-01", "pilot_responsibilities": "Asiakas toimittaa datan, Leevi vetää kickoffin.", "pilot_results": "Aikasäästö 18 %.", "pilot_feedback": "Asiakas haluaa jatkaa.", "pilot_conversion_decision": "Muunna asiakkaaksi", "pilot_notes": "Data valmis, seurataan säästöjä"}, headers=headers)
        self.assertEqual(response.status_code, 200)
        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual(customer["pilot_status"], "Käynnissä")
        self.assertEqual(customer["pilot_agreement_status"], "Allekirjoitettu")
        self.assertEqual(customer["pilot_data_status"], "Tarkistettu")
        self.assertEqual(customer["pilot_start_date"], "2031-04-01")
        self.assertEqual(customer["pilot_end_date"], "2031-05-01")
        self.assertEqual(customer["pilot_responsibilities"], "Asiakas toimittaa datan, Leevi vetää kickoffin.")
        self.assertEqual(customer["pilot_results"], "Aikasäästö 18 %.")
        self.assertEqual(customer["pilot_feedback"], "Asiakas haluaa jatkaa.")
        self.assertEqual(customer["pilot_conversion_decision"], "Muunna asiakkaaksi")
        self.assertEqual(customer["pilot_notes"], "Data valmis, seurataan säästöjä")

    def test_icp_roundtrip_and_permissions(self):
        client = create_app(self.settings).test_client()
        h = {"X-Company-Brain":"1", "X-Ossi-User":"leevi", "X-Ossi-Organization":"rubric-test", "X-Ossi-Role":"sales"}
        url = "/api/ossi/v1/customers"
        item = url + "/" + client.post(url, json={"name":"Test Oy"}, headers=h).json["id"]
        def read():
            return client.get(url, headers=h).json["leads"][0]
        self.assertIsNone(read()["icp"]["score"])
        patch = {"expected_updated_at":read()["updated_at"], "icp_industry":5, "icp_size":0}
        for v in (False, 1.5, 6, -1):
            self.assertEqual(client.patch(item,json={**patch,"icp_size":v},headers=h).status_code,400)
        self.assertEqual(client.patch(item,json=patch,headers=h).status_code,200)
        self.assertEqual(read()["icp"], {"score":56,"coverage":45})
        self.assertEqual(client.patch(item,json=patch,headers=h).status_code,409)
        self.assertEqual(client.patch(item,json={"expected_updated_at":read()["updated_at"],"icp_size":None},headers=h).status_code,200)
        self.assertEqual(read()["icp"], {"score":100,"coverage":25})
        weights = client.get(url,headers=h).json["weights"]
        data = {"expected_weights":weights,"icp_weights":dict(weights,icp_industry=20,icp_size=25)}
        self.assertEqual(client.patch("/api/ossi/v1/config",json=data,headers=h).status_code,403)
        admin = {**h,"X-Ossi-Role":"admin"}
        self.assertEqual(client.patch("/api/ossi/v1/config",json=data,headers=admin).status_code,200)
        self.assertEqual(read()["icp"]["coverage"],20)
        self.assertEqual(client.patch("/api/ossi/v1/config",json=data,headers=admin).status_code,409)
        tasks = item + "/follow-ups"
        for day in ("01","02"):
            response = client.post(tasks,json={"title":day,"due_date":"2031-01-"+day,"owner":"Leevi"},headers=h)
            if day=="01":
                task = tasks + "/" + response.json["id"]
        edit = {"due_date":"2031-01-03","owner":"Ina"}
        self.assertEqual(client.patch(task,json=edit,headers=h).status_code,200)
        self.assertEqual(read()["task"],"02")
        self.assertEqual(client.patch(task,json=edit,headers={**h,"X-Ossi-Organization":"other"}).status_code,404)
        self.assertEqual(client.post(task+"/complete",headers=h,json={}).status_code,200)
        self.assertEqual(client.patch(task,json=edit,headers=h).status_code,404)
        outcome = "Ei kiinnostunut"
        self.assertEqual(client.post(item+"/activities",json={"type":"call","summary":outcome,"stage":outcome},headers=h).status_code,201)
        self.assertEqual(read()["stage"], outcome)
        self.assertTrue(read()["lost_reason"])
        for stage, count in [(outcome,1),("Pilotti",0)]:
            report = client.get("/api/ossi/v1/reports/summary",query_string={"stage":stage},headers=h)
            self.assertEqual(report.json["totals"]["companies"],count)
        self.assertEqual(sum(a["type"]=="call" for a in read()["activities"]),1)

    def test_ossi_sales_journey_from_prospect_to_converted_customer(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1", "X-Ossi-User": "leevi", "X-Ossi-Organization": "journey-test", "X-Ossi-Role": "sales"}
        created = client.post("/api/ossi/v1/customers", json={"name": "Journey Works Oy", "owner": "Leevi", "buying_signal": "Uusi tehdas investointi", "call_prompt": "Kysy investoinnin aikataulusta"}, headers=headers)
        self.assertEqual(created.status_code, 201)
        customer_id = created.json["id"]

        for stage, extra in (("Kvalifioitu", {"icp_status": "Kyllä", "opportunity_value": 24000, "expected_close_date": "2031-06-30"}), ("Tapaaminen sovittu", {}), ("Tarjous / pilotti", {})):
            response = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": stage, **extra}, headers=headers)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(client.post(f"/api/ossi/v1/customers/{customer_id}/activities", json={"type": "Puhelu", "summary": "Vastasi, sovittiin kartoitus"}, headers=headers).status_code, 201)
        follow_up = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups", json={"title": "Valmistele kartoitus", "due_date": "2031-04-04", "owner": "Leevi"}, headers=headers)
        self.assertEqual(follow_up.status_code, 201)
        pilot = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Pilotti", "pilot_status": "Käynnissä", "pilot_agreement_status": "Allekirjoitettu", "pilot_data_status": "Tarkistettu", "pilot_start_date": "2031-04-10", "pilot_end_date": "2031-05-10", "pilot_responsibilities": "Asiakas toimittaa tapahtumatiedot, Leevi koordinoi käyttöönoton.", "pilot_results": "Käsittelyaika laski 18 prosenttia.", "pilot_feedback": "Jatkuvalle sopimukselle on tarve.", "pilot_conversion_decision": "Muunna asiakkaaksi"}, headers=headers)
        self.assertEqual(pilot.status_code, 200)
        completed = client.post(f"/api/ossi/v1/customers/{customer_id}/follow-ups/{follow_up.json['id']}/complete", headers=headers)
        self.assertEqual(completed.status_code, 200)
        converted = client.patch(f"/api/ossi/v1/customers/{customer_id}", json={"stage": "Asiakas", "pilot_status": "Muunnettu jatkuvaksi"}, headers=headers)
        self.assertEqual(converted.status_code, 200)

        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual(customer["stage"], "Asiakas")
        self.assertEqual(customer["opportunity_value"], 24000)
        self.assertEqual(customer["call_prompt"], "Kysy investoinnin aikataulusta")
        self.assertEqual(customer["pilot_results"], "Käsittelyaika laski 18 prosenttia.")
        self.assertEqual(customer["tasks"], [])
        self.assertTrue(any("Tehtävä valmis" in event["summary"] for event in customer["activities"]))
        report = client.get("/api/ossi/v1/reports/pipeline?owner=Leevi", headers=headers)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json["by_stage"]["Asiakas"], 1)

    def test_ossi_company_supports_multiple_contacts_and_primary_compatibility(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        customer_id = client.post("/api/ossi/v1/customers", json={"name": "Contacts Oy"}, headers=headers).json["id"]
        first = client.post(f"/api/ossi/v1/customers/{customer_id}/contacts", json={"name": "Laura Niemi", "role": "CEO", "email": "laura@example.test"}, headers=headers)
        second = client.post(f"/api/ossi/v1/customers/{customer_id}/contacts", json={"name": "Mikko Kallio", "role": "Operations", "phone": "+358 40 123 4567"}, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        customer = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["id"] == customer_id)
        self.assertEqual([contact["name"] for contact in customer["contacts"]], ["Laura Niemi", "Mikko Kallio"])
        self.assertEqual(customer["contact"], "Laura Niemi")
        self.assertEqual(customer["email"], "laura@example.test")
        self.assertEqual(client.post(f"/api/ossi/v1/customers/{customer_id}/contacts", json={"name": ""}, headers=headers).status_code, 400)

    def test_ossi_primary_contacts_are_linked_immediately_on_company_create_and_import(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post("/api/ossi/v1/customers", json={"name": "Direct Contact Oy", "contact": "Aino Direct", "role": "CEO"}, headers=headers)
        imported = client.post("/api/ossi/v1/customers/batch", json={"leads": [{"Yritys": "Imported Contact Oy", "Yhteyshenkilö": "Matti Import", "Rooli": "COO"}]}, headers=headers)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(imported.status_code, 201)
        leads = client.get("/api/ossi/v1/customers", headers=headers).json["leads"]
        direct = next(item for item in leads if item["id"] == created.json["id"])
        imported_lead = next(item for item in leads if item["name"] == "Imported Contact Oy")
        self.assertEqual(direct["contacts"][0]["name"], "Aino Direct")
        self.assertEqual(imported_lead["contacts"][0]["name"], "Matti Import")

    def test_ossi_json_import_preserves_multiple_contacts_per_company(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1"}
        response = client.post("/api/ossi/v1/customers/batch", json={"leads": [{
            "Yritys": "Multiple Contacts Oy",
            "Yhteyshenkilö": "Laura Primary",
            "Rooli": "CFO",
            "contacts": [
                {"name": "Laura Primary", "role": "CFO", "email": "laura@example.test", "is_primary": True},
                {"name": "Mikko Secondary", "role": "Controller", "phone": "+358 40 123 4567"},
            ],
        }]}, headers=headers)
        self.assertEqual(response.status_code, 201)
        company = next(item for item in client.get("/api/ossi/v1/customers", headers=headers).json["leads"] if item["name"] == "Multiple Contacts Oy")
        self.assertEqual({contact["name"] for contact in company["contacts"]}, {"Laura Primary", "Mikko Secondary"})
        secondary = next(contact for contact in company["contacts"] if contact["name"] == "Mikko Secondary")
        self.assertEqual(secondary["phone"], "+358 40 123 4567")
        self.assertEqual(secondary["is_primary"], 0)

    def test_ossi_frontend_has_its_own_served_route_and_remote_gate(self):
        client = create_app(self.settings).test_client()
        with tempfile.TemporaryDirectory() as frontend_dir:
            Path(frontend_dir, "index.html").write_text('<html><script src="/app/ossi/crm/assets/app.js"></script></html>')
            Path(frontend_dir, "assets").mkdir()
            Path(frontend_dir, "assets", "app.js").write_text("console.log('Ossi')")
            client.application.config["OSSI_FRONTEND_DIST"] = frontend_dir
            page = client.get("/app/ossi/crm")
            self.assertEqual(page.status_code, 200)
            self.assertIn("/app/ossi/crm/assets/app.js", page.get_data(as_text=True))
            asset = client.get("/app/ossi/crm/assets/app.js")
            self.assertIn("console.log", asset.get_data(as_text=True))
            asset.close()
            page.close()
            with patch.dict(os.environ, {"OSSI_ALLOW_REMOTE": "false"}):
                blocked = client.get("/app/ossi/crm", environ_base={"REMOTE_ADDR": "10.0.0.7"})
                self.assertEqual(blocked.status_code, 403)
                self.assertEqual(client.get("/health/ossi", environ_base={"REMOTE_ADDR": "10.0.0.7"}).status_code, 403)
            with patch.dict(os.environ, {"OSSI_ALLOW_REMOTE": "true"}):
                allowed_page = client.get("/app/ossi/crm", environ_base={"REMOTE_ADDR": "10.0.0.7"})
                self.assertEqual(allowed_page.status_code, 200)
                allowed_page.close()
                self.assertEqual(client.get("/health/ossi", environ_base={"REMOTE_ADDR": "10.0.0.7"}).status_code, 200)
                self.assertEqual(client.get("/api/ossi/v1/customers", environ_base={"REMOTE_ADDR": "10.0.0.7"}).status_code, 401)

    def test_ossi_email_password_auth_uses_roster_role_and_revokes_sessions(self):
        environment = {
            "OSSI_AUTH_MODE": "password",
            "OSSI_SESSION_SECRET": "local-test-session-secret-with-more-than-32-characters",
            "OSSI_COOKIE_SECURE": "false",
            "OSSI_ORGANIZATION_ID": "panmentis-auth-test",
            "OSSI_BOOTSTRAP_ADMIN_EMAIL": "admin@example.test",
            "OSSI_BOOTSTRAP_ADMIN_PASSWORD": "long-test-password-123",
            "OSSI_BOOTSTRAP_ADMIN_NAME": "Test Admin",
        }
        with patch.dict(os.environ, environment):
            application = create_app(self.settings)
            client = application.test_client()
            self.assertEqual(client.get("/api/ossi/v1/customers").status_code, 401)
            bad_login = client.post("/api/ossi/v1/auth/login", json={"email": "admin@example.test", "password": "wrong"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(bad_login.status_code, 401)
            login = client.post("/api/ossi/v1/auth/login", json={"email": "admin@example.test", "password": "long-test-password-123"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(login.status_code, 200)
            self.assertEqual(login.json["user"]["role"], "admin")
            self.assertEqual(client.get("/api/ossi/v1/customers").status_code, 200)
            self.assertTrue(client.get_cookie("session").http_only)
            other_client = application.test_client()
            self.assertEqual(other_client.post("/api/ossi/v1/auth/login", json={"email": "admin@example.test", "password": "long-test-password-123"}, headers={"X-Company-Brain": "1"}).status_code, 200)
            rejected_change = client.post("/api/ossi/v1/auth/password", json={"current_password": "wrong", "new_password": "new-secure-password-456"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(rejected_change.status_code, 401)
            short_change = client.post("/api/ossi/v1/auth/password", json={"current_password": "long-test-password-123", "new_password": "short"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(short_change.status_code, 400)
            changed = client.post("/api/ossi/v1/auth/password", json={"current_password": "long-test-password-123", "new_password": "new-secure-password-456"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(changed.status_code, 200)
            self.assertFalse(changed.json["authenticated"])
            self.assertEqual(client.get("/api/ossi/v1/customers").status_code, 401)
            self.assertEqual(other_client.get("/api/ossi/v1/customers").status_code, 401)
            self.assertFalse(other_client.get("/api/ossi/v1/auth/session").json["authenticated"])
            old_login = client.post("/api/ossi/v1/auth/login", json={"email": "admin@example.test", "password": "long-test-password-123"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(old_login.status_code, 401)
            new_login = client.post("/api/ossi/v1/auth/login", json={"email": "admin@example.test", "password": "new-secure-password-456"}, headers={"X-Company-Brain": "1"})
            self.assertEqual(new_login.status_code, 200)

    def test_ossi_bootstrap_recovers_when_another_worker_creates_admin_first(self):
        environment = {
            "OSSI_AUTH_MODE": "password",
            "OSSI_SESSION_SECRET": "local-test-session-secret-with-more-than-32-characters",
            "OSSI_ORGANIZATION_ID": "panmentis-bootstrap-race-test",
            "OSSI_BOOTSTRAP_ADMIN_EMAIL": "admin@example.test",
            "OSSI_BOOTSTRAP_ADMIN_PASSWORD": "long-test-password-123",
            "OSSI_BOOTSTRAP_ADMIN_NAME": "Test Admin",
        }
        original_create = SQLiteOssiCustomerRepository.create_team_member

        def create_then_report_race(repository, payload, organization_id="panmentis-demo", actor="system"):
            original_create(repository, payload, organization_id, actor)
            raise OssiRepositoryError("Tiimin jäsen on jo lisätty", 409)

        with patch.dict(os.environ, environment), patch.object(
            SQLiteOssiCustomerRepository,
            "create_team_member",
            autospec=True,
            side_effect=create_then_report_race,
        ):
            application = create_app(self.settings)
            login = application.test_client().post(
                "/api/ossi/v1/auth/login",
                json={"email": "admin@example.test", "password": "long-test-password-123"},
                headers={"X-Company-Brain": "1"},
            )
            self.assertEqual(login.status_code, 200)

    def test_ossi_booking_uses_configured_teams_provider_and_persists_link(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}

        class FakeCalendar:
            class configuration:
                configured = True

            def create_teams_event(self, customer, slot):
                self.request = (customer, slot)
                return {"provider": "fake-graph", "event_id": "event-1", "join_url": "https://teams.test/event-1"}

        application.extensions["ossi_graph"] = FakeCalendar()
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Teams booking Oy", "email": "team@example.test"},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201)
        booking = client.post(
            f"/api/ossi/v1/customers/{created.json['id']}/bookings",
            json={"slot": "2026-12-22T09:00"},
            headers=headers,
        )
        self.assertEqual(booking.status_code, 201)
        self.assertEqual(booking.json["integration"], "fake-graph")
        self.assertEqual(booking.json["meeting_url"], "https://teams.test/event-1")
        customer = client.get("/api/ossi/v1/customers", headers=headers).json["leads"][0]
        self.assertEqual(customer["tasks"][0]["provider"], "fake-graph")
        self.assertEqual(customer["tasks"][0]["meeting_url"], "https://teams.test/event-1")

    def test_ossi_summary_report_counts_sales_activities_and_pipeline(self):
        client = create_app(self.settings).test_client()
        headers = {"X-Company-Brain": "1", "X-Ossi-User": "leevi", "X-Ossi-Organization": "panmentis", "X-Ossi-Role": "sales"}
        active = client.post("/api/ossi/v1/customers", json={"name": "Qualified Pilot Oy", "owner": "Leevi", "stage": "Kvalifioitu", "icp_status": "Kyllä", "opportunity_value": 1500, "pilot_status": "Käynnissä"}, headers=headers).json["id"]
        won = client.post("/api/ossi/v1/customers", json={"name": "Won Oy", "owner": "Leevi", "stage": "Asiakas"}, headers=headers).json["id"]
        lost = client.post("/api/ossi/v1/customers", json={"name": "Lost Oy", "owner": "Leevi", "stage": "Ei kiinnostunut", "lost_reason": "Budjetti"}, headers=headers).json["id"]
        with patch('ossi_repository.time.time', return_value=datetime.fromisoformat('2026-01-14T23:05:00+00:00').timestamp()):
            for kind, summary in (("call", "Vastasi"), ("call", "Ei vastausta"), ("Tapaaminen", "Teams-kutsu"), ("Sähköposti", "Hyväksytty viesti lähetetty")):
                self.assertEqual(client.post(f"/api/ossi/v1/customers/{active}/activities", json={"type": kind, "summary": summary}, headers=headers).status_code, 201)
        today = "2026-01-15"
        report = client.get(f"/api/ossi/v1/reports/summary?from={today}&to={today}&owner=Leevi", headers=headers)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json["totals"]["calls"], 2)
        self.assertEqual(report.json["totals"]["connections"], 1)
        self.assertEqual(report.json["totals"]["meetings"], 1)
        self.assertEqual(report.json["totals"]["emails"], 1)
        self.assertEqual(report.json["totals"]["qualified"], 1)
        self.assertEqual(report.json["totals"]["active_pilots"], 1)
        self.assertEqual(report.json["totals"]["open_opportunities"], 1)
        self.assertEqual(report.json["totals"]["pipeline_value"], 1500)
        self.assertEqual(report.json["totals"]["win_rate"], 0.5)
        self.assertEqual(client.get("/api/ossi/v1/reports/summary?from=bad", headers=headers).status_code, 400)

    def test_ossi_overdue_report_excludes_terminal_customers(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Myöhässä Oy"},
            headers=headers,
        )
        client.patch(
            f"/api/ossi/v1/customers/{created.json['id']}",
            json={"stage": "Työstettävä"},
            headers=headers,
        )
        client.post(
            f"/api/ossi/v1/customers/{created.json['id']}/follow-ups",
            json={"title": "Soita takaisin", "due_date": "2020-01-01", "owner": "Leevi"},
            headers=headers,
        )
        terminal = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Päättynyt Oy", "stage": "Asiakas"},
            headers=headers,
        ).json["id"]
        client.post(
            f"/api/ossi/v1/customers/{terminal}/follow-ups",
            json={"title": "Vanha tehtävä", "due_date": "2020-01-01", "owner": "Leevi"},
            headers=headers,
        )
        report = client.get("/api/ossi/v1/reports/overdue-follow-ups", headers=headers)
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json["total"], 1)
        self.assertEqual(report.json["customers"][0]["name"], "Myöhässä Oy")

    def test_ossi_assistant_is_read_only_and_returns_sources(self):
        application = create_app(self.settings)
        client = application.test_client()
        headers = {"X-Company-Brain": "1"}
        created = client.post(
            "/api/ossi/v1/customers",
            json={"name": "Assistant Oy"},
            headers=headers,
        )
        customer_id = created.json["id"]
        client.patch(
            f"/api/ossi/v1/customers/{customer_id}",
            json={"stage": "Työstettävä", "task": "Soita perään"},
            headers=headers,
        )

        response = client.post(
            "/api/ossi/v1/assistant/query",
            json={"question": "Mikä on Assistant Oy:n seuraava tehtävä?"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["intent"], "customer_lookup")
        self.assertIn("Soita perään", response.json["answer"])
        self.assertEqual(response.json["sources"][0]["id"], customer_id)

        viewer = {
            "X-Ossi-User": "viewer-1",
            "X-Ossi-Organization": "panmentis",
            "X-Ossi-Role": "viewer",
            "X-Company-Brain": "1",
        }
        self.assertEqual(
            client.post(
                "/api/ossi/v1/assistant/query",
                json={"question": "Miten myyntiputki jakautuu?"},
                headers=viewer,
            ).status_code,
            403,
        )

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
