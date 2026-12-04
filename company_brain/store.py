import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone


TERMINAL = ("completed", "failed", "cancelled", "limited")


class ExecutionStopped(Exception):
    pass


class LimitReached(Exception):
    pass


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, objective TEXT NOT NULL,
    status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL,
    started_at REAL, deadline REAL, available_at REAL NOT NULL DEFAULT 0,
    lease_owner TEXT, lease_until REAL, attempts INTEGER NOT NULL DEFAULT 0,
    calls INTEGER NOT NULL DEFAULT 0, tools INTEGER NOT NULL DEFAULT 0,
    charged INTEGER NOT NULL DEFAULT 0, budget INTEGER NOT NULL,
    policy TEXT NOT NULL, checkpoint TEXT NOT NULL, answer TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL REFERENCES tasks(id),
    kind TEXT NOT NULL, message TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
    action_key TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
    provenance TEXT NOT NULL, created_at REAL NOT NULL, UNIQUE(task_id, action_key)
);
CREATE TABLE IF NOT EXISTS tool_results (
    task_id TEXT NOT NULL REFERENCES tasks(id), action_key TEXT NOT NULL,
    tool TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY(task_id, action_key)
);
CREATE TABLE IF NOT EXISTS usage (
    id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), day TEXT NOT NULL,
    model TEXT NOT NULL, reserved INTEGER NOT NULL, charged INTEGER NOT NULL,
    input_tokens INTEGER, output_tokens INTEGER, status TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS tasks_claim ON tasks(status, available_at, created_at);
CREATE INDEX IF NOT EXISTS events_task ON events(task_id, id);
CREATE INDEX IF NOT EXISTS usage_day ON usage(day);
CREATE TABLE IF NOT EXISTS quality_reviews (
    id TEXT PRIMARY KEY, artifact_id TEXT NOT NULL REFERENCES artifacts(id),
    report TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS document_decisions (
    id TEXT PRIMARY KEY, artifact_id TEXT NOT NULL REFERENCES artifacts(id),
    review_id TEXT NOT NULL REFERENCES quality_reviews(id), decision TEXT NOT NULL,
    reviewer TEXT NOT NULL, notes TEXT NOT NULL, artifact_hash TEXT NOT NULL,
    report_hash TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL,
    UNIQUE(review_id, decision)
);
CREATE TABLE IF NOT EXISTS slack_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    channel_id TEXT,
    user_id TEXT,
    message_ts TEXT,
    payload TEXT NOT NULL,
    status TEXT NOT NULL,
    error TEXT,
    received_at REAL NOT NULL,
    processed_at REAL
);
CREATE TABLE IF NOT EXISTS slack_actions (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE REFERENCES slack_events(event_id),
    channel_id TEXT NOT NULL,
    message_ts TEXT,
    source_url TEXT,
    action TEXT NOT NULL,
    owner TEXT,
    due_date TEXT,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS slack_actions_status ON slack_actions(status, due_date);
"""


class Store:
    def __init__(self, settings):
        self.settings = settings
        settings.initialize_directory()
        with self.connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.settings.database, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self):
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def event(self, connection, task_id, kind, message):
        connection.execute(
            "INSERT INTO events(task_id,kind,message,created_at) VALUES(?,?,?,?)",
            (task_id, kind, message, time.time()),
        )

    def record_worker_heartbeat(self, worker_id):
        now = time.time()
        with self.transaction() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS worker_presence (id TEXT PRIMARY KEY, seen_at REAL NOT NULL)")
            connection.execute("INSERT OR REPLACE INTO worker_presence VALUES (?, ?)", (worker_id, now))
            connection.execute("DELETE FROM worker_presence WHERE seen_at < ?", (now - 86400,))

    def worker_health(self):
        now = time.time()
        with self.connection() as connection:
            exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name='worker_presence'").fetchone()
            last_seen = connection.execute("SELECT MAX(seen_at) FROM worker_presence").fetchone()[0] if exists else None
            counts = dict(connection.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status").fetchall())
            expired = connection.execute("SELECT COUNT(*) FROM tasks WHERE status='running' AND lease_until <= ?", (now,)).fetchone()[0]
        age = max(0, now - last_seen) if last_seen is not None else None
        return {"state": "online" if age is not None and age < 30 else "offline",
                "last_seen_at": last_seen, "heartbeat_age_seconds": age, "stale_after_seconds": 30,
                "pending_tasks": counts.get("queued", 0) + counts.get("retrying", 0),
                "running_tasks": counts.get("running", 0), "expired_leases": expired,
                "external_actions_enabled": False}

    def create_task(self, objective, request_key, process_id=None):
        from company_brain.processes import get_process

        contract = get_process(process_id)
        with self.transaction() as connection:
            existing = connection.execute("SELECT * FROM tasks WHERE request_key=?", (request_key,)).fetchone()
            if existing:
                if existing["objective"] != objective:
                    raise ValueError("Request key already belongs to a different objective")
                existing_contract = json.loads(existing["policy"]).get("process")
                if (existing_contract or {}).get("id") != process_id:
                    raise ValueError("Request key already belongs to a different process")
                return existing["id"]
            task_id = str(uuid.uuid4())
            now = time.time()
            policy = {
                "allowed_tools": list(self.settings.allowed_tools),
                "max_calls": self.settings.max_calls, "max_tools": self.settings.max_tools,
                "max_seconds": self.settings.max_seconds, "mode": self.settings.mode,
                "model_id": self.settings.model_id,
            }
            checkpoint = {"messages": [{"role": "user", "content": [{"text": objective}]}]}
            if contract:
                if "save_document" not in self.settings.allowed_tools:
                    raise ValueError("Process tasks require the authorized save_document tool")
                policy["process"] = contract
                if process_id == "proposal":
                    from company_brain.quality import load_standard

                    policy["quality_standard"] = load_standard()
            connection.execute(
                "INSERT INTO tasks(id,request_key,objective,status,created_at,updated_at,budget,policy,checkpoint) "
                "VALUES(?,?,?,'queued',?,?,?,?,?)",
                (task_id, request_key, objective, now, now, self.settings.task_budget,
                 json.dumps(policy), json.dumps(checkpoint)),
            )
            self.event(connection, task_id, "queued", "Task queued for a separate durable worker")
            if contract:
                self.event(connection, task_id, "template", contract["name"] + " · template " + contract["version"] + " frozen for this run; human review required")
            return task_id

    def get_task(self, task_id):
        with self.connection() as connection:
            row = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not row:
                return None
            task = dict(row)
            task["policy"] = json.loads(task["policy"])
            task.pop("checkpoint")
            task.pop("lease_owner")
            task.pop("request_key")
            task["events"] = [dict(row) for row in connection.execute(
                "SELECT * FROM events WHERE task_id=? ORDER BY id", (task_id,))]
            task["artifacts"] = [dict(row) for row in connection.execute(
                "SELECT id,title,provenance,created_at FROM artifacts WHERE task_id=? ORDER BY created_at", (task_id,))]
            task["usage"] = [dict(row) for row in connection.execute(
                "SELECT * FROM usage WHERE task_id=? ORDER BY created_at", (task_id,))]
            return task

    def list_tasks(self):
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT id,objective,status,created_at,updated_at,policy FROM tasks "
                "WHERE status IN ('queued','running','retrying') OR id IN "
                "(SELECT id FROM tasks ORDER BY created_at DESC LIMIT 100) ORDER BY created_at DESC")
            tasks = []
            for row in rows:
                task = dict(row)
                contract = json.loads(task.pop("policy")).get("process")
                task["process"] = {"id": contract["id"], "name": contract["name"]} if contract else None
                tasks.append(task)
            return tasks

    def artifact(self, artifact_id):
        with self.connection() as connection:
            row = connection.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            return dict(row) if row else None

    def cancel(self, task_id):
        with self.transaction() as connection:
            task = connection.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task:
                return False
            if task["status"] not in TERMINAL:
                connection.execute(
                    "UPDATE tasks SET status='cancelled',lease_owner=NULL,lease_until=NULL,updated_at=? WHERE id=?",
                    (time.time(), task_id),
                )
                self.event(connection, task_id, "cancelled", "Cancelled; no further tools may execute. An in-flight model call may finish and remain charged.")
            return True

    def claim(self):
        with self.transaction() as connection:
            now = time.time()
            expired = connection.execute(
                "SELECT id FROM tasks WHERE status IN ('running','queued','retrying') AND deadline IS NOT NULL AND deadline<=?", (now,)
            ).fetchall()
            for task in expired:
                connection.execute("UPDATE tasks SET status='limited',error='Wall-clock deadline reached',updated_at=? WHERE id=?", (now, task["id"]))
                self.event(connection, task["id"], "limited", "Wall-clock deadline reached")
            task = connection.execute(
                "SELECT * FROM tasks WHERE (status IN ('queued','retrying') AND available_at<=?) "
                "OR (status='running' AND lease_until<=?) ORDER BY created_at LIMIT 1", (now, now)
            ).fetchone()
            if not task:
                return None
            owner = str(uuid.uuid4())
            policy = json.loads(task["policy"])
            connection.execute(
                "UPDATE tasks SET status='running',lease_owner=?,lease_until=?,attempts=attempts+1,"
                "started_at=COALESCE(started_at,?),deadline=COALESCE(deadline,?),updated_at=? WHERE id=?",
                (owner, now + self.settings.lease_seconds, now, now + policy["max_seconds"], now, task["id"]),
            )
            recovered = task["status"] == "running"
            self.event(connection, task["id"], "recovered" if recovered else "running",
                       "Recovered expired worker lease; resuming checkpoint" if recovered else "Worker claimed task")
            return task["id"], owner

    def active(self, connection, task_id, owner):
        task = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        now = time.time()
        if not task or task["status"] != "running" or task["lease_owner"] != owner or task["lease_until"] <= now:
            raise ExecutionStopped("Task cancelled or worker lease lost")
        if task["deadline"] <= now:
            raise LimitReached("Wall-clock deadline reached")
        return task

    def checkpoint(self, task_id, owner):
        with self.transaction() as connection:
            task = self.active(connection, task_id, owner)
            return dict(task), json.loads(task["checkpoint"])

    def heartbeat(self, task_id, owner):
        with self.transaction() as connection:
            self.active(connection, task_id, owner)
            connection.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() + self.settings.lease_seconds, task_id))

    def reserve(self, task_id, owner, amount, model):
        with self.transaction() as connection:
            task = self.active(connection, task_id, owner)
            policy = json.loads(task["policy"])
            if task["calls"] >= min(policy["max_calls"], self.settings.max_calls):
                raise LimitReached("Model-call limit reached")
            day = datetime.now(timezone.utc).date().isoformat()
            daily = connection.execute("SELECT COALESCE(SUM(charged),0) FROM usage WHERE day=?", (day,)).fetchone()[0]
            if task["charged"] + amount > min(task["budget"], self.settings.task_budget):
                raise LimitReached("Task budget cannot cover the next model call")
            if daily + amount > self.settings.daily_budget:
                raise LimitReached("Daily model budget cannot cover the next model call")
            usage_id = str(uuid.uuid4())
            connection.execute(
                "INSERT INTO usage(id,task_id,day,model,reserved,charged,status,created_at) VALUES(?,?,?,?,?,?,'reserved',?)",
                (usage_id, task_id, day, model, amount, amount, time.time()),
            )
            connection.execute("UPDATE tasks SET charged=charged+?,calls=calls+1,updated_at=? WHERE id=?", (amount, time.time(), task_id))
            self.event(connection, task_id, "model_started", "Budget reserved before model invocation")
            return usage_id

    def save_response(self, task_id, owner, usage_id, response, actual, input_tokens, output_tokens):
        with self.transaction() as connection:
            task = self.active(connection, task_id, owner)
            usage = connection.execute("SELECT * FROM usage WHERE id=? AND task_id=?", (usage_id, task_id)).fetchone()
            if usage["status"] != "reserved":
                raise ExecutionStopped("Response already recorded")
            charged = max(actual, 0)
            checkpoint = json.loads(task["checkpoint"])
            checkpoint["pending_response"] = response
            connection.execute(
                "UPDATE usage SET charged=?,input_tokens=?,output_tokens=?,status='settled' WHERE id=?",
                (charged, input_tokens, output_tokens, usage_id),
            )
            connection.execute("UPDATE tasks SET charged=charged+?,checkpoint=?,updated_at=? WHERE id=?",
                               (charged - usage["charged"], json.dumps(checkpoint), time.time(), task_id))
            self.event(connection, task_id, "model_completed", "Model response and token usage checkpointed")
            if charged > usage["reserved"]:
                connection.execute("UPDATE tasks SET status='limited',error='Provider usage exceeded reservation' WHERE id=?", (task_id,))
                self.event(connection, task_id, "limited", "Provider usage exceeded reservation; execution stopped")

    def add_artifact(self, connection, task_id, key, title, content, provenance):
        artifact_id = str(uuid.uuid4())
        connection.execute(
            "INSERT OR IGNORE INTO artifacts(id,task_id,action_key,title,content,provenance,created_at) VALUES(?,?,?,?,?,?,?)",
            (artifact_id, task_id, key, title, content, json.dumps(provenance), time.time()),
        )
        saved_id = connection.execute("SELECT id FROM artifacts WHERE task_id=? AND action_key=?", (task_id, key)).fetchone()[0]
        policy = json.loads(connection.execute("SELECT policy FROM tasks WHERE id=?", (task_id,)).fetchone()[0])
        if policy.get("quality_standard") and provenance.get("process", {}).get("id") == "proposal":
            existing = connection.execute("SELECT id FROM quality_reviews WHERE artifact_id=?", (saved_id,)).fetchone()
            if not existing:
                artifact = dict(connection.execute("SELECT * FROM artifacts WHERE id=?", (saved_id,)).fetchone())
                self.save_review(connection, artifact, policy)
        return saved_id

    def save_review(self, connection, artifact, policy, manual=None):
        from company_brain.quality import review_document

        report = review_document(artifact, policy["process"], policy["quality_standard"], manual)
        report_id = str(uuid.uuid4())
        connection.execute("INSERT INTO quality_reviews VALUES(?,?,?,?)",
                           (report_id, artifact["id"], json.dumps(report), time.time()))
        self.event(connection, artifact["task_id"], "quality_review", "Proposal review saved: " + report["status"])
        return {"id": report_id, **report}

    def review_artifact(self, artifact_id, manual=None):
        with self.transaction() as connection:
            row = connection.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            if not row:
                raise ValueError("Deliverable not found")
            artifact = dict(row)
            policy = json.loads(connection.execute("SELECT policy FROM tasks WHERE id=?", (artifact["task_id"],)).fetchone()[0])
            if not policy.get("quality_standard") or json.loads(artifact["provenance"]).get("process", {}).get("id") != "proposal":
                raise ValueError("Only proposal drafts created with a frozen quality standard support review; create a new proposal task")
            if manual is not None:
                return self.save_review(connection, artifact, policy, manual)
            saved = connection.execute("SELECT * FROM quality_reviews WHERE artifact_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1", (artifact_id,)).fetchone()
            if not saved:
                return self.save_review(connection, artifact, policy)
            return {"id": saved["id"], **json.loads(saved["report"])}

    def decide_document(self, artifact_id, review_id, decision, reviewer, notes):
        from company_brain.quality import artifact_fingerprint, CHECKER_VERSION, fingerprint, load_standard

        with self.transaction() as connection:
            row = connection.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            review = connection.execute("SELECT * FROM quality_reviews WHERE id=? AND artifact_id=?", (review_id, artifact_id)).fetchone()
            if not row or not review:
                raise ValueError("Deliverable or review not found")
            report = json.loads(review["report"])
            latest = connection.execute("SELECT id FROM quality_reviews WHERE artifact_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1", (artifact_id,)).fetchone()[0]
            status = connection.execute("SELECT status FROM tasks WHERE id=?", (row["task_id"],)).fetchone()[0]
            if latest != review_id or report["artifact_hash"] != artifact_fingerprint(row) or report["standard_hash"] != fingerprint(load_standard()) or report["checker_version"] != CHECKER_VERSION:
                raise ValueError("Review is stale; create a new task/review using current standards")
            if decision == "approve" and connection.execute("SELECT id FROM document_decisions WHERE review_id=? AND decision='request_changes'", (review_id,)).fetchone():
                raise ValueError("Corrections were requested; save a new human review before approval")
            if decision == "approve" and (status != "completed" or report["status"] != "ready_for_human_review" or report["manual_review"].get("reviewer") != reviewer):
                raise ValueError("Approval requires a completed task, resolved blockers, complete human review and the same reviewer")
            existing = connection.execute("SELECT * FROM document_decisions WHERE review_id=? AND decision=?", (review_id, decision)).fetchone()
            if existing:
                if existing["reviewer"] != reviewer or existing["notes"] != notes:
                    raise ValueError("This decision is already recorded with different details")
                return dict(existing)
            now = time.time()
            decision_id = str(uuid.uuid4())
            connection.execute("INSERT INTO document_decisions VALUES(?,?,?,?,?,?,?,?,?,?)",
                               (decision_id, artifact_id, review_id, decision, reviewer, notes,
                                report["artifact_hash"], report["report_hash"], now, now + 86400))
            self.event(connection, row["task_id"], "document_decision", "Document-only decision: " + decision + " by " + reviewer)
            return dict(connection.execute("SELECT * FROM document_decisions WHERE id=?", (decision_id,)).fetchone())

    def document_decisions(self, artifact_id):
        from company_brain.quality import artifact_fingerprint, CHECKER_VERSION, fingerprint, load_standard

        with self.connection() as connection:
            rows = connection.execute("SELECT document_decisions.*, quality_reviews.report FROM document_decisions JOIN quality_reviews ON quality_reviews.id=document_decisions.review_id WHERE document_decisions.artifact_id=? ORDER BY document_decisions.created_at DESC", (artifact_id,)).fetchall()
            artifact = connection.execute("SELECT * FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            latest = connection.execute("SELECT id FROM quality_reviews WHERE artifact_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1", (artifact_id,)).fetchone()
            changes_requested = {row["review_id"] for row in rows if row["decision"] == "request_changes"}
            task = connection.execute("SELECT status FROM tasks WHERE id=?", (artifact["task_id"],)).fetchone() if artifact else None
            decisions = []
            for row in rows:
                entry = dict(row)
                report = json.loads(entry.pop("report"))
                entry["valid"] = bool(artifact and latest and task["status"] == "completed" and entry["decision"] == "approve" and entry["review_id"] not in changes_requested and entry["expires_at"] > time.time() and entry["review_id"] == latest["id"] and entry["artifact_hash"] == artifact_fingerprint(artifact) and report["standard_hash"] == fingerprint(load_standard()) and report["checker_version"] == CHECKER_VERSION)
                decisions.append(entry)
            return decisions

    def finish(self, task_id, owner, status, message, retry=False):
        with self.transaction() as connection:
            task = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task or task["status"] != "running" or task["lease_owner"] != owner or task["lease_until"] <= time.time():
                return
            if retry and task["attempts"] < 3 and task["deadline"] > time.time():
                status = "retrying"
            connection.execute(
                "UPDATE tasks SET status=?,error=?,lease_owner=NULL,lease_until=NULL,available_at=?,updated_at=? WHERE id=?",
                (status, message, time.time() + 2 ** task["attempts"], time.time(), task_id),
            )
            self.event(connection, task_id, status, message)
