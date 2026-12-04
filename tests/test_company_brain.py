import json
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

from app import create_app
from company_brain.config import Settings
from company_brain.models import BedrockModel, DemoModel, ModelError
from company_brain.store import ExecutionStopped, LimitReached, Store
from company_brain.tools import calculate
from company_brain.worker import Worker
from company_brain.processes import catalog, demo_document, get_process
from company_brain.tools import allowed_tools, TOOLS


class ScriptedModel(DemoModel):
    def __init__(self, actions, reservation=0, cost=0):
        self.actions = iter(actions)
        self.reservation = reservation
        self.actual = cost
        self.invocations = 0

    def prepare(self, messages, permitted, remaining_seconds):
        return self.reservation, None

    def invoke(self, messages, prepared):
        self.invocations += 1
        return json.dumps(next(self.actions)), self.actual, 10, 10


class CompanyBrainTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(database=str(Path(self.directory.name) / "brain.sqlite3"))
        self.store = Store(self.settings)
        self.client = create_app(self.settings).test_client()
        self.headers = {"X-Company-Brain": "1", "Idempotency-Key": "request-1"}

    def tearDown(self):
        self.directory.cleanup()

    def create(self, key="test"):
        return self.store.create_task("Draft an onboarding guide", key)

    def expire_lease(self, task_id):
        with self.store.transaction() as connection:
            connection.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 1, task_id))

    def test_ui_and_local_access(self):
        dashboard = self.client.get("/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b'id="process-grid"', dashboard.data)
        self.assertIn(b'id="dashboard"', dashboard.data)
        self.assertIn(b'id="pending-list"', dashboard.data)
        self.assertIn(b'id="pending-heading">Pending tasks', dashboard.data)
        self.assertNotIn(b'id="task-list"', dashboard.data)
        self.assertNotIn(b'id="task-count"', dashboard.data)
        self.assertIn(b'Selecting a card does not start work', dashboard.data)
        self.assertEqual(self.client.get("/api/tasks", headers={"Host": "evil.example"}).status_code, 403)
        self.assertEqual(self.client.get("/api/tasks", environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)
        self.assertEqual(self.client.post("/api/tasks", json={"objective": "Write a note"}).status_code, 403)
        self.assertEqual(self.client.post("/api/tasks", headers={**self.headers, "Origin": "https://evil.example"}, json={"objective": "Write a note"}).status_code, 403)

    def test_task_listing_includes_process_and_older_pending_tasks(self):
        pending = self.store.create_task("Draft proposal", "pending-proposal", "proposal")
        with self.store.connection() as connection:
            connection.execute("UPDATE tasks SET created_at=0 WHERE id=?", (pending,))
        for index in range(101):
            task_id = self.store.create_task("Finished task", "finished-" + str(index))
            with self.store.connection() as connection:
                connection.execute("UPDATE tasks SET status='completed' WHERE id=?", (task_id,))
        listing = self.client.get("/api/tasks").json["tasks"]
        proposal = next(task for task in listing if task["id"] == pending)
        self.assertEqual(proposal["process"], {"id": "proposal", "name": "Assessment proposal"})
        self.assertNotIn("policy", proposal)
        self.assertIsNone(next(task for task in listing if task["status"] == "completed")["process"])

    def test_idempotent_submission_and_server_controlled_policy(self):
        first = self.client.post("/api/tasks", headers=self.headers, json={"objective": "Write a note"})
        second = self.client.post("/api/tasks", headers=self.headers, json={"objective": "Write a note"})
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json["id"], second.json["id"])
        self.assertEqual(len(self.store.list_tasks()), 1)
        self.assertEqual(self.client.post("/api/tasks", headers=self.headers, json={"objective": "Another note"}).status_code, 409)
        self.assertEqual(self.client.post("/api/tasks", headers=self.headers, json={"objective": "Note", "budget": 999}).status_code, 400)

    def test_demo_completes_with_persisted_deliverables(self):
        task_id = self.create()
        self.assertTrue(Worker(self.store).run_once())
        task = Store(self.settings).get_task(task_id)
        self.assertEqual(task["status"], "completed")
        self.assertEqual(task["calls"], 2)
        self.assertEqual(task["tools"], 1)
        self.assertEqual(task["charged"], 0)
        self.assertEqual(len(task["artifacts"]), 2)
        artifact_id = task["artifacts"][0]["id"]
        self.assertIn("deterministic", self.client.get("/api/artifacts/" + artifact_id).json["content"])
        self.assertIn("attachment", self.client.get("/api/artifacts/" + artifact_id + "?download=1").headers["Content-Disposition"])

    def test_all_processes_save_versioned_draft_deliverables(self):
        self.assertEqual(len(catalog()), 14)
        for contract in catalog():
            with self.subTest(process=contract["id"]):
                task_id = self.store.create_task("Prepare a draft", contract["id"], contract["id"])
                Worker(self.store).run_once()
                task = Store(self.settings).get_task(task_id)
                self.assertEqual(task["status"], "completed")
                self.assertEqual(task["charged"], 0)
                self.assertEqual(task["policy"]["process"], contract)
                artifact = self.store.artifact(task["artifacts"][0]["id"])
                provenance = json.loads(artifact["provenance"])
                self.assertEqual(provenance["process"], contract)
                self.assertEqual(provenance["release_status"], "draft_requires_review")
                preview = self.client.get("/artifacts/" + artifact["id"] + "/preview")
                self.assertEqual(preview.status_code, 200)
                self.assertIn(b"Demonstration template only", preview.data)

    def test_process_request_validation_and_idempotency(self):
        payload = {"objective": "Draft a proposal", "process_id": "proposal"}
        first = self.client.post("/api/tasks", headers=self.headers, json=payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json["id"], self.client.post("/api/tasks", headers=self.headers, json=payload).json["id"])
        self.assertEqual(self.client.post("/api/tasks", headers=self.headers, json={**payload, "process_id": "report"}).status_code, 409)
        for invalid in ("not-real", {}, 10):
            self.assertEqual(self.client.post("/api/tasks", headers=self.headers, json={**payload, "process_id": invalid}).status_code, 400)
        self.assertEqual(self.client.post("/api/tasks", headers=self.headers, json={**payload, "process": {"rules": []}}).status_code, 400)

    def test_process_cannot_finish_without_structured_document(self):
        task_id = self.store.create_task("Draft proposal", "early-answer", "proposal")
        Worker(self.store, ScriptedModel([{"answer": "Done"}])).run_once()
        task = self.store.get_task(task_id)
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["artifacts"], [])

    def test_process_rejects_missing_sections_and_unapproved_terms(self):
        contract = get_process("proposal")
        for index, content in enumerate(("## Customer problem\nUnknown", demo_document(contract).replace("Price not approved.", "Price is €5000."))):
            task_id = self.store.create_task("Draft proposal", "invalid-" + str(index), "proposal")
            Worker(self.store, ScriptedModel([{"tool": "save_document", "arguments": {"title": "Proposal", "content": content}}])).run_once()
            task = self.store.get_task(task_id)
            self.assertEqual(task["status"], "failed")
            self.assertEqual(task["artifacts"], [])

    def test_process_preview_escapes_model_html(self):
        task_id = self.store.create_task("Draft proposal", "escape", "proposal")
        content = demo_document(get_process("proposal")).replace("Demo template only.", "<script>alert(1)</script>", 1)
        model = ScriptedModel([{"tool": "save_document", "arguments": {"title": "<img src=x onerror=alert(1)>", "content": content}}, {"answer": "Draft saved"}])
        Worker(self.store, model).run_once()
        artifact_id = self.store.get_task(task_id)["artifacts"][0]["id"]
        rendered = self.client.get("/artifacts/" + artifact_id + "/preview").data
        self.assertNotIn(b"<script>alert(1)</script>", rendered)
        self.assertIn(b"&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertIn(b"&lt;img", rendered)

    def test_process_contract_does_not_leak_to_general_tools(self):
        task_id = self.store.create_task("Proposal", "tool-scope", "proposal")
        permitted = allowed_tools(self.store.get_task(task_id)["policy"], self.settings)
        self.assertIn("process_contract", permitted["save_document"])
        self.assertNotIn("process_contract", TOOLS["save_document"])
        with self.assertRaises(ValueError):
            Store(replace(self.settings, allowed_tools=("calculate",))).create_task("Proposal", "no-save", "proposal")

    def test_queued_cancellation_and_terminal_idempotence(self):
        task_id = self.create()
        self.assertTrue(self.store.cancel(task_id))
        self.assertFalse(Worker(self.store).run_once())
        self.store.cancel(task_id)
        task = self.store.get_task(task_id)
        self.assertEqual(task["status"], "cancelled")
        self.assertEqual(sum(event["kind"] == "cancelled" for event in task["events"]), 1)

    def test_inflight_cancellation_fences_tools_and_retains_reservation(self):
        task_id = self.create()
        claimed_id, owner = self.store.claim()
        usage_id = self.store.reserve(task_id, owner, 100, "test-model")
        self.store.cancel(task_id)
        with self.assertRaises(ExecutionStopped):
            self.store.save_response(claimed_id, owner, usage_id, json.dumps({"answer": "No"}), 20, 1, 1)
        self.assertEqual(self.store.get_task(task_id)["charged"], 100)
        self.assertEqual(self.store.get_task(task_id)["artifacts"], [])

    def test_expired_lease_recovery_and_fencing(self):
        task_id = self.create()
        _, old_owner = self.store.claim()
        self.expire_lease(task_id)
        self.assertTrue(Worker(Store(self.settings)).run_once())
        self.assertEqual(self.store.get_task(task_id)["status"], "completed")
        with self.assertRaises(ExecutionStopped):
            self.store.heartbeat(task_id, old_owner)
        self.assertIn("recovered", [event["kind"] for event in self.store.get_task(task_id)["events"]])

    def test_response_checkpoint_replays_without_duplicate_inference(self):
        task_id = self.create()
        _, owner = self.store.claim()
        usage_id = self.store.reserve(task_id, owner, 100, "test-model")
        action = {"tool": "save_document", "arguments": {"title": "Report", "content": "Content"}}
        self.store.save_response(task_id, owner, usage_id, json.dumps(action), 20, 1, 1)
        self.expire_lease(task_id)
        model = ScriptedModel([{"answer": "Done"}])
        Worker(self.store, model).run_once()
        task = self.store.get_task(task_id)
        self.assertEqual(task["status"], "completed")
        self.assertEqual(model.invocations, 1)
        self.assertEqual(task["tools"], 1)
        self.assertEqual(len(task["artifacts"]), 2)
        self.assertEqual(task["charged"], 20)

    def test_tool_checkpoint_recovery_does_not_repeat_saved_artifact(self):
        task_id = self.create()
        _, owner = self.store.claim()
        usage_id = self.store.reserve(task_id, owner, 0, "test")
        action = {"tool": "save_document", "arguments": {"title": "Report", "content": "Content"}}
        self.store.save_response(task_id, owner, usage_id, json.dumps(action), 0, 0, 0)
        Worker(self.store).apply_response(task_id, owner)
        self.expire_lease(task_id)
        Worker(self.store, ScriptedModel([{"answer": "Done"}])).run_once()
        task = self.store.get_task(task_id)
        self.assertEqual(task["tools"], 1)
        self.assertEqual(len(task["artifacts"]), 2)

    def test_task_budget_blocks_before_inference(self):
        task_id = self.create()
        model = ScriptedModel([{"answer": "No"}], reservation=self.settings.task_budget + 1)
        Worker(self.store, model).run_once()
        self.assertEqual(model.invocations, 0)
        self.assertEqual(self.store.get_task(task_id)["status"], "limited")

    def test_daily_budget_reservations_are_shared_across_tasks(self):
        store = Store(replace(self.settings, daily_budget=150))
        first = store.create_task("First", "first")
        _, first_owner = store.claim()
        store.reserve(first, first_owner, 100, "test")
        second = store.create_task("Second", "second")
        _, second_owner = store.claim()
        with self.assertRaises(LimitReached):
            store.reserve(second, second_owner, 100, "test")

    def test_unknown_inference_outcome_keeps_reserved_cost_on_recovery(self):
        task_id = self.create()
        _, owner = self.store.claim()
        self.store.reserve(task_id, owner, 100, "test")
        self.expire_lease(task_id)
        Worker(self.store, ScriptedModel([{"answer": "Done"}])).run_once()
        task = self.store.get_task(task_id)
        self.assertEqual(task["charged"], 100)
        self.assertEqual(task["usage"][0]["status"], "reserved")

    def test_model_and_tool_limits(self):
        store = Store(replace(self.settings, max_calls=1))
        task_id = store.create_task("Write", "one-call")
        Worker(store).run_once()
        self.assertEqual(store.get_task(task_id)["status"], "limited")
        self.assertEqual(store.get_task(task_id)["calls"], 1)
        store = Store(replace(self.settings, max_tools=1))
        task_id = store.create_task("Calculate", "one-tool")
        action = {"tool": "calculate", "arguments": {"expression": "1+2"}}
        Worker(store, ScriptedModel([action, action])).run_once()
        self.assertEqual(store.get_task(task_id)["status"], "limited")
        self.assertEqual(store.get_task(task_id)["tools"], 1)

    def test_deadline_blocks_recovery(self):
        task_id = self.create()
        self.store.claim()
        with self.store.transaction() as connection:
            connection.execute("UPDATE tasks SET deadline=? WHERE id=?", (time.time() - 1, task_id))
        self.assertFalse(Worker(self.store).run_once())
        self.assertEqual(self.store.get_task(task_id)["status"], "limited")

    def test_ungranted_and_malformed_tools_cannot_execute(self):
        for index, action in enumerate([
            {"tool": "send_email", "arguments": {}},
            {"tool": "save_document", "arguments": {"title": "Missing content"}},
            {"tool": "calculate", "arguments": {"expression": "__import__('os').system('id')"}},
        ]):
            task_id = self.create(str(index))
            Worker(self.store, ScriptedModel([action])).run_once()
            self.assertEqual(self.store.get_task(task_id)["status"], "failed")
            self.assertEqual(self.store.get_task(task_id)["artifacts"], [])

    def test_revoked_tool_is_rechecked_after_checkpoint(self):
        task_id = self.create()
        _, owner = self.store.claim()
        usage_id = self.store.reserve(task_id, owner, 0, "test")
        action = {"tool": "save_document", "arguments": {"title": "Report", "content": "No"}}
        self.store.save_response(task_id, owner, usage_id, json.dumps(action), 0, 0, 0)
        self.expire_lease(task_id)
        restricted_store = Store(replace(self.settings, allowed_tools=("calculate",)))
        Worker(restricted_store).run_once()
        self.assertEqual(self.store.get_task(task_id)["status"], "failed")
        self.assertEqual(self.store.get_task(task_id)["artifacts"], [])

    def test_calculator_is_bounded_and_non_executable(self):
        self.assertEqual(calculate("12 * 25 * 12")["value"], 3600)
        for expression in ("2 ** 100000", "open('file')", "1e100", "[1,2]", "True+1"):
            with self.assertRaises(ValueError):
                calculate(expression)

    def test_bedrock_counts_exact_prompt_and_caps_output(self):
        from botocore.exceptions import EndpointConnectionError
        from decimal import Decimal

        model = BedrockModel.__new__(BedrockModel)
        model.settings = replace(self.settings, input_price=Decimal("1"), output_price=Decimal("2"))
        model.name = "configured-model"
        model.client = Mock()
        model.client.count_tokens.return_value = {"inputTokens": 100}
        messages = [{"role": "user", "content": [{"text": "Hello"}]}]
        amount, prepared = model.prepare(messages, {}, 60)
        self.assertEqual(amount, 100 + 2 * self.settings.max_output_tokens)
        self.assertEqual(prepared["inferenceConfig"]["maxTokens"], self.settings.max_output_tokens)
        counted = model.client.count_tokens.call_args.kwargs["input"]["converse"]
        self.assertEqual(counted["messages"], prepared["messages"])
        self.assertEqual(counted["system"], prepared["system"])
        model.client.count_tokens.side_effect = EndpointConnectionError(endpoint_url="https://example.invalid")
        with self.assertRaises(ModelError):
            model.prepare(messages, {}, 60)
        model.client.converse.assert_not_called()


if __name__ == "__main__":
    unittest.main()
