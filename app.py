import os
import json
import sqlite3
import hashlib
import hmac
import time
from zoneinfo import ZoneInfo
from datetime import date, datetime, timedelta
from urllib.parse import quote, urlencode

from dotenv import load_dotenv
from flask import Flask, g, jsonify, render_template, request, send_from_directory, session

from company_brain.config import Settings
from company_brain.store import Store
from company_brain.processes import catalog, document_sections, get_process
from company_brain.crm import CRM
from code_search import CodeSearchError, search_code
from ossi_repository import OssiRepositoryError, PostgresOssiCustomerRepository, SQLiteOssiCustomerRepository
from ossi_config import ICP_DEFAULT, score_icp
from ossi_work import register_work
from ossi_access import has_permission, required_permission, resolve_identity
from ossi_assistant import DEMO_CUSTOMERS, answer_question
from ossi_integrations import integration_statuses
from ossi_import import validate_rows
from ossi_microsoft_graph import MicrosoftGraphClient, OssiIntegrationError


load_dotenv()

def get_supabase():
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be set")
    return create_client(url, key)


def create_app(settings=None):
    application = Flask(__name__)
    ossi_auth_mode = os.getenv("OSSI_AUTH_MODE", "demo").lower()
    session_secret = os.getenv("OSSI_SESSION_SECRET", "")
    if ossi_auth_mode == "password" and len(session_secret) < 32:
        raise RuntimeError("OSSI_AUTH_MODE=password requires a random OSSI_SESSION_SECRET of at least 32 characters")
    application.secret_key = session_secret or os.urandom(32)
    application.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("OSSI_COOKIE_SECURE", "true" if os.getenv("OSSI_ALLOW_REMOTE", "false").lower() == "true" else "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
    )
    application.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    store = Store(settings or Settings.from_env())
    application.extensions["brain_store"] = store
    with store.connection() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS local_crm_leads(id TEXT PRIMARY KEY,name TEXT NOT NULL,domain TEXT DEFAULT '',area TEXT DEFAULT '',country TEXT DEFAULT '',segment TEXT DEFAULT '',icp_status TEXT DEFAULT '',revenue TEXT DEFAULT '',software_used TEXT DEFAULT '',buying_signal TEXT DEFAULT '',call_prompt TEXT DEFAULT '',contact TEXT DEFAULT '',role TEXT DEFAULT '',phone TEXT DEFAULT '',email TEXT DEFAULT '',source TEXT DEFAULT '',source_url TEXT DEFAULT '',external_id TEXT DEFAULT '',stage TEXT DEFAULT 'Varaamaton',priority TEXT DEFAULT 'Normaali',owner TEXT DEFAULT '',task TEXT DEFAULT '',due_date TEXT DEFAULT '',notes TEXT DEFAULT '',pain_points TEXT DEFAULT '',pilot_status TEXT DEFAULT 'Ei pilottia',pilot_agreement_status TEXT DEFAULT 'Ei ehdotettu',pilot_start_date TEXT DEFAULT '',pilot_end_date TEXT DEFAULT '',pilot_data_status TEXT DEFAULT 'Ei pyydetty',pilot_responsibilities TEXT DEFAULT '',pilot_results TEXT DEFAULT '',pilot_feedback TEXT DEFAULT '',pilot_conversion_decision TEXT DEFAULT 'Avoin',pilot_notes TEXT DEFAULT '',opportunity_value REAL DEFAULT 0,expected_close_date TEXT DEFAULT '',lost_reason TEXT DEFAULT '',done INTEGER DEFAULT 0,organization_id TEXT NOT NULL DEFAULT 'panmentis-demo',created_at REAL,updated_at REAL);
        CREATE TABLE IF NOT EXISTS local_crm_activities(id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,type TEXT,summary TEXT,actor TEXT,created_at REAL);
        CREATE TABLE IF NOT EXISTS local_crm_tasks(id TEXT PRIMARY KEY,lead_id TEXT,title TEXT,due_date TEXT,status TEXT,owner TEXT,provider TEXT DEFAULT 'local',external_id TEXT DEFAULT '',meeting_url TEXT DEFAULT '',rule_key TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS local_crm_email_drafts(id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,organization_id TEXT NOT NULL DEFAULT 'panmentis-demo',to_email TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'draft',created_by TEXT NOT NULL,approved_by TEXT DEFAULT '',sent_by TEXT DEFAULT '',created_at REAL NOT NULL,updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS local_crm_webhook_events(id TEXT PRIMARY KEY,provider TEXT NOT NULL,event_id TEXT NOT NULL,organization_id TEXT NOT NULL,payload_hash TEXT NOT NULL,created_at REAL NOT NULL,UNIQUE(provider,event_id,organization_id));
        CREATE TABLE IF NOT EXISTS local_crm_requests(id TEXT PRIMARY KEY,title TEXT,region TEXT,segment TEXT,role TEXT,quantity INTEGER,priority TEXT,status TEXT,created_at REAL);
        """)
        lead_columns = {row[1] for row in c.execute("PRAGMA table_info(local_crm_leads)")}
        if "call_prompt" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN call_prompt TEXT DEFAULT ''")
            lead_columns.add("call_prompt")
        if "notes" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN notes TEXT DEFAULT ''")
        if "pain_points" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN pain_points TEXT DEFAULT ''")
        if "source_url" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN source_url TEXT DEFAULT ''")
        if "external_id" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN external_id TEXT DEFAULT ''")
        for column, definition in {
            **{key: "INTEGER" for key in ICP_DEFAULT},
            "country": "TEXT DEFAULT ''",
            "icp_status": "TEXT DEFAULT ''",
            "revenue": "TEXT DEFAULT ''",
            "software_used": "TEXT DEFAULT ''",
            "buying_signal": "TEXT DEFAULT ''",
            "opportunity_value": "REAL DEFAULT 0",
            "expected_close_date": "TEXT DEFAULT ''",
            "lost_reason": "TEXT DEFAULT ''",
            "pilot_status": "TEXT DEFAULT 'Ei pilottia'",
            "pilot_agreement_status": "TEXT DEFAULT 'Ei ehdotettu'",
            "pilot_start_date": "TEXT DEFAULT ''",
            "pilot_end_date": "TEXT DEFAULT ''",
            "pilot_data_status": "TEXT DEFAULT 'Ei pyydetty'",
            "pilot_responsibilities": "TEXT DEFAULT ''",
            "pilot_results": "TEXT DEFAULT ''",
            "pilot_feedback": "TEXT DEFAULT ''",
            "pilot_conversion_decision": "TEXT DEFAULT 'Avoin'",
            "pilot_notes": "TEXT DEFAULT ''",
        }.items():
            if column not in lead_columns:
                c.execute(f"ALTER TABLE local_crm_leads ADD COLUMN {column} {definition}")
        if "organization_id" not in lead_columns:
            c.execute("ALTER TABLE local_crm_leads ADD COLUMN organization_id TEXT NOT NULL DEFAULT 'panmentis-demo'")
        c.execute("UPDATE local_crm_leads SET organization_id='panmentis-demo' WHERE organization_id IS NULL OR organization_id=''")
        draft_columns = {row[1] for row in c.execute("PRAGMA table_info(local_crm_email_drafts)")}
        if "sent_by" not in draft_columns:
            c.execute("ALTER TABLE local_crm_email_drafts ADD COLUMN sent_by TEXT DEFAULT ''")
        task_columns = {row[1] for row in c.execute("PRAGMA table_info(local_crm_tasks)")}
        for column in ("provider", "external_id", "meeting_url", "rule_key"):
            if column not in task_columns:
                c.execute(f"ALTER TABLE local_crm_tasks ADD COLUMN {column} TEXT DEFAULT ''")
    crm = CRM(store)
    application.extensions["brain_crm"] = crm
    ossi_database_url = os.environ.get("OSSI_DATABASE_URL")
    if not ossi_database_url and os.getenv("OSSI_DB_HOST"):
        username = quote(os.getenv("OSSI_DB_USER", "ossiapp"), safe="")
        password = quote(os.getenv("OSSI_DB_PASSWORD", ""), safe="")
        host = os.environ["OSSI_DB_HOST"]
        port = os.getenv("OSSI_DB_PORT", "5432")
        database = quote(os.getenv("OSSI_DB_NAME", "ossi"), safe="")
        query = urlencode({"sslmode": os.getenv("OSSI_DB_SSLMODE", "require")})
        ossi_database_url = f"postgresql://{username}:{password}@{host}:{port}/{database}?{query}"
    ossi_repository = (
        PostgresOssiCustomerRepository(ossi_database_url)
        if ossi_database_url
        else SQLiteOssiCustomerRepository(store)
    )
    register_work(application, ossi_repository,
                  ossi_repository.transaction if ossi_database_url else store.transaction, bool(ossi_database_url))
    application.extensions["ossi_customer_repository"] = ossi_repository
    application.extensions["ossi_graph"] = MicrosoftGraphClient.from_env()

    if ossi_auth_mode == "password":
        organization_id = os.getenv("OSSI_ORGANIZATION_ID", "panmentis")
        team = ossi_repository.list_team_members(organization_id)
        if not any(member.get("active") and member.get("role") == "admin" and member.get("password_configured") for member in team):
            email = os.getenv("OSSI_BOOTSTRAP_ADMIN_EMAIL", "").strip()
            password = os.getenv("OSSI_BOOTSTRAP_ADMIN_PASSWORD", "")
            display_name = os.getenv("OSSI_BOOTSTRAP_ADMIN_NAME", "Ossi Administrator").strip()
            if not email or len(password) < 12:
                raise RuntimeError("Create an Ossi admin first or configure OSSI_BOOTSTRAP_ADMIN_EMAIL and a 12+ character OSSI_BOOTSTRAP_ADMIN_PASSWORD")
            existing = next((member for member in team if member.get("email", "").lower() == email.lower()), None)
            try:
                if existing:
                    ossi_repository.update_team_member(existing["user_id"], {"role": "admin", "password": password, "active": True}, organization_id, "bootstrap")
                else:
                    ossi_repository.create_team_member({"user_id": email.lower(), "display_name": display_name, "email": email, "role": "admin", "password": password}, organization_id, "bootstrap")
            except Exception:
                # Gunicorn workers and ECS tasks can race on first startup. A
                # different worker may have committed the same bootstrap admin.
                team = ossi_repository.list_team_members(organization_id)
                if not any(member.get("active") and member.get("role") == "admin" and member.get("password_configured") for member in team):
                    raise
                application.logger.info("Ossi bootstrap admin was provisioned by another worker")

    def list_ossi_customers(organization_id: str) -> list[dict]:
        """Return one tenant's records, optionally bootstrapping local demo data."""
        customers = ossi_repository.list_customers(organization_id)
        if customers or os.getenv("OSSI_SEED_DEMO_DATA", "false").lower() != "true":
            return customers
        for demo in DEMO_CUSTOMERS:
            payload = {
                key: value
                for key, value in demo.items()
                if key not in {"id", "activities", "tasks"}
            }
            customer_id = ossi_repository.create_customer(payload, organization_id, "demo-seed")
            for activity in demo.get("activities", []):
                ossi_repository.add_activity(customer_id, activity, organization_id, "demo-seed")
        return ossi_repository.list_customers(organization_id)

    def configured_ossi_stage_sets(organization_id: str) -> tuple[set[str], set[str], set[str]]:
        """Return configured terminal, won, and lost stage labels for one tenant."""
        configuration = ossi_repository.get_configuration(organization_id)
        terminal = {stage["label"] for stage in configuration["stages"] if stage.get("terminal")}
        won = {stage["label"] for stage in configuration["stages"] if stage.get("terminal") == "won"}
        lost = {stage["label"] for stage in configuration["stages"] if stage.get("terminal") == "lost"}
        # Older configurations called a booked meeting "won". Keep those
        # records open until the team explicitly moves them to recurring customer.
        terminal.discard("Varaus tehty")
        won.discard("Varaus tehty")
        return terminal, won, lost

    @application.before_request
    def local_access():
        local_request = request.remote_addr in ("127.0.0.1", "::1") and request.host.split(":")[0] in ("localhost", "127.0.0.1")
        is_ossi_api = request.path.startswith("/api/ossi/")
        is_ossi_frontend = request.path.rstrip("/") in {"/app/ossi", "/app/ossi/home", "/app/ossi/tasks", "/app/ossi/inbox", "/app/ossi/crm"} or request.path.startswith("/app/ossi/crm/")
        is_ossi_health = request.path == "/health/ossi"
        remote_ossi_allowed = os.getenv("OSSI_ALLOW_REMOTE", "false").lower() == "true"
        if not local_request and not ((is_ossi_api or is_ossi_frontend or is_ossi_health) and remote_ossi_allowed):
            return jsonify({"error": "This single-user preview is localhost-only"}), 403
        if is_ossi_api:
            auth_public = request.path in {"/api/ossi/v1/auth/login", "/api/ossi/v1/auth/session"}
            if ossi_auth_mode == "password" and not auth_public:
                identity_data = session.get("ossi_identity")
                role = None
                auth_state = None
                if isinstance(identity_data, dict):
                    auth_state = ossi_repository.get_team_member_auth_state(identity_data.get("user_id", ""), identity_data.get("organization_id", ""))
                    if auth_state and auth_state.get("updated_at") == identity_data.get("member_updated_at"):
                        role = auth_state["role"]
                if not role:
                    session.pop("ossi_identity", None)
                    return jsonify({"error": "Ossi authentication required"}), 401
                identity = resolve_identity({
                    "X-Ossi-User": identity_data["user_id"],
                    "X-Ossi-Organization": identity_data["organization_id"],
                    "X-Ossi-Role": role,
                }, "127.0.0.1")
            elif ossi_auth_mode == "password":
                identity = None
            else:
                identity = resolve_identity(
                    request.headers,
                    request.remote_addr,
                    lambda organization_id, user_id: ossi_repository.get_team_member_role(user_id, organization_id),
                )
            if not auth_public:
                if identity is None:
                    return jsonify({"error": "Ossi authentication required"}), 401
                if not has_permission(identity, required_permission(request.method, request.path)):
                    return jsonify({"error": "Ossi permission denied"}), 403
                g.ossi_identity = identity
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("Origin")
            allowed_origins = {request.host_url.rstrip("/")}
            if not remote_ossi_allowed and local_request:
                allowed_origins.update({
                    "http://127.0.0.1:3000", "http://localhost:3000",
                    "http://127.0.0.1:5173", "http://localhost:5173",
                    "http://127.0.0.1:5174", "http://localhost:5174",
                })
            if (origin and origin not in allowed_origins) or request.headers.get("X-Company-Brain") != "1":
                return jsonify({"error": "Same-origin request header required"}), 403

    application.config["OSSI_FRONTEND_DIST"] = os.getenv(
        "OSSI_FRONTEND_DIST", os.path.join(application.root_path, "ossi", "dist")
    )

    @application.get("/app/ossi")
    @application.get("/app/ossi/")
    @application.get("/app/ossi/tasks", strict_slashes=False)
    @application.get("/app/ossi/inbox", strict_slashes=False)
    @application.get("/app/ossi/home")
    @application.get("/app/ossi/home/")
    @application.get("/app/ossi/crm")
    @application.get("/app/ossi/crm/")
    def ossi_frontend():
        frontend_dist = application.config["OSSI_FRONTEND_DIST"]
        index_path = os.path.join(frontend_dist, "index.html")
        if not os.path.isfile(index_path):
            return jsonify({"error": "Ossi frontend build is missing. Build the ossi frontend before serving this route."}), 503
        return send_from_directory(frontend_dist, "index.html")

    @application.get("/app/ossi/crm/<path:asset_path>")
    def ossi_frontend_assets(asset_path):
        frontend_dist = application.config["OSSI_FRONTEND_DIST"]
        if not os.path.isfile(os.path.join(frontend_dist, "index.html")):
            return jsonify({"error": "Ossi frontend build is missing."}), 503
        return send_from_directory(frontend_dist, asset_path)

    @application.get("/health/ossi")
    def ossi_load_balancer_health():
        try:
            ossi_repository.health_check()
        except Exception:
            application.logger.exception("Ossi database health check failed")
            return jsonify({"ok": False, "service": "ossi"}), 503
        return jsonify({"ok": True, "service": "ossi"})
    @application.after_request
    def security_headers(response):
        origin = request.headers.get("Origin")
        local_origins = {
            "http://127.0.0.1:3000",
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5174",
            "http://localhost:5174",
        }
        local_request = request.remote_addr in ("127.0.0.1", "::1") and request.host.split(":")[0] in ("localhost", "127.0.0.1")
        if origin in local_origins and local_request and os.getenv("OSSI_ALLOW_REMOTE", "false").lower() != "true":
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Company-Brain, X-Ossi-User, X-Ossi-Organization, X-Ossi-Role, X-Ossi-Signature"
            response.headers["Access-Control-Allow-Methods"] = "GET, PATCH, POST, OPTIONS"
            response.headers["Vary"] = "Origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.get("/")
    def index():
        return render_template("company_brain.html")

    @application.get("/company-brain")
    def company_brain_workspace():
        return render_template("company_brain.html")

    @application.get("/crm")
    def crm_dashboard():
        return render_template("crm.html")

    @application.get("/code-search")
    def code_search_page():
        return render_template("code_search.html")

    @application.post("/api/code-search")
    def code_search_api():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) != {"query"}:
            return jsonify({"error": "Supply only a query"}), 400
        try:
            result = search_code(payload["query"], os.getenv("EXA_API_KEY", ""))
        except CodeSearchError as error:
            return jsonify({"error": str(error)}), 400
        except Exception:
            application.logger.exception("Exa code search failed")
            return jsonify({"error": "Exa code search failed"}), 502
        return jsonify(result)

    @application.get("/api/crm/leads")
    def crm_leads():
        with store.connection() as connection:
            leads = [dict(row) for row in connection.execute("SELECT * FROM local_crm_leads ORDER BY updated_at DESC")]
            for lead in leads:
                lead["activities"] = [dict(row) for row in connection.execute("SELECT * FROM local_crm_activities WHERE lead_id=? ORDER BY created_at DESC", (lead["id"],))]
                lead["tasks"] = [dict(row) for row in connection.execute("SELECT * FROM local_crm_tasks WHERE lead_id=? ORDER BY due_date", (lead["id"],))]
        return jsonify({"leads": leads})

    @application.post("/api/crm/leads")
    def crm_create_lead():
        p=request.get_json(silent=True) or {}; name=(p.get("name") or "").strip()
        if not name: return jsonify({"error":"Yrityksen nimi puuttuu"}),400
        import uuid, time
        lead_id=str(uuid.uuid4()); now=time.time()
        with store.transaction() as c:
            c.execute("INSERT INTO local_crm_leads(id,name,domain,area,segment,contact,role,phone,email,source,stage,priority,owner,task,due_date,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(lead_id,name,p.get("domain",""),p.get("area",""),p.get("segment",""),p.get("contact",""),p.get("role",""),p.get("phone",""),p.get("email",""),p.get("source","Manuaalinen"),"Varaamaton",p.get("priority","Normaali"),"","","",now,now))
        return jsonify({"id":lead_id}),201

    @application.post("/api/crm/leads/batch")
    def crm_import_leads():
        payload = request.get_json(silent=True)
        rows = payload.get("leads") if isinstance(payload, dict) else payload
        if not isinstance(rows, list) or not rows:
            return jsonify({"error": "Supply a non-empty leads array"}), 400
        if len(rows) > 500:
            return jsonify({"error": "Import is limited to 500 leads"}), 413
        import time, uuid
        now = time.time()
        created = []
        with store.transaction() as c:
            for row in rows:
                if not isinstance(row, dict) or not str(row.get("name", "")).strip():
                    continue
                lead_id = str(uuid.uuid4())
                created.append(lead_id)
                c.execute("INSERT INTO local_crm_leads(id,name,domain,area,segment,contact,role,phone,email,source,stage,priority,owner,task,due_date,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (lead_id, str(row["name"]).strip(), row.get("domain", ""), row.get("area", ""), row.get("segment", ""), row.get("contact", ""), row.get("role", ""), row.get("phone", ""), row.get("email", ""), row.get("source", "CSV-tuonti"), row.get("stage", "Varaamaton"), row.get("priority", "Normaali"), row.get("owner", ""), row.get("task", ""), row.get("due_date", ""), row.get("notes", ""), now, now))
        return jsonify({"created": len(created), "ids": created}), 201

    @application.patch("/api/crm/leads/<lead_id>")
    def crm_update_lead(lead_id):
        p=request.get_json(silent=True) or {}; fields={k:v for k,v in p.items() if k in {"stage","owner","priority","task","due_date","done","notes"}}
        if not fields: return jsonify({"error":"Ei muutettavia kenttiä"}),400
        import time
        with store.transaction() as c:
            before=c.execute("SELECT * FROM local_crm_leads WHERE id=?",(lead_id,)).fetchone()
            if not before:return jsonify({"error":"Liidiä ei löydy"}),404
            sets=",".join(f"{k}=?" for k in fields); c.execute(f"UPDATE local_crm_leads SET {sets},updated_at=? WHERE id=?",(*fields.values(),time.time(),lead_id))
            if fields.get("owner") and not before["owner"]: fields["stage"]="Työstettävä"; c.execute("UPDATE local_crm_leads SET stage='Työstettävä' WHERE id=?",(lead_id,))
            c.execute("INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",(__import__('uuid').uuid4().hex,lead_id,"Muutos","Liiditietoja päivitettiin", "Teodor",time.time()))
        return jsonify({"ok":True})

    @application.post("/api/crm/leads/<lead_id>/activities")
    def crm_add_activity(lead_id):
        p=request.get_json(silent=True) or {}; import time,uuid
        with store.transaction() as c:
            if not c.execute("SELECT 1 FROM local_crm_leads WHERE id=?", (lead_id,)).fetchone():
                return jsonify({"error":"Liidiä ei löydy"}),404
            c.execute("INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,p.get("type","Muistiinpano"),p.get("summary",""),"Teodor",time.time()))
            if p.get("stage"):
                c.execute("UPDATE local_crm_leads SET stage=?,updated_at=? WHERE id=?",(p["stage"],time.time(),lead_id))
            if p.get("next_task"):
                c.execute("INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,p["next_task"],p.get("due_date",""),"Avoin",p.get("owner","Teodor")))
                c.execute("UPDATE local_crm_leads SET task=?,due_date=?,updated_at=? WHERE id=?",(p["next_task"],p.get("due_date",""),time.time(),lead_id))
        return jsonify({"ok":True}),201

    @application.post("/api/crm/leads/<lead_id>/booking")
    def crm_book_lead(lead_id):
        p=request.get_json(silent=True) or {}; slot=str(p.get("slot", "")).strip()
        if not slot:
            return jsonify({"error":"Valitse Teams-aika"}),400
        import time,uuid
        summary=f"Teams-tapaaminen vahvistettu: {slot}"
        with store.transaction() as c:
            if not c.execute("SELECT 1 FROM local_crm_leads WHERE id=?", (lead_id,)).fetchone():
                return jsonify({"error":"Liidiä ei löydy"}),404
            now=time.time()
            c.execute("UPDATE local_crm_leads SET stage='Varaus tehty',task=?,updated_at=? WHERE id=?",(summary,now,lead_id))
            c.execute("INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,summary,p.get("due_date", ""),"Avoin",p.get("owner","Teodor")))
            c.execute("INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,"Tapaaminen",summary,"Teodor",now))
        return jsonify({"ok":True,"stage":"Varaus tehty","task":summary}),201

    # Ossi-owned versioned contract. The legacy /api/crm paths remain available
    # for the standalone frontend during the migration period.
    @application.get("/api/ossi/v1/auth/session")
    def ossi_auth_session():
        if ossi_auth_mode == "password":
            identity = session.get("ossi_identity")
            if not isinstance(identity, dict):
                return jsonify({"authenticated": False, "user": None})
            auth_state = ossi_repository.get_team_member_auth_state(identity.get("user_id", ""), identity.get("organization_id", ""))
            if not auth_state or auth_state.get("updated_at") != identity.get("member_updated_at"):
                session.clear()
                return jsonify({"authenticated": False, "user": None})
            public_identity = {key: identity.get(key, "") for key in ("user_id", "organization_id", "display_name", "email")}
            return jsonify({"authenticated": True, "user": {**public_identity, "role": auth_state["role"]}})
        identity = resolve_identity(request.headers, request.remote_addr, lambda organization_id, user_id: ossi_repository.get_team_member_role(user_id, organization_id))
        if not identity:
            return jsonify({"authenticated": False, "user": None})
        return jsonify({"authenticated": True, "user": {"user_id": identity.user_id, "organization_id": identity.organization_id, "role": identity.role}})

    @application.post("/api/ossi/v1/auth/login")
    def ossi_auth_login():
        if ossi_auth_mode != "password":
            return jsonify({"error": "Email and password login is not enabled"}), 404
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Kirjautumistiedot puuttuvat"}), 400
        email = str(payload.get("email") or "").strip()
        password = str(payload.get("password") or "")
        organization_id = os.getenv("OSSI_ORGANIZATION_ID", "panmentis")
        member = ossi_repository.authenticate_team_member(email, password, organization_id)
        if not member:
            return jsonify({"error": "Sähköposti tai salasana on virheellinen"}), 401
        session.clear()
        session.permanent = True
        session["ossi_identity"] = {"user_id": member["user_id"], "organization_id": organization_id, "display_name": member["display_name"], "email": member["email"], "member_updated_at": member["updated_at"]}
        return jsonify({"authenticated": True, "user": {key: session["ossi_identity"][key] for key in ("user_id", "organization_id", "display_name", "email")} | {"role": member["role"]}})

    @application.post("/api/ossi/v1/auth/logout")
    def ossi_auth_logout():
        session.clear()
        return jsonify({"authenticated": False})

    @application.post("/api/ossi/v1/auth/password")
    def ossi_auth_change_password():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Salasanatiedot puuttuvat"}), 400
        current_password = str(payload.get("current_password") or "")
        new_password = str(payload.get("new_password") or "")
        if not current_password or not new_password:
            return jsonify({"error": "Nykyinen ja uusi salasana vaaditaan"}), 400
        try:
            ossi_repository.change_team_member_password(
                g.ossi_identity.user_id,
                current_password,
                new_password,
                g.ossi_identity.organization_id,
            )
            session.clear()
            return jsonify({"changed": True, "authenticated": False})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/ossi/v1/health")
    def ossi_api_health():
        return jsonify({"ok": True, "service": "ossi-crm", "version": "v1", "storage": "sqlite-adapter"})

    @application.get("/api/ossi/v1/config")
    def ossi_configuration():
        return jsonify(ossi_repository.get_configuration(g.ossi_identity.organization_id))

    @application.patch("/api/ossi/v1/config")
    def update_ossi_configuration():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Configuration must be a JSON object"}), 400
        try:
            configuration = ossi_repository.update_configuration(
                payload,
                g.ossi_identity.organization_id,
                g.ossi_identity.user_id,
            )
            return jsonify(configuration)
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/ossi/v1/team/members")
    def ossi_team_members():
        return jsonify({"members": ossi_repository.list_team_members(g.ossi_identity.organization_id)})

    @application.post("/api/ossi/v1/team/members")
    def create_ossi_team_member():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Team member must be a JSON object"}), 400
        try:
            member = ossi_repository.create_team_member(
                payload,
                g.ossi_identity.organization_id,
                g.ossi_identity.user_id,
            )
            return jsonify({"member": member}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.patch("/api/ossi/v1/team/members/<user_id>")
    def update_ossi_team_member(user_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Team member update must be a JSON object"}), 400
        try:
            member = ossi_repository.update_team_member(
                user_id,
                payload,
                g.ossi_identity.organization_id,
                g.ossi_identity.user_id,
            )
            return jsonify({"member": member})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/ossi/v1/integrations")
    def ossi_integrations():
        return jsonify({"integrations": integration_statuses()})

    @application.post("/api/ossi/v1/webhooks/notetaker")
    def ossi_notetaker_webhook():
        secret = os.getenv("OSSI_NOTETAKER_WEBHOOK_SECRET", "")
        if not secret:
            return jsonify({"error": "Notetaker webhook is not configured"}), 503
        provided = request.headers.get("X-Ossi-Signature", "").removeprefix("sha256=")
        expected = hmac.new(secret.encode(), request.get_data(), hashlib.sha256).hexdigest()
        if not provided or not hmac.compare_digest(provided, expected):
            return jsonify({"error": "Invalid webhook signature"}), 401
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Webhook payload must be a JSON object"}), 400
        try:
            result = ossi_repository.ingest_notetaker_event(payload, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify(result), 200
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/ossi/v1/reports/pipeline")
    def ossi_pipeline_report():
        customers = list_ossi_customers(g.ossi_identity.organization_id)
        stages = {}
        owners = {}
        for customer in customers:
            stage = customer.get("stage") or "Varaamaton"
            stages[stage] = stages.get(stage, 0) + 1
            owner = customer.get("owner") or "Unassigned"
            owners[owner] = owners.get(owner, 0) + 1
        return jsonify({
            "report": "pipeline",
            "generated_at": date.today().isoformat(),
            "total": len(customers),
            "by_stage": stages,
            "by_owner": owners,
        })

    @application.get("/api/ossi/v1/reports/summary")
    def ossi_summary_report():
        today = datetime.now(ZoneInfo("Europe/Helsinki")).date()
        try:
            end_date = date.fromisoformat(request.args.get("to", today.isoformat()))
            start_date = date.fromisoformat(request.args.get("from", (today - timedelta(days=29)).isoformat()))
        except ValueError:
            return jsonify({"error": "Raportin päivämäärien pitää olla YYYY-MM-DD-muodossa"}), 400
        if start_date > end_date or (end_date - start_date).days > 366:
            return jsonify({"error": "Valitse enintään 367 päivän kelvollinen aikaväli"}), 400
        owner_filter = request.args.get("owner", "").strip()
        customers = list_ossi_customers(g.ossi_identity.organization_id)
        terminal, won_stages, lost_stages = configured_ossi_stage_sets(g.ossi_identity.organization_id)
        active_pilots = {"Hyväksytty", "Data vastaanotettu", "Käynnissä"}
        counts = {"calls": 0, "connections": 0, "emails": 0, "meetings": 0}
        owner_counts: dict[str, dict[str, int]] = {}
        stage_filter = request.args.get("stage", "").strip()
        filtered_customers = [
            c for c in customers
            if (not owner_filter or c.get("owner") == owner_filter)
            and (not stage_filter or c.get("stage") == stage_filter)
        ]
        qualified = 0
        open_pipeline_value = 0.0
        won = lost = 0
        for customer in filtered_customers:
            stage = str(customer.get("stage") or "Varaamaton")
            qualified += int(customer.get("icp_status") == "Kyllä" or stage in {"Kvalifioitu", "Tapaaminen sovittu", "Tarjous", "Pilotti"})
            if stage in won_stages:
                won += 1
            elif stage in lost_stages:
                lost += 1
            elif stage not in terminal:
                open_pipeline_value += float(customer.get("opportunity_value") or 0)
            for activity in customer.get("activities", []):
                stamp = activity.get("created_at")
                try:
                    activity_date = datetime.fromtimestamp(float(stamp), ZoneInfo("Europe/Helsinki")).date() if stamp else today
                except (TypeError, ValueError, OverflowError, OSError):
                    continue
                if not start_date <= activity_date <= end_date:
                    continue
                kind = str(activity.get("type") or "").strip().casefold()
                summary = str(activity.get("summary") or "").strip().casefold()
                owner = str(activity.get("actor") or customer.get("owner") or "Tuntematon")
                owner_bucket = owner_counts.setdefault(owner, {"calls": 0, "meetings": 0})
                if kind in {"call", "puhelu", "soitto"}:
                    counts["calls"] += 1
                    owner_bucket["calls"] += 1
                    if any(outcome in summary for outcome in ("vastasi", "tapaaminen sovittu", "varaus tehty")):
                        counts["connections"] += 1
                elif kind in {"tapaaminen", "meeting"}:
                    counts["meetings"] += 1
                    owner_bucket["meetings"] += 1
                elif kind in {"email", "sähköposti", "sales email"}:
                    counts["emails"] += 1
        pilot_count = sum(customer.get("pilot_status") in active_pilots for customer in filtered_customers)
        closed = won + lost
        return jsonify({
            "period": {"from": start_date.isoformat(), "to": end_date.isoformat()},
            "totals": {
                "companies": len(filtered_customers), "qualified": qualified,
                "calls": counts["calls"], "connections": counts["connections"],
                "emails": counts["emails"], "meetings": counts["meetings"],
                "active_pilots": pilot_count, "open_opportunities": sum(stage not in terminal for stage in (customer.get("stage") for customer in filtered_customers)),
                "pipeline_value": open_pipeline_value, "won": won, "lost": lost,
                "win_rate": won / closed if closed else 0,
                "meeting_per_call_rate": counts["meetings"] / counts["calls"] if counts["calls"] else 0,
            },
            "by_owner": owner_counts,
        })

    @application.get("/api/ossi/v1/reports/overdue-follow-ups")
    def ossi_overdue_follow_ups_report():
        today = datetime.now(ZoneInfo("Europe/Helsinki")).date().isoformat()
        terminal, _, _ = configured_ossi_stage_sets(g.ossi_identity.organization_id)
        overdue = []
        for customer in list_ossi_customers(g.ossi_identity.organization_id):
            if customer.get("stage") in terminal:
                continue
            overdue_tasks = [
                task for task in customer.get("tasks", [])
                if task.get("status") == "Avoin"
                and task.get("due_date")
                and task["due_date"] < today
            ]
            if overdue_tasks:
                overdue.append({**customer, "overdue_tasks": overdue_tasks})
        return jsonify({
            "report": "overdue-follow-ups",
            "generated_at": today,
            "total": len(overdue),
            "customers": overdue,
        })

    @application.get("/api/ossi/v1/reports/inactive-open")
    def ossi_inactive_open_report():
        cutoff = time.time() - 14 * 86400
        terminal, _, _ = configured_ossi_stage_sets(g.ossi_identity.organization_id)
        inactive = []
        for customer in list_ossi_customers(g.ossi_identity.organization_id):
            if customer.get("stage") in terminal:
                continue
            last_activity = max((float(item.get("created_at") or 0) for item in customer.get("activities", [])), default=0)
            if last_activity and last_activity < cutoff:
                inactive.append(customer)
        return jsonify({
            "report": "inactive-open",
            "generated_at": date.today().isoformat(),
            "threshold_days": 14,
            "total": len(inactive),
            "customers": inactive,
        })

    @application.get("/api/ossi/v1/reports/source-conversion")
    def ossi_source_conversion_report():
        _, terminal_won, terminal_lost = configured_ossi_stage_sets(g.ossi_identity.organization_id)
        by_source: dict[str, dict[str, int]] = {}
        for customer in list_ossi_customers(g.ossi_identity.organization_id):
            source = str(customer.get("source") or "Tuntematon")
            bucket = by_source.setdefault(source, {"total": 0, "won": 0, "lost": 0, "open": 0})
            bucket["total"] += 1
            stage = customer.get("stage")
            if stage in terminal_won:
                bucket["won"] += 1
            elif stage in terminal_lost:
                bucket["lost"] += 1
            else:
                bucket["open"] += 1
        return jsonify({
            "report": "source-conversion",
            "generated_at": date.today().isoformat(),
            "by_source": by_source,
        })

    @application.post("/api/ossi/v1/automation/follow-ups/run")
    def ossi_run_follow_up_rules():
        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(ossi_repository.run_follow_up_rules(
                g.ossi_identity.organization_id,
                g.ossi_identity.user_id,
                payload.get("today"),
            ))
        except (OssiRepositoryError, ValueError) as error:
            return jsonify({"error": str(error)}), getattr(error, "status", 400)

    @application.post("/api/ossi/v1/assistant/query")
    def ossi_assistant_query():
        payload = request.get_json(silent=True) or {}
        question = payload.get("question") if isinstance(payload, dict) else ""
        if not isinstance(question, str) or len(question.strip()) > 500:
            return jsonify({"error": "Question must be a non-empty string up to 500 characters"}), 400
        try:
            customers = list_ossi_customers(g.ossi_identity.organization_id)
            result = answer_question(question, customers)
            return jsonify(result)
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

    @application.get("/api/ossi/v1/customers")
    def ossi_customers():
        org = g.ossi_identity.organization_id
        leads = list_ossi_customers(org)
        weights = ossi_repository.get_configuration(org)["icp_weights"]
        for lead in leads:
            lead["icp"] = score_icp(lead, weights)
        return jsonify(leads=leads, weights=weights, defaults=ICP_DEFAULT)

    @application.post("/api/ossi/v1/customers")
    def ossi_create_customer():
        try:
            return jsonify({"id": ossi_repository.create_customer(request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/contacts")
    def ossi_create_contact(customer_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Contact must be a JSON object"}), 400
        try:
            contact = ossi_repository.create_contact(customer_id, payload, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"contact": contact}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/batch")
    def ossi_import_customers():
        payload = request.get_json(silent=True)
        rows = payload.get("leads") if isinstance(payload, dict) else payload
        source = payload.get("source", "CSV-tuonti") if isinstance(payload, dict) else "CSV-tuonti"
        try:
            if not isinstance(rows, list) or not rows:
                raise OssiRepositoryError("Supply a non-empty leads array")
            validation = validate_rows(rows, list_ossi_customers(g.ossi_identity.organization_id), str(source or "CSV-tuonti"))
            if not validation["valid"]:
                return jsonify({
                    "created": 0,
                    "ids": [],
                    "valid_count": 0,
                    "invalid_count": len(validation["invalid"]),
                    "duplicate_count": len(validation["duplicates"]),
                    "invalid": validation["invalid"],
                    "duplicates": validation["duplicates"],
                }), 422
            ids = ossi_repository.import_customers(validation["valid"], g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({
                "created": len(ids),
                "ids": ids,
                "valid_count": len(validation["valid"]),
                "invalid_count": len(validation["invalid"]),
                "duplicate_count": len(validation["duplicates"]),
                "invalid": validation["invalid"],
                "duplicates": validation["duplicates"],
            }), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/import/preview")
    def ossi_preview_import():
        payload = request.get_json(silent=True)
        rows = payload.get("leads") if isinstance(payload, dict) else payload
        source = payload.get("source", "CSV-tuonti") if isinstance(payload, dict) else "CSV-tuonti"
        validation = validate_rows(rows, list_ossi_customers(g.ossi_identity.organization_id), str(source or "CSV-tuonti"))
        return jsonify({
            "valid": validation["valid"],
            "invalid": validation["invalid"],
            "duplicates": validation["duplicates"],
            "valid_count": len(validation["valid"]),
            "invalid_count": len(validation["invalid"]),
            "duplicate_count": len(validation["duplicates"]),
            "source": str(source or "CSV-tuonti"),
        })

    @application.patch("/api/ossi/v1/customers/<customer_id>")
    def ossi_update_customer(customer_id):
        try:
            ossi_repository.update_customer(customer_id, request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"ok": True})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/activities")
    def ossi_add_customer_activity(customer_id):
        try:
            ossi_repository.add_activity(customer_id, request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"ok": True}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/follow-ups")
    def ossi_create_follow_up(customer_id):
        try:
            task_id = ossi_repository.create_follow_up(customer_id, request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"id": task_id}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.patch("/api/ossi/v1/customers/<customer_id>/follow-ups/<task_id>")
    def ossi_revise_follow_up(customer_id, task_id):
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Expected object"), 400
        try:
            ossi_repository.revise_follow_up(customer_id, task_id, body.get("due_date"), body.get("owner"),
                                             g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify(ok=True)
        except OssiRepositoryError as error:
            return jsonify(error=str(error)), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/follow-ups/<task_id>/complete")
    def ossi_complete_follow_up(customer_id, task_id):
        try:
            ossi_repository.complete_follow_up(customer_id, task_id, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"ok": True})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/bookings")
    def ossi_book_customer(customer_id):
        try:
            payload = request.get_json(silent=True) or {}
            customer = next(
                (item for item in list_ossi_customers(g.ossi_identity.organization_id) if item["id"] == customer_id),
                None,
            )
            if not customer:
                return jsonify({"error": "Liidiä ei löydy"}), 404
            if "accepted" in payload and payload["accepted"] is not True:
                return jsonify(error="Buyer acceptance required"), 409
            graph = application.extensions["ossi_graph"]
            integration = "local"
            if graph.configuration.configured:
                event = graph.create_teams_event(customer, str(payload.get("slot", "")))
                payload = {
                    **payload,
                    "provider": event["provider"],
                    "external_event_id": event["event_id"],
                    "meeting_url": event["join_url"],
                }
                integration = event["provider"]
            result = ossi_repository.book_customer(customer_id, payload, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"ok": True, "integration": integration, "meeting_url": payload.get("meeting_url", ""), **result}), 201
        except (OssiRepositoryError, OssiIntegrationError) as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/ossi/v1/customers/<customer_id>/email-drafts")
    def ossi_list_email_drafts(customer_id):
        try:
            return jsonify({"drafts": ossi_repository.list_email_drafts(customer_id, g.ossi_identity.organization_id)})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/email-drafts")
    def ossi_create_email_draft(customer_id):
        try:
            draft = ossi_repository.create_email_draft(customer_id, request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"draft": draft}), 201
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.patch("/api/ossi/v1/customers/<customer_id>/email-drafts/<draft_id>")
    def ossi_update_email_draft(customer_id, draft_id):
        try:
            draft = ossi_repository.update_email_draft(customer_id, draft_id, request.get_json(silent=True) or {}, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"draft": draft})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/email-drafts/<draft_id>/approve")
    def ossi_approve_email_draft(customer_id, draft_id):
        try:
            draft = ossi_repository.approve_email_draft(customer_id, draft_id, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"draft": draft})
        except OssiRepositoryError as error:
            return jsonify({"error": str(error)}), error.status

    @application.post("/api/ossi/v1/customers/<customer_id>/email-drafts/<draft_id>/send")
    def ossi_send_email_draft(customer_id, draft_id):
        try:
            draft = ossi_repository.get_email_draft(customer_id, draft_id, g.ossi_identity.organization_id)
            if draft.get("status") != "approved":
                return jsonify({"error": "Sähköpostiluonnos pitää hyväksyä ennen lähetystä"}), 400
            delivery = application.extensions["ossi_graph"].send_email(draft)
            sent = ossi_repository.mark_email_draft_sent(customer_id, draft_id, g.ossi_identity.organization_id, g.ossi_identity.user_id)
            return jsonify({"draft": sent, "delivery": delivery})
        except (OssiRepositoryError, OssiIntegrationError) as error:
            return jsonify({"error": str(error)}), error.status

    @application.get("/api/crm/requests")
    def crm_requests():
        with store.connection() as c: rows=[dict(r) for r in c.execute("SELECT * FROM local_crm_requests ORDER BY created_at DESC")]
        return jsonify({"requests":rows})

    @application.post("/api/crm/requests")
    def crm_create_request():
        p=request.get_json(silent=True) or {}; import time,uuid
        with store.transaction() as c:c.execute("INSERT INTO local_crm_requests(id,title,region,segment,role,quantity,priority,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)",(uuid.uuid4().hex,p.get("title","Uusi hakupyyntö"),p.get("region",""),p.get("segment",""),p.get("role",""),int(p.get("quantity",10)),p.get("priority","Normaali"),"Uusi",time.time()))
        return jsonify({"ok":True}),201

    @application.get("/health/local")
    def local_health():
        try:
            with store.connection() as connection:
                connection.execute("SELECT id FROM tasks LIMIT 1").fetchone()
        except sqlite3.Error:
            application.logger.exception("Local task database health check failed")
            return jsonify({"ok": False, "database": "unavailable"}), 503
        return jsonify({"ok": True, "database": "reachable", "scope": "web_and_local_database"})

    @application.get("/api/config")
    def configuration():
        settings = store.settings
        return jsonify({"mode": settings.mode, "model": settings.model_id or "Deterministic demo",
                        "allowed_tools": settings.allowed_tools, "task_budget": settings.task_budget,
                        "daily_budget": settings.daily_budget, "max_calls": settings.max_calls,
                        "max_tools": settings.max_tools, "max_seconds": settings.max_seconds})

    @application.get("/api/worker-health")
    def worker_health():
        return jsonify(store.worker_health())

    @application.get("/api/needs-attention")
    def needs_attention():
        state = crm.state()
        deals = [deal for deal in (state["deals"] or []) if deal["overdue"] or deal["missing"]]
        deals.sort(key=lambda deal: (not deal["overdue"], deal["title"].casefold()))
        return jsonify({"read_only": True, "has_snapshot": state["has_snapshot"],
                        "stale": state["stale"], "error": state["error"],
                        "refreshed_at": state["refreshed_at"], "total": len(deals),
                        "deals": deals[:5], "external_actions_enabled": False})

    @application.get("/api/tasks")
    def tasks():
        return jsonify({"tasks": store.list_tasks()})

    @application.get("/api/processes")
    def processes():
        return jsonify({"processes": catalog(), "execution": "manual_draft_only"})

    @application.get("/api/crm")
    def crm_snapshot():
        return jsonify(crm.state())

    @application.post("/api/crm/refresh")
    def crm_refresh():
        state, status = crm.refresh()
        return jsonify(state), status

    @application.post("/api/tasks")
    def create_task():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) not in ({"objective"}, {"objective", "process_id"}):
            return jsonify({"error": "Supply only an objective; execution policy is server-controlled"}), 400
        objective = payload["objective"]
        key = request.headers.get("Idempotency-Key", "")
        if not isinstance(objective, str) or not 1 <= len(objective.strip()) <= 8000 or not 1 <= len(key) <= 128:
            return jsonify({"error": "Objective must be 1–8000 characters and Idempotency-Key is required"}), 400
        try:
            get_process(payload.get("process_id"))
        except ValueError as error:
            return jsonify({"error": str(error)}), 400
        try:
            task_id = store.create_task(objective.strip(), key, payload.get("process_id"))
        except ValueError as error:
            return jsonify({"error": str(error)}), 409
        return jsonify(store.get_task(task_id)), 201

    @application.get("/api/tasks/<task_id>")
    def task_details(task_id):
        task = store.get_task(task_id)
        return (jsonify(task), 200) if task else (jsonify({"error": "Task not found"}), 404)

    @application.post("/api/tasks/<task_id>/cancel")
    def cancel_task(task_id):
        if not store.cancel(task_id):
            return jsonify({"error": "Task not found"}), 404
        return jsonify(store.get_task(task_id))

    @application.get("/api/artifacts/<artifact_id>")
    def artifact(artifact_id):
        result = store.artifact(artifact_id)
        if not result:
            return jsonify({"error": "Deliverable not found"}), 404
        if request.args.get("download") == "1":
            response = application.response_class(result["content"], mimetype="text/markdown")
            response.headers["Content-Disposition"] = 'attachment; filename="deliverable-' + result["id"] + '.md"'
            return response
        return jsonify(result)

    @application.get("/artifacts/<artifact_id>/preview")
    def artifact_preview(artifact_id):
        result = store.artifact(artifact_id)
        if not result:
            return jsonify({"error": "Deliverable not found"}), 404
        provenance = json.loads(result["provenance"])
        contract = provenance.get("process")
        if not contract:
            return jsonify({"error": "This deliverable has no branded process template"}), 404
        return render_template("process_document.html", artifact=result, contract=contract,
                               sections=document_sections(result["content"], contract), provenance=provenance)

    @application.route("/api/artifacts/<artifact_id>/review", methods=["GET", "POST"])
    def quality_review(artifact_id):
        manual = None
        if request.method == "POST":
            manual = request.get_json(silent=True)
            if not isinstance(manual, dict) or set(manual) != {"reviewer", "notes", "evidence", "layout", "unpriced_scope"}:
                return jsonify({"error": "Supply reviewer, notes and three human-review confirmations"}), 400
            if any(type(manual[key]) is not bool for key in ("evidence", "layout", "unpriced_scope")) or any(not isinstance(manual[key], str) or not 1 <= len(manual[key].strip()) <= limit for key, limit in (("reviewer", 120), ("notes", 4000))):
                return jsonify({"error": "Valid identity, notes and boolean confirmations required"}), 400
            manual = {**manual, "reviewer": manual["reviewer"].strip(), "notes": manual["notes"].strip()}
        try:
            report = store.review_artifact(artifact_id, manual)
            return jsonify({"review": report, "decisions": store.document_decisions(artifact_id), "external_actions_enabled": False})
        except ValueError as error:
            return jsonify({"error": str(error)}), 409

    @application.post("/api/artifacts/<artifact_id>/decision")
    def document_decision(artifact_id):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) != {"review_id", "decision", "reviewer", "notes"}:
            return jsonify({"error": "Supply review_id, decision, reviewer and notes"}), 400
        if payload["decision"] not in ("approve", "request_changes") or any(not isinstance(payload[key], str) or not 1 <= len(payload[key].strip()) <= limit for key, limit in (("review_id", 64), ("reviewer", 120), ("notes", 4000))):
            return jsonify({"error": "Invalid document decision"}), 400
        try:
            result = store.decide_document(artifact_id, payload["review_id"], payload["decision"], payload["reviewer"].strip(), payload["notes"].strip())
            return jsonify({"decision": result, "external_actions_enabled": False})
        except ValueError as error:
            return jsonify({"error": str(error)}), 409

    @application.get("/artifacts/<artifact_id>/review")
    def quality_review_page(artifact_id):
        artifact = store.artifact(artifact_id)
        if not artifact:
            return jsonify({"error": "Deliverable not found"}), 404
        try:
            store.review_artifact(artifact_id)
        except ValueError as error:
            return jsonify({"error": str(error)}), 409
        task = store.get_task(artifact["task_id"])
        return render_template("quality_review.html", artifact=artifact, standard=task["policy"]["quality_standard"])

    @application.get("/health/supabase")
    def supabase_health():
        supabase = get_supabase()
        response = supabase.table("agent_runs").select("id").limit(1).execute()
        return jsonify({"ok": True, "rows_seen": len(response.data)})

    return application


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
