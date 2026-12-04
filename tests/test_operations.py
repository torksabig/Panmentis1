import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from company_brain.config import Settings
from company_brain.store import Store


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = Settings(database=str(Path(self.directory.name) / 'brain.sqlite3'))
        self.store = Store(self.settings)
        self.app = create_app(self.settings)
        self.client = self.app.test_client()

    def tearDown(self):
        self.directory.cleanup()

    def test_heartbeat_is_not_task_creation(self):
        self.store.create_task('Draft a note', 'new')
        self.assertEqual(self.store.worker_health()['state'], 'offline')
        self.store.record_worker_heartbeat('worker')
        self.assertEqual(self.client.get('/api/worker-health').json['state'], 'online')
        with self.store.transaction() as connection:
            connection.execute('UPDATE worker_presence SET seen_at=?', (time.time() - 31,))
        self.assertEqual(self.store.worker_health()['state'], 'offline')

    def test_pending_counts_exclude_terminal_and_running(self):
        for status in ('queued', 'retrying', 'running', 'completed', 'failed', 'cancelled', 'limited'):
            task_id = self.store.create_task('Draft a note', status)
            with self.store.transaction() as connection:
                connection.execute('UPDATE tasks SET status=?,lease_until=? WHERE id=?', (status, time.time() - 1, task_id))
        health = self.store.worker_health()
        self.assertEqual(health['pending_tasks'], 2)
        self.assertEqual(health['running_tasks'], 1)
        self.assertEqual(health['expired_leases'], 1)

    def test_attention_missing_snapshot_and_privacy(self):
        self.assertFalse(self.client.get('/api/needs-attention').json['has_snapshot'])
        self.assertEqual(self.client.get('/api/worker-health', headers={'Host': 'evil.example'}).status_code, 403)
        self.assertIn(b'id="attention-list"', self.client.get('/').data)

    def test_attention_uses_checks_and_preserves_stale_error(self):
        state = {'has_snapshot': True, 'stale': True, 'error': 'Refresh failed', 'refreshed_at': 1,
                 'deals': [{'title': 'Missing owner', 'missing': ['Owner'], 'overdue': False},
                           {'title': 'Overdue', 'missing': [], 'overdue': True},
                           {'title': 'Complete', 'missing': [], 'overdue': False}]}
        with patch.object(self.app.extensions['brain_crm'], 'state', return_value=state):
            response = self.client.get('/api/needs-attention').json
        self.assertEqual(response['total'], 2)
        self.assertEqual(response['deals'][0]['title'], 'Overdue')
        self.assertTrue(response['stale'])
        self.assertEqual(response['error'], 'Refresh failed')
        self.assertFalse(response['external_actions_enabled'])
