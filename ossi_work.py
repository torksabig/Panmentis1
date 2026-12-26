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
                execute(db, f"""
                    ALTER TABLE {table}
                    ADD COLUMN IF NOT EXISTS archived
                    INTEGER NOT NULL DEFAULT 0
                    CHECK (archived IN (0,1))
                """)
                execute(db, f"""
                    ALTER TABLE {table}
                    ADD COLUMN IF NOT EXISTS archived_at
                    DOUBLE PRECISION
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
                if "archived" not in columns:
                    execute(db, f"""
                        ALTER TABLE {table}
                        ADD COLUMN archived
                        INTEGER NOT NULL DEFAULT 0
                        CHECK (archived IN (0,1))
                    """)
                if "archived_at" not in columns:
                    execute(db, f"""
                        ALTER TABLE {table}
                        ADD COLUMN archived_at
                        REAL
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
        include_archived = request.args.get("include_archived", "false").lower() == "true"
        with transaction() as db:
            if include_archived:
                rows = execute(db, "SELECT * FROM ossi_work WHERE organization_id=? ORDER BY due_date,title",
                               (identity.organization_id,)).fetchall()
            else:
                rows = execute(db, "SELECT * FROM ossi_work WHERE organization_id=? AND archived=0 ORDER BY due_date,title",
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
                if "request_id" in body:
                    if not isinstance(body["request_id"], str):
                        return jsonify(error="Invalid request id"), 400
                    try:
                        canonical_uuid = uuid.UUID(body["request_id"]).hex
                    except ValueError:
                        return jsonify(error="Invalid request id"), 400
                    task_id = uuid.uuid5(uuid.NAMESPACE_URL, repr((org, actor, canonical_uuid))).hex

                result = execute(db, "INSERT INTO ossi_work(id,organization_id,title,owner_id,due_date,version,completed,created_by,priority,archived,archived_at) VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
                        (task_id, org, title.strip(), owner, due, version, done, actor, priority, 0, None))
                if result.rowcount == 0:
                    row = execute(db, "SELECT version FROM ossi_work WHERE id=? AND organization_id=? AND created_by=? AND title=? AND owner_id=? AND due_date=? AND priority=?",
                            (task_id, org, actor, title.strip(), owner, due, priority)).fetchone()
                    if row:
                        return jsonify(id=task_id, version=row["version"]), 200
                    return jsonify(error="Conflict"), 409
            else:
                version, done = body.get("version"), body.get("completed")
                if type(version) is not int or type(done) is not int or done not in (0, 1):
                    return jsonify(error="Invalid update"), 400
                result = execute(db, "UPDATE ossi_work SET owner_id=?, due_date=?, completed=?, priority=COALESCE(?,priority), version=version+1 "
                                 "WHERE id=? AND organization_id=? AND version=? AND archived=0",
                                 (owner, due, done, body.get("priority"), task_id, org, version))
                if result.rowcount != 1:
                    return jsonify(error="Refresh tasks"), 409
                version += 1
            execute(db, """
                INSERT INTO ossi_work_history
                (task_id,version,actor,changed_at,owner_id,
                 due_date,completed,priority,archived,archived_at)
                SELECT id,version,?,?,owner_id,due_date,
                       completed,priority,archived,archived_at
                FROM ossi_work
                WHERE id=? AND organization_id=?
            """, (actor, time.time(), task_id, org))
        return jsonify(id=task_id, version=version), 200 if version > 1 else 201

    @app.post("/api/ossi/v1/work/<task_id>/archive")
    def archive_work(task_id):
        who = g.ossi_identity
        org, actor = who.organization_id, who.user_id
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Invalid request"), 400
        if who.role == "viewer":
            return jsonify(error="Forbidden"), 403
        version = body.get("version")
        if type(version) is not int:
            return jsonify(error="Invalid version"), 400
        with transaction() as db:
            now = time.time()
            result = execute(db, "UPDATE ossi_work SET archived=1, archived_at=?, version=version+1 "
                             "WHERE id=? AND organization_id=? AND version=? AND archived=0",
                             (now, task_id, org, version))
            if result.rowcount != 1:
                return jsonify(error="Refresh tasks"), 409
            version += 1
            execute(db, """
                INSERT INTO ossi_work_history
                (task_id,version,actor,changed_at,owner_id,
                 due_date,completed,priority,archived,archived_at)
                SELECT id,version,?,?,owner_id,due_date,
                       completed,priority,1,?
                FROM ossi_work
                WHERE id=? AND organization_id=?
            """, (actor, now, now, task_id, org))
        return jsonify(id=task_id, version=version, archived=1), 200

    @app.post("/api/ossi/v1/work/<task_id>/restore")
    def restore_work(task_id):
        who = g.ossi_identity
        org, actor = who.organization_id, who.user_id
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Invalid request"), 400
        if who.role == "viewer":
            return jsonify(error="Forbidden"), 403
        version = body.get("version")
        if type(version) is not int:
            return jsonify(error="Invalid version"), 400
        with transaction() as db:
            now = time.time()
            result = execute(db, "UPDATE ossi_work SET archived=0, archived_at=NULL, version=version+1 "
                             "WHERE id=? AND organization_id=? AND version=? AND archived=1",
                             (task_id, org, version))
            if result.rowcount != 1:
                return jsonify(error="Refresh tasks"), 409
            version += 1
            execute(db, """
                INSERT INTO ossi_work_history
                (task_id,version,actor,changed_at,owner_id,
                 due_date,completed,priority,archived,archived_at)
                SELECT id,version,?,?,owner_id,due_date,
                       completed,priority,0,NULL
                FROM ossi_work
                WHERE id=? AND organization_id=?
            """, (actor, now, task_id, org))
        return jsonify(id=task_id, version=version, archived=0), 200
