"""Organization-wide work. Customer tasks remain in the CRM follow-up store."""
import time
import uuid
from datetime import date
from pathlib import Path

from flask import g, jsonify, request


def register_work(app, repository, transaction, postgres):
    def execute(db, sql, args=()):
        return db.execute(sql.replace("?", "%s") if postgres else sql, args)

    schema = Path(__file__).parent / "migrations/ossi/017_workspace_tasks.sql"
    with transaction() as db:
        for statement in schema.read_text().split(";"):
            if statement.strip():
                execute(db, statement)

    with transaction() as db:
        for table in ("ossi_work", "ossi_work_history"):
            if postgres:
                execute(db, f"""
                    ALTER TABLE {table}
                    ADD COLUMN IF NOT EXISTS priority
                    TEXT NOT NULL DEFAULT 'normal'
                    CHECK (priority IN ('low','normal','high','urgent'))
                """)
            else:
                columns = {
                    row[1] for row in
                    execute(db, f"PRAGMA table_info({table})").fetchall()
                }
                if "priority" not in columns:
                    execute(db, f"""
                        ALTER TABLE {table}
                        ADD COLUMN priority
                        TEXT NOT NULL DEFAULT 'normal'
                        CHECK (priority IN ('low','normal','high','urgent'))
                    """)

    def roster(identity):
        people = {m["user_id"]: m["display_name"] for m in
                  repository.list_team_members(identity.organization_id) if m["active"] and m["role"] != "viewer"}
        if identity.role != "viewer":
            people.setdefault(identity.user_id, identity.user_id)
        return people

    @app.get("/api/ossi/v1/work")
    def list_work():
        identity = g.ossi_identity
        with transaction() as db:
            rows = execute(db, "SELECT * FROM ossi_work WHERE organization_id=? ORDER BY due_date,title",
                           (identity.organization_id,)).fetchall()
        return jsonify(tasks=[dict(row) for row in rows], people=roster(identity), me=identity.user_id)

    @app.post("/api/ossi/v1/work")
    @app.patch("/api/ossi/v1/work/<task_id>")
    def save_work(task_id=None):
        who = g.ossi_identity
        org, actor = who.organization_id, who.user_id
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Invalid input"), 400
        if who.role == "viewer":
            return jsonify(error="Forbidden"), 403

        priority = body.get("priority", "normal")
        if "priority" in body and (
            not isinstance(priority, str)
            or priority not in ("low", "normal", "high", "urgent")
        ):
            return jsonify(error="Invalid priority"), 400

        owner, due = body.get("owner_id"), body.get("due_date")
        if not isinstance(owner, str) or owner not in roster(who):
            return jsonify(error="Invalid assignee"), 400
        try:
            if date.fromisoformat(due).isoformat() != due:
                raise ValueError
        except (ValueError, TypeError):
            return jsonify(error="Invalid date"), 400
        with transaction() as db:
            if task_id is None:
                title = body.get("title")
                if not isinstance(title, str) or not 1 <= len(title.strip()) <= 240:
                    return jsonify(error="Invalid title"), 400
                task_id, version, done = uuid.uuid4().hex, 1, 0
                execute(db, "INSERT INTO ossi_work(id,organization_id,title,owner_id,due_date,version,completed,created_by,priority) VALUES(?,?,?,?,?,?,?,?,?)",
                        (task_id, org, title.strip(), owner, due, version, done, actor, priority))
            else:
                version, done = body.get("version"), body.get("completed")
                if type(version) is not int or type(done) is not int or done not in (0, 1):
                    return jsonify(error="Invalid update"), 400
                result = execute(db, "UPDATE ossi_work SET owner_id=?, due_date=?, completed=?, priority=COALESCE(?,priority), version=version+1 "
                                 "WHERE id=? AND organization_id=? AND version=?",
                                 (owner, due, done, body.get("priority"), task_id, org, version))
                if result.rowcount != 1:
                    return jsonify(error="Refresh tasks"), 409
                version += 1
            execute(db, """
                INSERT INTO ossi_work_history
                (task_id,version,actor,changed_at,owner_id,
                 due_date,completed,priority)
                SELECT id,version,?,?,owner_id,due_date,
                       completed,priority
                FROM ossi_work
                WHERE id=? AND organization_id=?
            """, (actor, time.time(), task_id, org))
        return jsonify(id=task_id, version=version), 200 if version > 1 else 201
