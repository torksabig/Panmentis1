"""Process queued Slack actions through the Kimi MCP brain."""

import logging
import os
import time

from company_brain.config import Settings
from company_brain.kimi_client import reason_about_action
from company_brain.slack_bridge import _reply
from company_brain.store import Store


def process_one(store):
    with store.transaction() as connection:
        row = connection.execute(
            "SELECT * FROM slack_actions WHERE status='queued' ORDER BY created_at LIMIT 1"
        ).fetchone()
        if not row:
            return False
        connection.execute(
            "UPDATE slack_actions SET status='running', attempts=attempts+1, updated_at=? WHERE id=?",
            (time.time(), row["id"]),
        )
    try:
        result = reason_about_action(row["action"], row["owner"], row["due_date"], row["source_url"], row["channel_id"])
        with store.transaction() as connection:
            connection.execute(
                "UPDATE slack_actions SET status='completed', last_error=?, updated_at=? WHERE id=?",
                (result[:60000], time.time(), row["id"]),
            )
        _reply(row["channel_id"], row["message_ts"], result[:5000] + "\n\n_Human review is required before any external action._")
    except Exception as error:
        logging.exception("Kimi Slack action failed: %s", row["id"])
        with store.transaction() as connection:
            connection.execute(
                "UPDATE slack_actions SET status='failed', last_error=?, updated_at=? WHERE id=?",
                (str(error)[:600], time.time(), row["id"]),
            )
    return True


def main():
    logging.basicConfig(level=logging.INFO)
    store = Store(Settings.from_env())
    while True:
        if not process_one(store):
            time.sleep(float(os.getenv("SLACK_WORKER_POLL_SECONDS", "1")))


if __name__ == "__main__":
    main()
