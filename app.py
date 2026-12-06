import os
import json
import base64

from dotenv import load_dotenv
from flask import Flask, g, jsonify, render_template, request

from company_brain.config import Settings
from company_brain.store import Store
from company_brain.processes import catalog, document_sections, get_process
from company_brain.crm import CRM
from company_brain.twenty import TwentyError, TwentyReader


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
    application.config["MAX_CONTENT_LENGTH"] = 32 * 1024
    store = Store(settings or Settings.from_env())
    auth_mode = os.getenv("AUTH_MODE", "local").strip().lower()
    if auth_mode not in ("local", "alb"):
        raise RuntimeError("AUTH_MODE must be local or alb")
    application.extensions["brain_store"] = store
    with store.connection() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS local_crm_leads(id TEXT PRIMARY KEY,name TEXT NOT NULL,domain TEXT DEFAULT '',area TEXT DEFAULT '',segment TEXT DEFAULT '',contact TEXT DEFAULT '',role TEXT DEFAULT '',phone TEXT DEFAULT '',email TEXT DEFAULT '',source TEXT DEFAULT '',stage TEXT DEFAULT 'Varaamaton',priority TEXT DEFAULT 'Normaali',owner TEXT DEFAULT '',task TEXT DEFAULT '',due_date TEXT DEFAULT '',done INTEGER DEFAULT 0,created_at REAL,updated_at REAL);
        CREATE TABLE IF NOT EXISTS local_crm_activities(id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,type TEXT,summary TEXT,actor TEXT,created_at REAL);
        CREATE TABLE IF NOT EXISTS local_crm_tasks(id TEXT PRIMARY KEY,lead_id TEXT,title TEXT,due_date TEXT,status TEXT,owner TEXT);
        CREATE TABLE IF NOT EXISTS local_crm_requests(id TEXT PRIMARY KEY,title TEXT,region TEXT,segment TEXT,role TEXT,quantity INTEGER,priority TEXT,status TEXT,created_at REAL);
        """)
    crm = CRM(store)
    application.extensions["brain_crm"] = crm
    @application.before_request
    def local_access():
        if request.path == "/health/local":
            return None
        if auth_mode == "local":
            if request.remote_addr not in ("127.0.0.1", "::1") or request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
                return jsonify({"error": "This single-user preview is localhost-only"}), 403
            g.company_user = {"id": "local", "name": "Local user", "email": None}
        else:
            identity = request.headers.get("x-amzn-oidc-identity", "").strip()
            if not identity:
                return jsonify({"error": "Sign in through the company identity provider"}), 401
            claim = {}
            signed_claims = request.headers.get("x-amzn-oidc-data", "")
            try:
                encoded = signed_claims.split(".")[1]
                claim = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
            except (IndexError, ValueError, json.JSONDecodeError):
                claim = {}
            g.company_user = {
                "id": identity,
                "name": claim.get("name") or claim.get("email") or identity,
                "email": claim.get("email"),
            }
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("Origin")
            if (origin and origin != request.host_url.rstrip("/")) or request.headers.get("X-Company-Brain") != "1":
                return jsonify({"error": "Same-origin request header required"}), 403
    @application.after_request
    def security_headers(response):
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

    @application.get("/twenty/schema")
    def twenty_schema_page():
        return render_template("twenty_schema.html")

    @application.get("/crm")
    def crm_dashboard():
        return render_template("crm.html")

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

    @application.patch("/api/crm/leads/<lead_id>")
    def crm_update_lead(lead_id):
        p=request.get_json(silent=True) or {}; fields={k:v for k,v in p.items() if k in {"stage","owner","priority","task","due_date","done"}}
        if not fields: return jsonify({"error":"Ei muutettavia kenttiä"}),400
        if fields.get("owner"):
            fields["owner"] = g.company_user["name"]
        import time
        with store.transaction() as c:
            before=c.execute("SELECT * FROM local_crm_leads WHERE id=?",(lead_id,)).fetchone()
            if not before:return jsonify({"error":"Liidiä ei löydy"}),404
            sets=",".join(f"{k}=?" for k in fields); c.execute(f"UPDATE local_crm_leads SET {sets},updated_at=? WHERE id=?",(*fields.values(),time.time(),lead_id))
            if fields.get("owner") and not before["owner"]: fields["stage"]="Työstettävä"; c.execute("UPDATE local_crm_leads SET stage='Työstettävä' WHERE id=?",(lead_id,))
            c.execute("INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",(__import__('uuid').uuid4().hex,lead_id,"Muutos","Liiditietoja päivitettiin", g.company_user["name"],time.time()))
        return jsonify({"ok":True})

    @application.post("/api/crm/leads/<lead_id>/activities")
    def crm_add_activity(lead_id):
        p=request.get_json(silent=True) or {}; import time,uuid
        with store.transaction() as c:
            c.execute("INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,p.get("type","Muistiinpano"),p.get("summary",""),g.company_user["name"],time.time()))
            if p.get("next_task"):
                c.execute("INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner) VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,lead_id,p["next_task"],p.get("due_date",""),"Avoin",g.company_user["name"]))
                c.execute("UPDATE local_crm_leads SET task=?,due_date=?,updated_at=? WHERE id=?",(p["next_task"],p.get("due_date",""),time.time(),lead_id))
        return jsonify({"ok":True}),201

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
        except Exception:
            application.logger.exception("Local task database health check failed")
            return jsonify({"ok": False}), 503
        return jsonify({"ok": True})

    @application.get("/api/config")
    def configuration():
        settings = store.settings
        return jsonify({"mode": settings.mode, "model": settings.model_id or "Deterministic demo",
                        "current_user": g.company_user["name"],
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

    @application.get("/api/twenty/companies")
    def twenty_companies():
        try:
            companies = TwentyReader.from_env().list_companies()
            return jsonify({"configured": True, "read_only": True, "count": len(companies),
                            "companies": companies})
        except TwentyError as error:
            return jsonify({"configured": bool(os.getenv("TWENTY_API_KEY", "").strip()), "read_only": True,
                            "companies": None, "error": str(error)}), 503

    @application.get("/api/twenty/company-schema")
    def twenty_company_schema():
        locale = request.args.get("locale", "en")
        if locale not in ("en", "fi-FI"):
            return jsonify({"error": "Locale must be en or fi-FI."}), 400
        try:
            company = TwentyReader.from_env().get_company_schema(locale)
            return jsonify({"configured": True, "read_only": True, "locale": locale,
                            "company": company})
        except TwentyError as error:
            return jsonify({"configured": bool(os.getenv("TWENTY_API_KEY", "").strip()),
                            "read_only": True, "company": None, "error": str(error)}), 503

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
            task_id = store.create_task(objective.strip(), key, payload.get("process_id"), g.company_user)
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
