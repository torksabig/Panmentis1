import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from company_brain.backup import backup_database
from company_brain.config import Settings
from company_brain.store import Store
from company_brain.worker import Worker
from app import create_app


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.settings = Settings(database=str(self.root / "live.sqlite3"))
        self.store = Store(self.settings)
        self.output = self.root / "backups" / "snapshot.sqlite3"

    def test_snapshot_includes_wal_and_can_run_queued_tasks(self):
        with self.store.connection() as live:
            task_id = self.store.create_task("Write an operations note", "backup-task")
            self.assertTrue(Path(self.settings.database + "-wal").exists())
            backup_database(self.settings.database, self.output)
            with closing(sqlite3.connect(self.output)) as snapshot:
                self.assertEqual(snapshot.execute("PRAGMA journal_mode").fetchone()[0], "delete")
                self.assertEqual(snapshot.execute("SELECT id FROM tasks").fetchone()[0], task_id)
            self.assertEqual(list(self.output.parent.iterdir()), [self.output])
            self.assertEqual(live.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()[0], "queued")
        restored = Store(Settings(database=str(self.output)))
        self.assertEqual(restored.get_task(task_id)["status"], "queued")
        self.assertTrue(Worker(restored).run_once())
        self.assertEqual(restored.get_task(task_id)["status"], "completed")
        self.assertEqual(self.store.get_task(task_id)["status"], "queued")
        self.assertEqual(os.stat(self.output).st_mode & 0o777, 0o600)
        with sqlite3.connect(self.output) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_existing_destination_and_source_are_not_overwritten(self):
        self.output.parent.mkdir()
        self.output.write_text("Keep this file")
        with self.assertRaises(FileExistsError):
            backup_database(self.settings.database, self.output)
        self.assertEqual(self.output.read_text(), "Keep this file")
        with self.assertRaises(FileExistsError):
            backup_database(self.settings.database, self.settings.database)

    def test_missing_source_is_not_created(self):
        missing = self.root / "missing.sqlite3"
        with self.assertRaises(FileNotFoundError):
            backup_database(missing, self.output)
        self.assertFalse(missing.exists())
        self.assertFalse(self.output.exists())

    def test_unrelated_database_is_rejected_and_temp_file_removed(self):
        unrelated = self.root / "unrelated.sqlite3"
        with sqlite3.connect(unrelated) as connection:
            connection.execute("CREATE TABLE other (value TEXT)")
        with self.assertRaises(ValueError):
            backup_database(unrelated, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.output.parent.iterdir()), [])

    def test_failed_publish_does_not_overwrite_concurrent_destination(self):
        def competing_publish(source, destination):
            Path(destination).write_text("Another backup")
            raise FileExistsError("Already published")

        with patch("company_brain.backup.os.link", side_effect=competing_publish):
            with self.assertRaises(FileExistsError):
                backup_database(self.settings.database, self.output)
        self.assertEqual(self.output.read_text(), "Another backup")
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_health_is_local_database_only_and_fails_closed(self):
        application = create_app(self.settings)
        client = application.test_client()
        self.assertEqual(client.get("/health/local").json["scope"], "web_and_local_database")
        self.assertEqual(client.get("/health/local", environ_overrides={"REMOTE_ADDR": "192.0.2.1"}).status_code, 403)
        with patch.object(application.extensions["brain_store"], "connection", side_effect=sqlite3.OperationalError("unavailable")):
            with self.assertLogs(application.logger, level="ERROR"):
                self.assertEqual(client.get("/health/local").status_code, 503)
