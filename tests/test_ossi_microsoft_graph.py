import json
import unittest

from ossi_microsoft_graph import GraphConfiguration, MicrosoftGraphClient, OssiIntegrationError


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class FakeOpener:
    def __init__(self):
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append((request, timeout))
        if "login.microsoftonline.com" in request.full_url:
            return FakeResponse(json.dumps({"access_token": "test-token", "expires_in": 3600}).encode())
        if request.full_url.endswith("/calendar/events"):
            return FakeResponse(json.dumps({"id": "event-1", "onlineMeeting": {"joinUrl": "https://teams.test/join"}}).encode())
        return FakeResponse(b"")


class MicrosoftGraphTests(unittest.TestCase):
    def test_unconfigured_client_fails_without_network(self):
        opener = FakeOpener()
        client = MicrosoftGraphClient(GraphConfiguration("", "", "", ""), opener)
        with self.assertRaises(OssiIntegrationError):
            client.send_email({"to_email": "person@example.test", "subject": "Hello", "body": "Body"})
        self.assertEqual(opener.requests, [])

    def test_explicit_email_and_teams_calls_use_backend_token(self):
        opener = FakeOpener()
        client = MicrosoftGraphClient(
            GraphConfiguration("tenant", "client", "secret", "sales@panmentis.com"),
            opener,
        )
        delivery = client.send_email({"to_email": "person@example.test", "subject": "Hello", "body": "Body"})
        event = client.create_teams_event(
            {"name": "Example Oy", "contact": "Laura", "email": "person@example.test"},
            "2026-12-22T09:00",
        )
        self.assertEqual(delivery, {"provider": "microsoft-graph", "status": "sent"})
        self.assertEqual(event["event_id"], "event-1")
        self.assertEqual(event["join_url"], "https://teams.test/join")
        self.assertEqual(len(opener.requests), 3)
        graph_request = opener.requests[1][0]
        self.assertEqual(graph_request.get_method(), "POST")
        self.assertNotIn("secret", graph_request.headers.get("Authorization", ""))
        self.assertIn("Bearer test-token", graph_request.headers.get("Authorization", ""))


if __name__ == "__main__":
    unittest.main()
