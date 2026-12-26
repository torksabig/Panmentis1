import sqlite3
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from flask import Flask, g
from ossi_work import register_work


class Repository:
    def list_team_members(self, org):
        return [{
            "user_id": "user1",
            "display_name": "Test User",
            "active": True,
            "role": "admin"
        }]


class WorkTests(unittest.TestCase):

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)

        @contextmanager
        def transaction():
            with self.db:
                yield self.db

        self.transaction = transaction
        self.identity = SimpleNamespace(
            organization_id="test-org",
            user_id="user1",
            role="admin"
        )

        app = Flask(__name__)
        app.testing = True

        @app.before_request
        def authenticate():
            g.ossi_identity = self.identity

        register_work(
            app, Repository(), transaction, False
        )

        self.client = app.test_client()
        self.url = "/api/ossi/v1/work"
        self.payload = {
            "title": "Lifecycle test",
            "owner_id": "user1",
            "due_date": "2027-01-15",
            "priority": "urgent"
        }

        response = self.client.post(
            self.url, json=self.payload
        )
        self.assertEqual(response.status_code, 201)
        self.id = response.json["id"]
        self.task = f"{self.url}/{self.id}"

    def test_creation_replay(self):
        # Post with valid UUID
        response = self.client.post(self.url, json=dict(self.payload, request_id='123e4567-e89b-12d3-a456-426614174000'))
        self.assertEqual(response.status_code, 201)
        response_data = response.json
        task_id = response_data['id']

        # Replay same payload, expect 200 with same id
        response = self.client.post(self.url, json=dict(self.payload, request_id='123e4567-e89b-12d3-a456-426614174000'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['id'], task_id)

        # Change due_date, expect 409
        response = self.client.post(self.url, json=dict(self.payload, request_id='123e4567-e89b-12d3-a456-426614174000', due_date='2030-02-03'))
        self.assertEqual(response.status_code, 409)

        # Check history count
        cursor = self.db.cursor()
        cursor.execute("SELECT COUNT(*) FROM ossi_work_history WHERE task_id=?", (task_id,))
        count = cursor.fetchone()[0]
        self.assertEqual(count, 1)

        # Switch user_id to user2, same payload, expect 201 with different id
        self.identity.user_id = 'user2'
        response = self.client.post(self.url, json=dict(self.payload, request_id='123e4567-e89b-12d3-a456-426614174000'))
        self.assertEqual(response.status_code, 201)
        new_task_id = response.json['id']
        self.assertNotEqual(new_task_id, task_id)

        # Switch organization_id, expect different id again
        self.identity.organization_id = 'another-org'
        response = self.client.post(self.url, json=dict(self.payload, request_id='123e4567-e89b-12d3-a456-426614174000'))
        self.assertEqual(response.status_code, 201)
        another_task_id = response.json['id']
        self.assertNotEqual(another_task_id, new_task_id)

        # Invalid request_id (list), expect 400
        response = self.client.post(self.url, json=dict(self.payload, request_id=['invalid', 'list']))
        self.assertEqual(response.status_code, 400)
    def archive(self, version=1):
        return self.client.post(
            self.task + "/archive",
            json={"version": version}
        )

    def restore(self, version=2):
        return self.client.post(
            self.task + "/restore",
            json={"version": version}
        )

    def test_archive_restore_lifecycle(self):
        self.assertEqual(self.archive().status_code, 200)
        self.assertEqual(
            self.client.get(self.url).json["tasks"], []
        )

        rows = self.client.get(
            self.url + "?include_archived=true"
        ).json["tasks"]

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["archived"], 1)
        self.assertIsNotNone(rows[0]["archived_at"])
        self.assertEqual(rows[0]["priority"], "urgent")

        self.assertEqual(self.restore().status_code, 200)

        row = self.client.get(self.url).json["tasks"][0]
        self.assertEqual(row["archived"], 0)
        self.assertIsNone(row["archived_at"])
        self.assertEqual(row["priority"], "urgent")
        self.assertEqual(row["version"], 3)

    def test_history(self):
        self.assertEqual(self.archive().status_code, 200)
        self.assertEqual(self.restore().status_code, 200)

        rows = self.db.execute(
            "SELECT version, priority, archived "
            "FROM ossi_work_history "
            "WHERE task_id=? ORDER BY version",
            (self.id,)
        ).fetchall()

        self.assertEqual(
            [tuple(r) for r in rows],
            [(1, "urgent", 0),
             (2, "urgent", 1),
             (3, "urgent", 0)]
        )

    def test_stale_versions(self):
        self.assertEqual(self.archive(99).status_code, 409)
        self.assertEqual(self.archive().status_code, 200)
        self.assertEqual(self.restore(1).status_code, 409)

    def test_duplicate_archive(self):
        self.assertEqual(self.archive().status_code, 200)
        self.assertEqual(self.archive(2).status_code, 409)

    def test_restore_active_task(self):
        self.assertEqual(self.restore(1).status_code, 409)

    def test_viewer_permissions(self):
        self.identity.role = "viewer"
        self.assertEqual(self.archive().status_code, 403)
        self.assertEqual(self.restore().status_code, 403)

    def test_tenant_isolation(self):
        self.identity.organization_id = "other-org"
        self.assertEqual(self.archive().status_code, 409)
        self.assertEqual(
            self.client.get(
                self.url + "?include_archived=true"
            ).json["tasks"], []
        )

        self.identity.organization_id = "test-org"
        self.assertEqual(self.archive().status_code, 200)

        self.identity.organization_id = "other-org"
        self.assertEqual(self.restore().status_code, 409)

    def test_malformed_requests(self):
        for action in ("archive", "restore"):
            for payload in ([1], "invalid", {}, {"version": True}):
                response = self.client.post(
                    self.task + "/" + action,
                    json=payload
                )
                self.assertEqual(response.status_code, 400)

    def test_archived_task_cannot_be_edited(self):
        self.assertEqual(self.archive().status_code, 200)
        response = self.client.patch(
            self.task,
            json={
                **self.payload,
                "version": 2,
                "completed": 1
            }
        )
        self.assertEqual(response.status_code, 409)

    def test_repeatable_schema_initialization(self):
        register_work(
            Flask("restart_test"),
            Repository(),
            self.transaction,
            False
        )
        self.assertEqual(
            len(self.client.get(self.url).json["tasks"]), 1
        )


if __name__ == "__main__":
    unittest.main()
