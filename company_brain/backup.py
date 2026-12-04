import argparse
import os
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv


def backup_database(database, output):
    source = Path(database).expanduser().resolve(strict=True)
    destination = Path(output).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Backup destination already exists; choose a new path")
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary = tempfile.mkstemp(prefix=".brain-backup-", dir=destination.parent)
    os.close(descriptor)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=10)) as reader:
            tables = {row[0] for row in reader.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"tasks", "events", "artifacts", "usage"}.issubset(tables):
                raise ValueError("Source is not a Company Brain task database")
            with closing(sqlite3.connect(temporary)) as writer:
                reader.backup(writer, pages=256, sleep=0.1)
                writer.execute("PRAGMA journal_mode=DELETE")
                if writer.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Backup integrity check failed")
                if writer.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise ValueError("Backup contains invalid foreign keys")
        with open(temporary, "rb") as backup:
            os.fsync(backup.fileno())
        os.link(temporary, destination)
        directory = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        for path in (temporary, temporary + "-wal", temporary + "-shm"):
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
    return destination


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Create a verified, private SQLite snapshot without stopping workers")
    parser.add_argument("--database", default=os.getenv("BRAIN_DATABASE", "data/company-brain.sqlite3"))
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", help="New snapshot path; existing files are never replaced")
    target.add_argument("--directory", help="Save a uniquely named snapshot in this directory")
    arguments = parser.parse_args()
    output = arguments.output
    if arguments.directory:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output = Path(arguments.directory) / ("brain-" + timestamp + "-" + uuid.uuid4().hex[:8] + ".sqlite3")
    try:
        destination = backup_database(arguments.database, output)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, "Backup failed: " + str(error) + "\n")
    print("Verified backup saved: " + str(destination))


if __name__ == "__main__":
    main()
