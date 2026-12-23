"""Opt-in PostgreSQL integration coverage for the production Ossi adapter.

Run with OSSI_TEST_POSTGRES_URL pointing to a disposable PostgreSQL database.
Each run uses a unique organization so the test does not alter business data.
"""

import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from app import create_app
from company_brain.config import Settings
from ossi_repository import OssiRepositoryError, PostgresOssiCustomerRepository


POSTGRES_URL = os.getenv("OSSI_TEST_POSTGRES_URL", "").strip()


@unittest.skipUnless(POSTGRES_URL, "Set OSSI_TEST_POSTGRES_URL to run PostgreSQL integration tests")
class PostgresOssiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repository = PostgresOssiCustomerRepository(POSTGRES_URL)

    def test_icp_ratings_and_config(self):
        org = f"test-{uuid.uuid4()}"
        r = self.repository
        cid = r.create_customer({"name":"Synthetic Oy"},org)
        patch = {"expected_updated_at":r.list_customers(org)[0]["updated_at"],"icp_geo":0}
        r.update_customer(cid,patch,org)
        self.assertEqual(r.list_customers(org)[0]["icp_geo"],0)
        with self.assertRaises(OssiRepositoryError):
            r.update_customer(cid,patch,org)
        tid = r.create_follow_up(cid,{"title":"Test","due_date":"2031-01-01","owner":"Leevi"},org)
        r.revise_follow_up(cid,tid,"2031-01-02","Ina",org,"test")
        self.assertEqual(r.list_customers(org)[0]["due_date"],"2031-01-02")
        w = r.get_configuration(org)["icp_weights"]
        r.update_configuration({"expected_weights":w,"icp_weights":dict(w,icp_geo=10,icp_size=25)},org)
        self.assertEqual(r.get_configuration(org)["icp_weights"]["icp_geo"],10)

    def test_follow_up_lifecycle_syncs_next_action_and_activity(self):
        organization_id = f"test-{uuid.uuid4()}"
        customer_id = self.repository.create_customer(
            {"name": f"Postgres follow-up {uuid.uuid4().hex[:8]} Oy"},
            organization_id,
            "integration-test",
        )
        first_id = self.repository.create_follow_up(
            customer_id,
            {"title": "Pilot data review", "due_date": "2031-01-08", "owner": "Leevi"},
            organization_id,
            "integration-test",
        )
        with self.assertRaises(OssiRepositoryError) as invalid_date:
            self.repository.create_follow_up(customer_id, {"title": "Invalid date", "due_date": "2031-W01-2"}, organization_id, "integration-test")
        self.assertEqual(getattr(invalid_date.exception, "status", None), 400)
        self.repository.create_follow_up(
            customer_id,
            {"title": "Pilot kickoff", "due_date": "2031-01-12", "owner": "Leevi"},
            organization_id,
            "integration-test",
        )

        with self.assertRaises(OssiRepositoryError) as cross_tenant:
            self.repository.complete_follow_up(customer_id, first_id, f"other-{organization_id}", "intruder")
        self.assertEqual(getattr(cross_tenant.exception, "status", None), 404)
        customer = next(item for item in self.repository.list_customers(organization_id) if item["id"] == customer_id)
        self.assertEqual(customer["task"], "Pilot data review")
        self.assertEqual(len(customer["tasks"]), 2)

        self.repository.complete_follow_up(customer_id, first_id, organization_id, "integration-test")
        customer = next(item for item in self.repository.list_customers(organization_id) if item["id"] == customer_id)
        self.assertEqual(customer["task"], "Pilot kickoff")
        self.assertEqual(customer["due_date"], "2031-01-12")
        self.assertTrue(any(activity["summary"] == "Tehtävä valmis: Pilot data review" for activity in customer["activities"]))

    def test_customer_contact_booking_import_and_email_lifecycle(self):
        organization_id = f"test-{uuid.uuid4()}"
        password_email = f"{uuid.uuid4().hex}@example.test"
        self.repository.create_team_member(
            {"user_id": "password-user", "display_name": "Password User", "email": password_email, "role": "sales", "password": "postgres-old-password-123"},
            organization_id,
            "integration-test",
        )
        with self.assertRaises(OssiRepositoryError) as bad_password:
            self.repository.change_team_member_password("password-user", "incorrect-password", "postgres-new-password-456", organization_id)
        self.assertEqual(getattr(bad_password.exception, "status", None), 401)
        self.repository.change_team_member_password("password-user", "postgres-old-password-123", "postgres-new-password-456", organization_id)
        self.assertIsNone(self.repository.authenticate_team_member(password_email, "postgres-old-password-123", organization_id))
        self.assertEqual(self.repository.authenticate_team_member(password_email, "postgres-new-password-456", organization_id)["user_id"], "password-user")
        customer_id = self.repository.create_customer(
            {
                "name": f"Postgres workflow {uuid.uuid4().hex[:8]} Oy",
                "call_prompt": "Review the reported new production line.",
                "email": "buyer@example.test",
                "pilot_agreement_status": "Allekirjoitettu",
                "pilot_data_status": "Tarkistettu",
                "pilot_responsibilities": "Customer supplies sample data.",
                "pilot_results": "Cycle time reduced 18 percent.",
                "pilot_feedback": "Continue to evaluation.",
                "pilot_conversion_decision": "Jatka pilottia",
            },
            organization_id,
            "integration-test",
        )
        contact = self.repository.create_contact(
            customer_id,
            {"name": "Aino Buyer", "role": "CFO", "email": "aino@example.test", "phone": "+358 40 123 4567"},
            organization_id,
            "integration-test",
        )
        self.assertEqual(contact["name"], "Aino Buyer")
        customer = next(item for item in self.repository.list_customers(organization_id) if item["id"] == customer_id)
        self.assertEqual(customer["pilot_agreement_status"], "Allekirjoitettu")
        self.assertEqual(customer["pilot_data_status"], "Tarkistettu")
        self.assertEqual(customer["pilot_responsibilities"], "Customer supplies sample data.")
        self.assertEqual(customer["pilot_results"], "Cycle time reduced 18 percent.")
        self.assertEqual(customer["pilot_feedback"], "Continue to evaluation.")
        self.assertEqual(customer["pilot_conversion_decision"], "Jatka pilottia")
        self.assertEqual(customer["call_prompt"], "Review the reported new production line.")
        self.repository.update_customer(customer_id, {"call_prompt": "Updated call prompt."}, organization_id, "integration-test")
        customer = next(item for item in self.repository.list_customers(organization_id) if item["id"] == customer_id)
        self.assertEqual(customer["call_prompt"], "Updated call prompt.")
        self.repository.add_activity(customer_id, {"type": "Puhelu", "summary": "Tarvekartoitus"}, organization_id, "integration-test")
        event = {
            "provider": "test-notetaker",
            "event_id": str(uuid.uuid4()),
            "customer_id": customer_id,
            "summary": "Ostaja pyysi pilotin aloituskuvausta.",
        }
        self.assertFalse(self.repository.ingest_notetaker_event(event, organization_id)["duplicate"])
        self.assertTrue(self.repository.ingest_notetaker_event(event, organization_id)["duplicate"])

        booking = self.repository.book_customer(
            customer_id,
            {"slot": "2031-02-04T10:30", "owner": "Leevi"},
            organization_id,
            "integration-test",
        )
        self.assertEqual(booking["stage"], "Tapaaminen sovittu")
        draft = self.repository.create_email_draft(customer_id, {"subject": "Pilotin aloitus", "body": "Sovitaan pilotin aloitus."}, organization_id, "integration-test")
        approved = self.repository.approve_email_draft(customer_id, draft["id"], organization_id, "manager-user")
        self.assertEqual(approved["status"], "approved")
        sent = self.repository.mark_email_draft_sent(customer_id, draft["id"], organization_id, "integration-test")
        self.assertEqual(sent["status"], "sent")

        imported = self.repository.import_customers(
            [{"name": f"Imported Postgres {uuid.uuid4().hex[:8]} Oy", "contacts": [{"name": "Mika Import"}], "call_prompt": "Review the company context first.", "next_action": "Schedule demo", "next_follow_up": "2031-02-11", "pilot_agreement_status": "Ehdotus", "pilot_feedback": "Review after kickoff."}],
            organization_id,
            "integration-test",
        )
        self.assertEqual(len(imported), 1)
        imported_customer = next(item for item in self.repository.list_customers(organization_id) if item["id"] == imported[0])
        self.assertEqual(imported_customer["tasks"][0]["title"], "Schedule demo")
        self.assertEqual(imported_customer["tasks"][0]["due_date"], "2031-02-11")
        self.assertEqual(imported_customer["call_prompt"], "Review the company context first.")
        self.assertEqual(imported_customer["pilot_agreement_status"], "Ehdotus")
        self.assertEqual(imported_customer["pilot_feedback"], "Review after kickoff.")

    def test_flask_api_uses_postgres_for_authenticated_sales_workflow(self):
        organization_id = f"test-{uuid.uuid4()}"
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(database=str(Path(directory) / "brain.sqlite3"))
            environment = {
                "OSSI_AUTH_MODE": "password",
                "OSSI_SESSION_SECRET": "test-postgres-session-secret-is-long-enough-123456",
                "OSSI_ORGANIZATION_ID": organization_id,
                "OSSI_BOOTSTRAP_ADMIN_EMAIL": f"admin-{uuid.uuid4().hex[:8]}@example.test",
                "OSSI_BOOTSTRAP_ADMIN_PASSWORD": "integration-password-long-enough",
                "OSSI_BOOTSTRAP_ADMIN_NAME": "Postgres Integration Admin",
                "OSSI_DATABASE_URL": POSTGRES_URL,
                "OSSI_SEED_DEMO_DATA": "false",
            }
            with patch.dict(os.environ, environment):
                application = create_app(settings)
                self.assertIsInstance(application.extensions["ossi_customer_repository"], PostgresOssiCustomerRepository)
                client = application.test_client()
                headers = {"X-Company-Brain": "1"}
                login = client.post(
                    "/api/ossi/v1/auth/login",
                    json={"email": environment["OSSI_BOOTSTRAP_ADMIN_EMAIL"], "password": environment["OSSI_BOOTSTRAP_ADMIN_PASSWORD"]},
                    headers=headers,
                )
                self.assertEqual(login.status_code, 200)
                created = client.post("/api/ossi/v1/customers", json={"name": f"API PostgreSQL {uuid.uuid4().hex[:8]} Oy"}, headers=headers)
                self.assertEqual(created.status_code, 201)
                customer_id = created.json["id"]
                task = client.post(
                    f"/api/ossi/v1/customers/{customer_id}/follow-ups",
                    json={"title": "Book pilot review", "due_date": "2031-04-04", "owner": "Leevi"},
                    headers=headers,
                )
                self.assertEqual(task.status_code, 201)
                completed = client.post(
                    f"/api/ossi/v1/customers/{customer_id}/follow-ups/{task.json['id']}/complete",
                    headers=headers,
                )
                self.assertEqual(completed.status_code, 200)


if __name__ == "__main__":
    unittest.main()
