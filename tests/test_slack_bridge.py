import hashlib
import hmac
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from company_brain.config import Settings
from company_brain.slack_bridge import create_slack_app


class SlackBridgeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(database=str(Path(self.directory.name) / "brain.sqlite3"))
        self.app = create_slack_app(self.settings)
        self.client = self.app.test_client()
        self.secret = "test-secret"
        self.now = int(time.time())

    def tearDown(self):
        self.directory.cleanup()

    def post(self, payload, event_id="Ev1"):
        body = json.dumps(payload, separators=(",", ":"))
        signature = "v0=" + hmac.new(self.secret.encode(), f"v0:{self.now}:{body}".encode(), hashlib.sha256).hexdigest()
        return self.client.post("/slack/events", data=body, content_type="application/json",
                                headers={"X-Slack-Request-Timestamp": str(self.now), "X-Slack-Signature": signature})

    @patch.dict("os.environ", {"SLACK_SIGNING_SECRET": "test-secret", "SLACK_ALLOWED_CHANNEL_IDS": "C1"}, clear=False)
    def test_url_verification_and_signature(self):
        response = self.post({"type": "url_verification", "challenge": "abc"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["challenge"], "abc")
        self.assertEqual(self.client.post("/slack/events", data="{}", content_type="application/json").status_code, 401)

    @patch.dict("os.environ", {"SLACK_SIGNING_SECRET": "test-secret", "SLACK_ALLOWED_CHANNEL_IDS": "C1"}, clear=False)
    def test_action_is_recorded_once(self):
        payload = {"type": "event_callback", "team_id": "T1", "event_id": "Ev1",
                   "event": {"type": "app_mention", "channel": "C1", "user": "U1", "ts": "1.2",
                              "text": "Please help\naction: prepare follow-up\nowner: Vincent\ndue: 2026-12-04"}}
        first = self.post(payload)
        second = self.post(payload)
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.json["action_recorded"])
        self.assertTrue(second.json["duplicate"])
        import sqlite3
        connection = sqlite3.connect(self.settings.database)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM slack_actions").fetchone()[0], 1)
        self.assertEqual(connection.execute("SELECT owner FROM slack_actions").fetchone()[0], "Vincent")
        connection.close()

    @patch.dict("os.environ", {"SLACK_SIGNING_SECRET": "test-secret", "SLACK_ALLOWED_CHANNEL_IDS": "C1"}, clear=False)
    def test_unstructured_mention_is_recorded_for_kimi(self):
        payload = {"type": "event_callback", "team_id": "T1", "event_id": "Ev3",
                   "event": {"type": "app_mention", "channel": "C1", "user": "U1", "ts": "1.3",
                              "text": "<@U0BOT> what should we follow up on this week?"}}
        response = self.post(payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["action_recorded"])
        import sqlite3
        connection = sqlite3.connect(self.settings.database)
        self.assertEqual(connection.execute("SELECT action FROM slack_actions").fetchone()[0], "what should we follow up on this week?")
        connection.close()

    @patch.dict("os.environ", {"SLACK_SIGNING_SECRET": "test-secret", "SLACK_ALLOWED_CHANNEL_IDS": "C1"}, clear=False)
    def test_disallowed_channel_is_ignored(self):
        payload = {"type": "event_callback", "team_id": "T1", "event_id": "Ev2",
                   "event": {"type": "app_mention", "channel": "C2", "text": "action: no-op"}}
        response = self.post(payload)
        self.assertEqual(response.json["ignored"], "channel_not_allowed")

