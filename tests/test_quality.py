import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from company_brain.config import Settings
from company_brain.processes import get_process
from company_brain.quality import artifact_fingerprint, load_standard, review_document
from company_brain.store import Store
from company_brain.worker import Worker


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(database=str(Path(self.directory.name) / "brain.sqlite3"))
        self.app = create_app(self.settings)
        self.store = self.app.extensions["brain_store"]
        self.client = self.app.test_client()
        self.headers = {"X-Company-Brain": "1"}
        self.contract = get_process("proposal")
        self.task_id = self.store.create_task("Prepare a scope brief", "quality-test", "proposal")
        bodies = {heading: "A bounded assessment using authorized historical exports; conditions require agreement." for heading in self.contract["sections"]}
        bodies["Customer problem"] = "Customer: Example Owner\nBuilding or bounded question: Building A\nInternal reviewer: Reviewer\nAssess energy data quality before agreeing further work."
        bodies["Commercial terms"] = self.contract["fixed_sections"]["Commercial terms"]
        self.content = "\n\n".join("## " + heading + "\n\n" + bodies[heading] for heading in self.contract["sections"])
        with self.store.transaction() as connection:
            self.artifact_id = self.store.add_artifact(connection, self.task_id, "draft", "Scope brief", self.content,
                                                      {"process": self.contract, "mode": "bedrock", "verified": False})
            connection.execute("UPDATE tasks SET status='completed' WHERE id=?", (self.task_id,))
        self.path = "/api/artifacts/" + self.artifact_id
        self.manual = {"reviewer": "Reviewer", "notes": "assessment-scope: opening paragraphs and exclusions inspected; customer input reviewed locally; branded layout inspected.",
                       "evidence": True, "layout": True, "unpriced_scope": True}

    def tearDown(self):
        self.directory.cleanup()

    def report(self, content):
        artifact = self.store.artifact(self.artifact_id)
        artifact["content"] = content
        return review_document(artifact, self.contract, load_standard(), self.manual)

    def complete_review(self):
        response = self.client.post(self.path + "/review", headers=self.headers, json=self.manual)
        self.assertEqual(response.status_code, 200)
        return response.json["review"]

    def decide(self, review, decision="approve", reviewer="Reviewer"):
        return self.client.post(self.path + "/decision", headers=self.headers,
                                json={"review_id": review["id"], "decision": decision, "reviewer": reviewer, "notes": "Reviewed exact scope brief."})

    def test_frozen_standard_and_initial_review_survive_restart(self):
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["policy"]["quality_standard"], load_standard())
        first = self.store.review_artifact(self.artifact_id)
        second = Store(self.settings).review_artifact(self.artifact_id)
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "incomplete")
        self.assertEqual(first["artifact_hash"], artifact_fingerprint(self.store.artifact(self.artifact_id)))

    def test_ready_requires_manual_evidence_layout_and_scope_type(self):
        self.assertEqual(self.complete_review()["status"], "ready_for_human_review")
        incomplete = {**self.manual, "layout": False}
        response = self.client.post(self.path + "/review", headers=self.headers, json=incomplete)
        self.assertEqual(response.json["review"]["status"], "incomplete")
        self.assertEqual(self.decide(response.json["review"]).status_code, 409)

    def test_risk_claims_and_internal_costs_block(self):
        for text in ("Pilots are underway.", "Qorina saves 20%.", "Qorina beats MPC.", "We provide autonomous control.", "Internal labour cost €4,800.", "Price EUR 500."):
            with self.subTest(text=text):
                report = self.report(self.content + "\n" + text)
                self.assertEqual(report["status"], "blocked")
                self.assertTrue(any(item["severity"] == "blocker" for item in report["findings"]))

    def test_unknown_identity_and_template_errors_block(self):
        for content in (self.content.replace("Example Owner", "Unknown"), self.content.replace("Customer: Example Owner", "Customer:"), self.content.replace("Customer:", "Account:"), self.content.replace("## Scope and exclusions", "## Scope")):
            self.assertEqual(self.report(content)["status"], "blocked")

    def test_demo_cannot_be_approved(self):
        task_id = self.store.create_task("Prepare demo", "demo-quality", "proposal")
        Worker(self.store).run_once()
        artifact = self.store.get_task(task_id)["artifacts"][0]
        report = self.store.review_artifact(artifact["id"], self.manual)
        self.assertEqual(report["status"], "blocked")

    def test_approval_is_durable_document_only_and_idempotent(self):
        review = self.complete_review()
        first = self.decide(review)
        second = self.decide(review)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json["decision"]["id"], second.json["decision"]["id"])
        self.assertFalse(first.json["external_actions_enabled"])
        decisions = Store(self.settings).document_decisions(self.artifact_id)
        self.assertEqual(len(decisions), 1)
        self.assertTrue(decisions[0]["valid"])
        self.assertEqual(self.decide(review, reviewer="Another reviewer").status_code, 409)

    def test_new_review_invalidates_old_approval(self):
        review = self.complete_review()
        self.decide(review)
        self.complete_review()
        self.assertFalse(self.store.document_decisions(self.artifact_id)[0]["valid"])
        self.assertEqual(self.decide(review).status_code, 409)

    def test_requested_changes_revoke_approval(self):
        review = self.complete_review()
        self.decide(review)
        self.assertEqual(self.decide(review, "request_changes").status_code, 200)
        self.assertFalse(any(item["valid"] for item in self.store.document_decisions(self.artifact_id)))
        self.assertEqual(self.decide(review).status_code, 409)

    def test_artifact_title_change_invalidates_approval(self):
        review = self.complete_review()
        self.decide(review)
        with self.store.connection() as connection:
            connection.execute("UPDATE artifacts SET title='Changed scope' WHERE id=?", (self.artifact_id,))
        self.assertFalse(self.store.document_decisions(self.artifact_id)[0]["valid"])
        self.assertEqual(self.decide(review).status_code, 409)

    def test_standard_change_invalidates_approval(self):
        review = self.complete_review()
        self.decide(review)
        changed = {**load_standard(), "version": "2.0"}
        with patch("company_brain.quality.load_standard", return_value=changed):
            self.assertEqual(self.decide(review).status_code, 409)
            self.assertFalse(self.store.document_decisions(self.artifact_id)[0]["valid"])

    def test_expired_and_cancelled_approvals_are_not_active(self):
        review = self.complete_review()
        self.decide(review)
        with self.store.connection() as connection:
            connection.execute("UPDATE document_decisions SET expires_at=?", (time.time() - 1,))
        self.assertFalse(self.store.document_decisions(self.artifact_id)[0]["valid"])
        with self.store.connection() as connection:
            connection.execute("UPDATE tasks SET status='cancelled' WHERE id=?", (self.task_id,))
        self.assertEqual(self.decide(review).status_code, 409)

    def test_local_guard_payload_validation_and_escaped_preview(self):
        self.assertEqual(self.client.post(self.path + "/review", json=self.manual).status_code, 403)
        self.assertEqual(self.client.post(self.path + "/review", headers=self.headers, json={**self.manual, "status": "ready_for_human_review"}).status_code, 400)
        self.assertEqual(self.client.post(self.path + "/review", headers=self.headers, json={**self.manual, "layout": "true"}).status_code, 400)
        with self.store.connection() as connection:
            connection.execute("UPDATE artifacts SET title='<script>alert(1)</script>' WHERE id=?", (self.artifact_id,))
        page = self.client.get("/artifacts/" + self.artifact_id + "/review")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b"<script>alert(1)</script>", page.data)
        self.assertIn(b"&lt;script&gt;", page.data)

    def test_legacy_and_nonproposal_artifacts_are_not_implicitly_upgraded(self):
        task_id = self.store.create_task("General note", "general")
        with self.store.transaction() as connection:
            artifact_id = self.store.add_artifact(connection, task_id, "general", "Note", "Text", {})
        response = self.client.get("/api/artifacts/" + artifact_id + "/review")
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
