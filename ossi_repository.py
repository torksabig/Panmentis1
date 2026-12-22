"""Ossi customer persistence boundary.

The current implementation uses the existing SQLite store. The API depends on
this small interface instead of SQL, so a PostgreSQL implementation can replace
it without changing the Ossi routes or frontend adapter.
"""

from __future__ import annotations

import time
import uuid
import hashlib
import json
from datetime import date, timedelta
from contextlib import contextmanager
from typing import Any, Protocol

from ossi_config import public_ossi_configuration, validate_ossi_configuration

DEFAULT_ORGANIZATION_ID = "panmentis-demo"
TEAM_ROLES = {"admin", "sales", "member", "viewer"}
TERMINAL_STAGES = {"Varaus tehty", "Ei kiinnostunut", "Voitettu", "Hävitty / ei ajankohtainen"}
FOLLOW_UP_DAYS = {"Varaamaton": 1, "Työstettävä": 2, "Tarjous / pilotti": 5}


def _business_date_after(value: str, days: int) -> str:
    current = date.fromisoformat(value)
    remaining = max(0, days)
    while remaining:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current.isoformat()


def _rule_task(rule_key: str, customer: dict[str, Any], today: str, follow_up_days: dict[str, int] | None = None) -> tuple[str, str]:
    name = str(customer.get("name") or "Yritys").strip()
    stage = str(customer.get("stage") or "Varaamaton")
    if rule_key == "inactive-open":
        return f"Tarkista passiivinen asiakas: {name}", today
    if rule_key == "proposal-review":
        return f"Tarkista tarjous / pilotti: {name}", _business_date_after(today, 5)
    days = (follow_up_days or FOLLOW_UP_DAYS).get(stage, 2)
    return f"Seuraa uutta liidiä: {name}", _business_date_after(today, days)


def _organization_id(value: str | None) -> str:
    return str(value or DEFAULT_ORGANIZATION_ID).strip() or DEFAULT_ORGANIZATION_ID


def _decorate_customer(customer: dict[str, Any]) -> dict[str, Any]:
    """Expose the flat Ossi field names used by CSV/Notion imports."""
    customer["next_action"] = customer.get("task", "")
    customer["next_follow_up"] = customer.get("due_date", "")
    customer["lead_source"] = customer.get("source", "")
    customer["account_owner"] = customer.get("owner", "")
    customer.setdefault("country", "")
    customer.setdefault("icp_status", "")
    customer.setdefault("revenue", "")
    customer.setdefault("software_used", "")
    customer.setdefault("pain_points", "")
    customer.setdefault("pilot_status", "Ei pilottia")
    customer.setdefault("pilot_start_date", "")
    customer.setdefault("pilot_end_date", "")
    customer.setdefault("pilot_data_status", "Ei pyydetty")
    customer.setdefault("pilot_notes", "")
    customer.setdefault("source_url", "")
    customer.setdefault("external_id", "")
    return customer


def _normalize_patch(patch: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(patch)
    aliases = {
        "next_action": "task",
        "next_follow_up": "due_date",
        "lead_source": "source",
        "account_owner": "owner",
        "notion_page_id": "external_id",
        "page_id": "external_id",
    }
    for alias, field in aliases.items():
        if alias in normalized and field not in normalized:
            normalized[field] = normalized[alias]
        normalized.pop(alias, None)
    return normalized


def _draft_content(payload: dict[str, Any], customer: dict[str, Any]) -> tuple[str, str]:
    subject = str(payload.get("subject") or f"Jatko: {customer.get('name', 'asiakas')}").strip()
    contact = str(customer.get("contact") or "siellä").strip()
    body = str(payload.get("body") or (
        f"Hei {contact},\n\n"
        f"Kiitos keskustelusta {customer.get('name', 'asiakas')}. "
        "Sovitaan seuraava askel ja sopiva aika jatkolle.\n\n"
        "Ystävällisin terveisin,\nPanmentis"
    )).strip()
    if not subject or len(subject) > 240:
        raise OssiRepositoryError("Sähköpostin aihe puuttuu tai on liian pitkä")
    if not body or len(body) > 12000:
        raise OssiRepositoryError("Sähköpostin sisältö puuttuu tai on liian pitkä")
    if not str(customer.get("email") or "").strip():
        raise OssiRepositoryError("Asiakkaalla ei ole sähköpostiosoitetta")
    return subject, body


def _notetaker_event(payload: dict[str, Any]) -> tuple[str, str, str, str, str]:
    provider = str(payload.get("provider") or "notetaker").strip()
    event_id = str(payload.get("event_id") or payload.get("id") or "").strip()
    customer_id = str(payload.get("customer_id") or payload.get("lead_id") or "").strip()
    summary = str(payload.get("summary") or payload.get("transcript") or payload.get("text") or "").strip()
    if not provider or len(provider) > 80:
        raise OssiRepositoryError("Notetaker-palvelu puuttuu tai on virheellinen")
    if not event_id or len(event_id) > 240:
        raise OssiRepositoryError("Notetaker-tapahtuman tunniste puuttuu")
    if not customer_id:
        raise OssiRepositoryError("Notetaker-tapahtumasta puuttuu asiakas")
    if not summary or len(summary) > 12000:
        raise OssiRepositoryError("Notetaker-yhteenveto puuttuu tai on liian pitkä")
    payload_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return provider, event_id, customer_id, summary, payload_hash


class OssiRepositoryError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class OssiCustomerRepository(Protocol):
    def list_customers(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]: ...
    def get_configuration(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]: ...
    def update_configuration(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def list_team_members(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]: ...
    def get_team_member_role(self, user_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> str | None: ...
    def create_team_member(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def update_team_member(self, user_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def create_customer(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> str: ...
    def import_customers(self, rows: list[dict[str, Any]], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> list[str]: ...
    def update_customer(self, customer_id: str, patch: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None: ...
    def add_activity(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None: ...
    def run_follow_up_rules(self, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system", today: str | None = None) -> dict[str, Any]: ...
    def book_customer(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, str]: ...
    def list_email_drafts(self, customer_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]: ...
    def create_email_draft(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def update_email_draft(self, customer_id: str, draft_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def approve_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def get_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]: ...
    def mark_email_draft_sent(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]: ...
    def ingest_notetaker_event(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "notetaker") -> dict[str, Any]: ...


class SQLiteOssiCustomerRepository:
    def __init__(self, store):
        self.store = store
        with self.store.transaction() as connection:
            connection.executescript("""
            CREATE TABLE IF NOT EXISTS local_ossi_configurations(
                organization_id TEXT PRIMARY KEY,
                config_json TEXT NOT NULL,
                updated_by TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS local_ossi_configuration_events(
                id TEXT PRIMARY KEY,
                organization_id TEXT NOT NULL,
                actor TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS local_ossi_team_members(
                id TEXT PRIMARY KEY,
                organization_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                display_name TEXT NOT NULL,
                email TEXT DEFAULT '',
                role TEXT NOT NULL DEFAULT 'member',
                active INTEGER NOT NULL DEFAULT 1,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                UNIQUE(organization_id, user_id)
            );
            """)

    def list_customers(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            leads = [dict(row) for row in connection.execute(
                "SELECT * FROM local_crm_leads WHERE organization_id=? ORDER BY updated_at DESC",
                (organization_id,),
            )]
            for lead in leads:
                _decorate_customer(lead)
                lead["activities"] = [dict(row) for row in connection.execute(
                    "SELECT * FROM local_crm_activities WHERE lead_id=? ORDER BY created_at DESC",
                    (lead["id"],),
                )]
                lead["tasks"] = [dict(row) for row in connection.execute(
                    "SELECT * FROM local_crm_tasks WHERE lead_id=? ORDER BY due_date",
                    (lead["id"],),
                )]
        return leads

    def get_configuration(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            row = connection.execute(
                "SELECT config_json FROM local_ossi_configurations WHERE organization_id=?",
                (organization_id,),
            ).fetchone()
        if not row:
            return public_ossi_configuration()
        try:
            stored = json.loads(row["config_json"])
            return validate_ossi_configuration(stored)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise OssiRepositoryError("Ossi-konfiguraatio on virheellinen", 500) from error

    def update_configuration(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        try:
            with self.store.connection() as connection:
                row = connection.execute(
                    "SELECT config_json FROM local_ossi_configurations WHERE organization_id=?",
                    (organization_id,),
                ).fetchone()
            base = public_ossi_configuration()
            if row:
                base = validate_ossi_configuration(json.loads(row["config_json"]))
            configuration = validate_ossi_configuration(payload, base=base)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise OssiRepositoryError(str(error), 400) from error
        now = time.time()
        with self.store.transaction() as connection:
            connection.execute(
                "INSERT INTO local_ossi_configurations(organization_id,config_json,updated_by,updated_at) VALUES(?,?,?,?) "
                "ON CONFLICT(organization_id) DO UPDATE SET config_json=excluded.config_json,updated_by=excluded.updated_by,updated_at=excluded.updated_at",
                (organization_id, json.dumps(configuration, ensure_ascii=False), actor, now),
            )
            connection.execute(
                "INSERT INTO local_ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(?,?,?,?,?)",
                (uuid.uuid4().hex, organization_id, actor, "Ossi-konfiguraatio päivitettiin", now),
            )
        return configuration

    def list_team_members(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM local_ossi_team_members WHERE organization_id=? ORDER BY display_name,user_id",
                (organization_id,),
            )]

    def get_team_member_role(self, user_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> str | None:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            row = connection.execute(
                "SELECT role FROM local_ossi_team_members WHERE organization_id=? AND user_id=? AND active=1",
                (organization_id, str(user_id).strip()),
            ).fetchone()
        return str(row["role"]).lower() if row else None

    def create_team_member(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        user_id = str(payload.get("user_id") or "").strip()
        display_name = str(payload.get("display_name") or "").strip()
        email = str(payload.get("email") or "").strip()
        role = str(payload.get("role") or "member").strip().lower()
        if not user_id or len(user_id) > 160:
            raise OssiRepositoryError("User ID puuttuu tai on liian pitkä")
        if not display_name or len(display_name) > 160:
            raise OssiRepositoryError("Nimi puuttuu tai on liian pitkä")
        if role not in TEAM_ROLES:
            raise OssiRepositoryError("Tuntematon Ossi-rooli")
        active = 1 if payload.get("active", True) else 0
        now = time.time()
        member_id = uuid.uuid4().hex
        try:
            with self.store.transaction() as connection:
                if connection.execute(
                    "SELECT 1 FROM local_ossi_team_members WHERE organization_id=? AND user_id=?",
                    (organization_id, user_id),
                ).fetchone():
                    raise OssiRepositoryError("Tiimin jäsen on jo lisätty", 409)
                connection.execute(
                    "INSERT INTO local_ossi_team_members(id,organization_id,user_id,display_name,email,role,active,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (member_id, organization_id, user_id, display_name, email, role, active, now, now),
                )
                connection.execute(
                    "INSERT INTO local_ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(?,?,?,?,?)",
                    (uuid.uuid4().hex, organization_id, actor, f"Tiimin jäsen lisättiin: {user_id}", now),
                )
        except OssiRepositoryError:
            raise
        with self.store.connection() as connection:
            return dict(connection.execute(
                "SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM local_ossi_team_members WHERE id=?",
                (member_id,),
            ).fetchone())

    def update_team_member(self, user_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        fields: dict[str, Any] = {}
        if "display_name" in payload:
            display_name = str(payload["display_name"] or "").strip()
            if not display_name or len(display_name) > 160:
                raise OssiRepositoryError("Nimi puuttuu tai on liian pitkä")
            fields["display_name"] = display_name
        if "email" in payload:
            fields["email"] = str(payload["email"] or "").strip()
        if "role" in payload:
            role = str(payload["role"] or "").strip().lower()
            if role not in TEAM_ROLES:
                raise OssiRepositoryError("Tuntematon Ossi-rooli")
            fields["role"] = role
        if "active" in payload:
            if not isinstance(payload["active"], bool):
                raise OssiRepositoryError("active-kentän pitää olla boolean")
            fields["active"] = 1 if payload["active"] else 0
        if not fields:
            raise OssiRepositoryError("Ei muutettavia tiimikenttiä")
        now = time.time()
        with self.store.transaction() as connection:
            if not connection.execute(
                "SELECT 1 FROM local_ossi_team_members WHERE organization_id=? AND user_id=?",
                (organization_id, user_id),
            ).fetchone():
                raise OssiRepositoryError("Tiimin jäsentä ei löydy", 404)
            sets = ",".join(f"{key}=?" for key in fields)
            connection.execute(
                f"UPDATE local_ossi_team_members SET {sets},updated_at=? WHERE organization_id=? AND user_id=?",
                (*fields.values(), now, organization_id, user_id),
            )
            connection.execute(
                "INSERT INTO local_ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(?,?,?,?,?)",
                (uuid.uuid4().hex, organization_id, actor, f"Tiimin jäsen päivitettiin: {user_id}", now),
            )
            return dict(connection.execute(
                "SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM local_ossi_team_members WHERE organization_id=? AND user_id=?",
                (organization_id, user_id),
            ).fetchone())

    def create_customer(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> str:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise OssiRepositoryError("Yrityksen nimi puuttuu")
        customer_id = str(uuid.uuid4())
        now = time.time()
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            connection.execute(
                "INSERT INTO local_crm_leads(id,name,domain,area,country,segment,icp_status,revenue,software_used,contact,role,phone,email,source,source_url,external_id,stage,priority,owner,task,due_date,notes,pain_points,pilot_status,pilot_start_date,pilot_end_date,pilot_data_status,pilot_notes,done,organization_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (customer_id, name, payload.get("domain", ""), payload.get("area", ""), payload.get("country", ""),
                 payload.get("segment", ""), payload.get("icp_status", ""), payload.get("revenue", ""), payload.get("software_used", ""),
                 payload.get("contact", ""), payload.get("role", ""), payload.get("phone", ""), payload.get("email", ""),
                 payload.get("source", payload.get("lead_source", "Manuaalinen")), payload.get("source_url", ""), payload.get("external_id", payload.get("notion_page_id", "")),
                 payload.get("stage", "Varaamaton"), payload.get("priority", "Normaali"), payload.get("owner", payload.get("account_owner", "")),
                 payload.get("task", payload.get("next_action", "")), payload.get("due_date", payload.get("next_follow_up", "")), payload.get("notes", ""),
                 payload.get("pain_points", ""), payload.get("pilot_status", "Ei pilottia"), payload.get("pilot_start_date", ""), payload.get("pilot_end_date", ""),
                 payload.get("pilot_data_status", "Ei pyydetty"), payload.get("pilot_notes", ""), 0, organization_id, now, now),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Luonti", "Yritys lisättiin Ossi CRM:ään", actor, now),
            )
        return customer_id

    def import_customers(self, rows: list[dict[str, Any]], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> list[str]:
        if not rows:
            raise OssiRepositoryError("Supply a non-empty leads array")
        if len(rows) > 500:
            raise OssiRepositoryError("Import is limited to 500 leads", 413)
        now = time.time()
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        created: list[str] = []
        with self.store.transaction() as connection:
            for row in rows:
                if not isinstance(row, dict) or not str(row.get("name", "")).strip():
                    continue
                customer_id = str(uuid.uuid4())
                created.append(customer_id)
                connection.execute(
                    "INSERT INTO local_crm_leads(id,name,domain,area,country,segment,icp_status,revenue,software_used,contact,role,phone,email,source,source_url,external_id,stage,priority,owner,task,due_date,notes,pain_points,pilot_status,pilot_start_date,pilot_end_date,pilot_data_status,pilot_notes,done,organization_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (customer_id, str(row["name"]).strip(), row.get("domain", ""), row.get("area", ""), row.get("country", ""),
                     row.get("segment", ""), row.get("icp_status", ""), row.get("revenue", ""), row.get("software_used", ""), row.get("contact", ""),
                     row.get("role", ""), row.get("phone", ""), row.get("email", ""), row.get("source", row.get("lead_source", "CSV-tuonti")),
                     row.get("source_url", ""), row.get("external_id", row.get("notion_page_id", "")), row.get("stage", "Varaamaton"), row.get("priority", "Normaali"),
                     row.get("owner", row.get("account_owner", "")), row.get("task", row.get("next_action", "")), row.get("due_date", row.get("next_follow_up", "")),
                     row.get("notes", ""), row.get("pain_points", ""), row.get("pilot_status", "Ei pilottia"), row.get("pilot_start_date", ""), row.get("pilot_end_date", ""),
                     row.get("pilot_data_status", "Ei pyydetty"), row.get("pilot_notes", ""), 0, organization_id, now, now),
                )
                connection.execute(
                    "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                    (uuid.uuid4().hex, customer_id, "Import", "Yritys tuotiin Ossi CRM:ään", actor, now),
                )
        return created

    def update_customer(self, customer_id: str, patch: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        normalized = _normalize_patch(patch)
        fields = {key: value for key, value in normalized.items()
                  if key in {"name", "stage", "owner", "priority", "task", "due_date", "done", "notes", "pain_points", "source_url", "external_id", "source", "domain", "area", "country", "segment", "icp_status", "revenue", "software_used", "contact", "role", "phone", "email", "pilot_status", "pilot_start_date", "pilot_end_date", "pilot_data_status", "pilot_notes"}}
        if not fields:
            raise OssiRepositoryError("Ei muutettavia kenttiä")
        with self.store.transaction() as connection:
            before = connection.execute(
                "SELECT * FROM local_crm_leads WHERE id=? AND organization_id=?", (customer_id, organization_id)
            ).fetchone()
            if not before:
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            sets = ",".join(f"{key}=?" for key in fields)
            connection.execute(
                f"UPDATE local_crm_leads SET {sets},updated_at=? WHERE id=? AND organization_id=?",
                (*fields.values(), time.time(), customer_id, organization_id),
            )
            if fields.get("owner") and not before["owner"]:
                connection.execute(
                    "UPDATE local_crm_leads SET stage='Työstettävä' WHERE id=? AND organization_id=?",
                    (customer_id, organization_id),
                )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Muutos", "Liiditietoja päivitettiin", actor, time.time()),
            )

    def add_activity(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            if not connection.execute(
                "SELECT 1 FROM local_crm_leads WHERE id=? AND organization_id=?", (customer_id, organization_id)
            ).fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            now = time.time()
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, payload.get("type", "Muistiinpano"),
                 payload.get("summary", ""), actor, now),
            )
            if payload.get("stage"):
                connection.execute(
                    "UPDATE local_crm_leads SET stage=?,updated_at=? WHERE id=? AND organization_id=?",
                    (payload["stage"], now, customer_id, organization_id),
                )
            if payload.get("next_task"):
                connection.execute(
                    "INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner) VALUES(?,?,?,?,?,?)",
                    (uuid.uuid4().hex, customer_id, payload["next_task"], payload.get("due_date", ""),
                     "Avoin", payload.get("owner", actor)),
                )
                connection.execute(
                    "UPDATE local_crm_leads SET task=?,due_date=?,updated_at=? WHERE id=? AND organization_id=?",
                    (payload["next_task"], payload.get("due_date", ""), now, customer_id, organization_id),
                )

    def run_follow_up_rules(self, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system", today: str | None = None) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        today = today or date.today().isoformat()
        date.fromisoformat(today)
        configuration = self.get_configuration(organization_id)
        follow_up_days = {stage["label"]: stage["follow_up_days"] for stage in configuration["stages"]}
        terminal_stages = {stage["label"] for stage in configuration["stages"] if stage.get("terminal")}
        proposal_stages = {stage["label"] for stage in configuration["stages"] if stage.get("key") == "proposal"}
        now = time.time()
        created: list[dict[str, Any]] = []
        with self.store.transaction() as connection:
            leads = [dict(row) for row in connection.execute(
                "SELECT * FROM local_crm_leads WHERE organization_id=? ORDER BY updated_at DESC",
                (organization_id,),
            )]
            for lead in leads:
                stage = str(lead.get("stage") or "Varaamaton")
                if stage in terminal_stages:
                    continue
                candidates: list[str] = []
                if stage in follow_up_days and not str(lead.get("task") or "").strip():
                    candidates.append("new-lead")
                if stage in proposal_stages:
                    candidates.append("proposal-review")
                last_activity = connection.execute(
                    "SELECT MAX(created_at) AS created_at FROM local_crm_activities WHERE lead_id=?",
                    (lead["id"],),
                ).fetchone()["created_at"]
                if last_activity and float(last_activity) <= now - 14 * 86400:
                    candidates.append("inactive-open")
                for rule_key in candidates:
                    existing = connection.execute(
                        "SELECT 1 FROM local_crm_tasks WHERE lead_id=? AND rule_key=? AND status='Avoin' LIMIT 1",
                        (lead["id"], rule_key),
                    ).fetchone()
                    if existing:
                        continue
                    title, due_date = _rule_task(rule_key, lead, today, follow_up_days)
                    task_id = uuid.uuid4().hex
                    connection.execute(
                        "INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner,rule_key) VALUES(?,?,?,?,?,?,?)",
                        (task_id, lead["id"], title, due_date, "Avoin", lead.get("owner") or actor, rule_key),
                    )
                    if not str(lead.get("task") or "").strip():
                        connection.execute(
                            "UPDATE local_crm_leads SET task=?,due_date=?,updated_at=? WHERE id=? AND organization_id=?",
                            (title, due_date, now, lead["id"], organization_id),
                        )
                    created.append({"id": task_id, "customer_id": lead["id"], "title": title, "due_date": due_date, "rule": rule_key})
        return {"created": len(created), "tasks": created, "today": today}

    def ingest_notetaker_event(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "notetaker") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "notetaker")
        provider, event_id, customer_id, summary, payload_hash = _notetaker_event(payload)
        with self.store.transaction() as connection:
            if not connection.execute(
                "SELECT 1 FROM local_crm_leads WHERE id=? AND organization_id=?", (customer_id, organization_id)
            ).fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            existing = connection.execute(
                "SELECT id FROM local_crm_webhook_events WHERE provider=? AND event_id=? AND organization_id=?",
                (provider, event_id, organization_id),
            ).fetchone()
            if existing:
                return {"accepted": True, "duplicate": True, "event_id": event_id}
            now = time.time()
            connection.execute(
                "INSERT INTO local_crm_webhook_events(id,provider,event_id,organization_id,payload_hash,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, provider, event_id, organization_id, payload_hash, now),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Notetaker", summary, actor, now),
            )
        return {"accepted": True, "duplicate": False, "event_id": event_id}

    def book_customer(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, str]:
        slot = str(payload.get("slot", "")).strip()
        if not slot:
            raise OssiRepositoryError("Valitse Teams-aika")
        summary = f"Teams-tapaaminen vahvistettu: {slot}"
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            if not connection.execute(
                "SELECT 1 FROM local_crm_leads WHERE id=? AND organization_id=?", (customer_id, organization_id)
            ).fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            now = time.time()
            connection.execute(
                "UPDATE local_crm_leads SET stage='Varaus tehty',task=?,updated_at=? WHERE id=? AND organization_id=?",
                (summary, now, customer_id, organization_id),
            )
            connection.execute(
                "INSERT INTO local_crm_tasks(id,lead_id,title,due_date,status,owner,provider,external_id,meeting_url) VALUES(?,?,?,?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, summary, payload.get("due_date", ""),
                 "Avoin", payload.get("owner", actor), payload.get("provider", "local"),
                 payload.get("external_event_id", ""), payload.get("meeting_url", "")),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Tapaaminen", summary, actor, now),
            )
        return {"stage": "Varaus tehty", "task": summary}

    def _customer_for_draft(self, connection, customer_id: str, organization_id: str):
        customer = connection.execute(
            "SELECT id,name,contact,email FROM local_crm_leads WHERE id=? AND organization_id=?",
            (customer_id, organization_id),
        ).fetchone()
        if not customer:
            raise OssiRepositoryError("Liidiä ei löydy", 404)
        return dict(customer)

    def list_email_drafts(self, customer_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            self._customer_for_draft(connection, customer_id, organization_id)
            return [dict(row) for row in connection.execute(
                "SELECT * FROM local_crm_email_drafts WHERE lead_id=? AND organization_id=? ORDER BY updated_at DESC",
                (customer_id, organization_id),
            )]

    def create_email_draft(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        draft_id, now = uuid.uuid4().hex, time.time()
        with self.store.transaction() as connection:
            customer = self._customer_for_draft(connection, customer_id, organization_id)
            subject, body = _draft_content(payload, customer)
            draft = {
                "id": draft_id, "lead_id": customer_id, "organization_id": organization_id,
                "to_email": customer["email"], "subject": subject, "body": body,
                "status": "draft", "created_by": actor, "approved_by": "", "sent_by": "",
                "created_at": now, "updated_at": now,
            }
            connection.execute(
                "INSERT INTO local_crm_email_drafts(id,lead_id,organization_id,to_email,subject,body,status,created_by,approved_by,sent_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                tuple(draft.values()),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnos luotiin", actor, now),
            )
        return draft

    def update_email_draft(self, customer_id: str, draft_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            self._customer_for_draft(connection, customer_id, organization_id)
            current = connection.execute(
                "SELECT * FROM local_crm_email_drafts WHERE id=? AND lead_id=? AND organization_id=?",
                (draft_id, customer_id, organization_id),
            ).fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] != "draft":
                raise OssiRepositoryError("Hyväksyttyä luonnosta ei voi enää muokata")
            subject, body = _draft_content({"subject": payload.get("subject", current["subject"]), "body": payload.get("body", current["body"])}, dict(current) | {"email": current["to_email"]})
            now = time.time()
            connection.execute(
                "UPDATE local_crm_email_drafts SET subject=?,body=?,updated_at=? WHERE id=? AND lead_id=? AND organization_id=?",
                (subject, body, now, draft_id, customer_id, organization_id),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnosta muokattiin", actor, now),
            )
            updated = connection.execute("SELECT * FROM local_crm_email_drafts WHERE id=?", (draft_id,)).fetchone()
        return dict(updated)

    def approve_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            self._customer_for_draft(connection, customer_id, organization_id)
            current = connection.execute(
                "SELECT * FROM local_crm_email_drafts WHERE id=? AND lead_id=? AND organization_id=?",
                (draft_id, customer_id, organization_id),
            ).fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] == "approved":
                return dict(current)
            now = time.time()
            connection.execute(
                "UPDATE local_crm_email_drafts SET status='approved',approved_by=?,updated_at=? WHERE id=? AND lead_id=? AND organization_id=?",
                (actor, now, draft_id, customer_id, organization_id),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnos hyväksyttiin", actor, now),
            )
            approved = connection.execute("SELECT * FROM local_crm_email_drafts WHERE id=?", (draft_id,)).fetchone()
        return dict(approved)

    def get_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        with self.store.connection() as connection:
            self._customer_for_draft(connection, customer_id, organization_id)
            draft = connection.execute(
                "SELECT * FROM local_crm_email_drafts WHERE id=? AND lead_id=? AND organization_id=?",
                (draft_id, customer_id, organization_id),
            ).fetchone()
        if not draft:
            raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
        return dict(draft)

    def mark_email_draft_sent(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.store.transaction() as connection:
            self._customer_for_draft(connection, customer_id, organization_id)
            current = connection.execute(
                "SELECT * FROM local_crm_email_drafts WHERE id=? AND lead_id=? AND organization_id=?",
                (draft_id, customer_id, organization_id),
            ).fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] == "sent":
                return dict(current)
            if current["status"] != "approved":
                raise OssiRepositoryError("Sähköpostiluonnos pitää hyväksyä ennen lähetystä")
            now = time.time()
            connection.execute(
                "UPDATE local_crm_email_drafts SET status='sent',sent_by=?,updated_at=? WHERE id=? AND lead_id=? AND organization_id=?",
                (actor, now, draft_id, customer_id, organization_id),
            )
            connection.execute(
                "INSERT INTO local_crm_activities(id,lead_id,type,summary,actor,created_at) VALUES(?,?,?,?,?,?)",
                (uuid.uuid4().hex, customer_id, "Sähköposti", "Hyväksytty sähköpostiluonnos lähetettiin", actor, now),
            )
            sent = connection.execute("SELECT * FROM local_crm_email_drafts WHERE id=?", (draft_id,)).fetchone()
        return dict(sent)


class PostgresOssiCustomerRepository:
    """PostgreSQL implementation selected with ``OSSI_DATABASE_URL``."""

    def __init__(self, database_url: str):
        self.database_url = database_url
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as error:
            raise RuntimeError("OSSI_DATABASE_URL requires the psycopg package") from error
        self._connect = lambda: psycopg.connect(database_url, row_factory=dict_row)
        self.ensure_schema()

    @contextmanager
    def transaction(self):
        with self._connect() as connection:
            with connection.cursor() as cursor:
                yield cursor
            connection.commit()

    def ensure_schema(self):
        with self.transaction() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ossi_customers (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, domain TEXT DEFAULT '',
                    area TEXT DEFAULT '', country TEXT DEFAULT '', segment TEXT DEFAULT '',
                    icp_status TEXT DEFAULT '', revenue TEXT DEFAULT '', software_used TEXT DEFAULT '', contact TEXT DEFAULT '',
                    role TEXT DEFAULT '', phone TEXT DEFAULT '', email TEXT DEFAULT '',
                    source TEXT DEFAULT '', source_url TEXT DEFAULT '', external_id TEXT DEFAULT '', stage TEXT DEFAULT 'Varaamaton',
                    priority TEXT DEFAULT 'Normaali', owner TEXT DEFAULT '',
                    task TEXT DEFAULT '', due_date TEXT DEFAULT '', notes TEXT DEFAULT '', pain_points TEXT DEFAULT '',
                    pilot_status TEXT DEFAULT 'Ei pilottia', pilot_start_date TEXT DEFAULT '', pilot_end_date TEXT DEFAULT '',
                    pilot_data_status TEXT DEFAULT 'Ei pyydetty', pilot_notes TEXT DEFAULT '',
                    done INTEGER DEFAULT 0, organization_id TEXT NOT NULL DEFAULT 'panmentis-demo',
                    created_at DOUBLE PRECISION NOT NULL,
                    updated_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ossi_activities (
                    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
                    type TEXT, summary TEXT, actor TEXT, created_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ossi_tasks (
                    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
                    title TEXT, due_date TEXT, status TEXT, owner TEXT,
                    provider TEXT DEFAULT 'local', external_id TEXT DEFAULT '', meeting_url TEXT DEFAULT '', rule_key TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS ossi_email_drafts (
                    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
                    organization_id TEXT NOT NULL DEFAULT 'panmentis-demo', to_email TEXT NOT NULL,
                    subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
                    created_by TEXT NOT NULL, approved_by TEXT DEFAULT '', sent_by TEXT DEFAULT '',
                    created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ossi_webhook_events (
                    id TEXT PRIMARY KEY, provider TEXT NOT NULL, event_id TEXT NOT NULL,
                    organization_id TEXT NOT NULL, payload_hash TEXT NOT NULL,
                    created_at DOUBLE PRECISION NOT NULL,
                    UNIQUE(provider, event_id, organization_id)
                );
                CREATE TABLE IF NOT EXISTS ossi_configurations (
                    organization_id TEXT PRIMARY KEY,
                    config_json TEXT NOT NULL,
                    updated_by TEXT NOT NULL,
                    updated_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ossi_configuration_events (
                    id TEXT PRIMARY KEY,
                    organization_id TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    created_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ossi_team_members (
                    id TEXT PRIMARY KEY,
                    organization_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT DEFAULT '',
                    role TEXT NOT NULL DEFAULT 'member',
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at DOUBLE PRECISION NOT NULL,
                    updated_at DOUBLE PRECISION NOT NULL,
                    UNIQUE(organization_id, user_id)
                );
            """)
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS external_id TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pain_points TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS country TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS icp_status TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS revenue TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS software_used TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_status TEXT DEFAULT 'Ei pilottia'")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_start_date TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_end_date TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_data_status TEXT DEFAULT 'Ei pyydetty'")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_notes TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS organization_id TEXT NOT NULL DEFAULT 'panmentis-demo'")
            cursor.execute("ALTER TABLE ossi_email_drafts ADD COLUMN IF NOT EXISTS sent_by TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS provider TEXT DEFAULT 'local'")
            cursor.execute("ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS external_id TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS meeting_url TEXT DEFAULT ''")
            cursor.execute("ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS rule_key TEXT DEFAULT ''")
            cursor.execute("UPDATE ossi_customers SET organization_id='panmentis-demo' WHERE organization_id IS NULL OR organization_id=''")

    def get_configuration(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT config_json FROM ossi_configurations WHERE organization_id=%s", (organization_id,))
                row = cursor.fetchone()
        if not row:
            return public_ossi_configuration()
        try:
            return validate_ossi_configuration(json.loads(row["config_json"]))
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise OssiRepositoryError("Ossi-konfiguraatio on virheellinen", 500) from error

    def update_configuration(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        try:
            base = self.get_configuration(organization_id)
            configuration = validate_ossi_configuration(payload, base=base)
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise OssiRepositoryError(str(error), 400) from error
        now = time.time()
        with self.transaction() as cursor:
            cursor.execute(
                "INSERT INTO ossi_configurations(organization_id,config_json,updated_by,updated_at) VALUES(%s,%s,%s,%s) "
                "ON CONFLICT(organization_id) DO UPDATE SET config_json=EXCLUDED.config_json,updated_by=EXCLUDED.updated_by,updated_at=EXCLUDED.updated_at",
                (organization_id, json.dumps(configuration, ensure_ascii=False), actor, now),
            )
            cursor.execute(
                "INSERT INTO ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(%s,%s,%s,%s,%s)",
                (uuid.uuid4().hex, organization_id, actor, "Ossi-konfiguraatio päivitettiin", now),
            )
        return configuration

    def list_team_members(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM ossi_team_members WHERE organization_id=%s ORDER BY display_name,user_id", (organization_id,))
                return [dict(row) for row in cursor.fetchall()]

    def get_team_member_role(self, user_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> str | None:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT role FROM ossi_team_members WHERE organization_id=%s AND user_id=%s AND active=1", (organization_id, str(user_id).strip()))
                row = cursor.fetchone()
        return str(row["role"]).lower() if row else None

    def create_team_member(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        user_id = str(payload.get("user_id") or "").strip()
        display_name = str(payload.get("display_name") or "").strip()
        email = str(payload.get("email") or "").strip()
        role = str(payload.get("role") or "member").strip().lower()
        if not user_id or len(user_id) > 160:
            raise OssiRepositoryError("User ID puuttuu tai on liian pitkä")
        if not display_name or len(display_name) > 160:
            raise OssiRepositoryError("Nimi puuttuu tai on liian pitkä")
        if role not in TEAM_ROLES:
            raise OssiRepositoryError("Tuntematon Ossi-rooli")
        active = 1 if payload.get("active", True) else 0
        now = time.time()
        member_id = uuid.uuid4().hex
        with self.transaction() as cursor:
            cursor.execute("SELECT 1 FROM ossi_team_members WHERE organization_id=%s AND user_id=%s", (organization_id, user_id))
            if cursor.fetchone():
                raise OssiRepositoryError("Tiimin jäsen on jo lisätty", 409)
            cursor.execute(
                "INSERT INTO ossi_team_members(id,organization_id,user_id,display_name,email,role,active,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (member_id, organization_id, user_id, display_name, email, role, active, now, now),
            )
            cursor.execute(
                "INSERT INTO ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(%s,%s,%s,%s,%s)",
                (uuid.uuid4().hex, organization_id, actor, f"Tiimin jäsen lisättiin: {user_id}", now),
            )
            cursor.execute("SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM ossi_team_members WHERE id=%s", (member_id,))
            return dict(cursor.fetchone())

    def update_team_member(self, user_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        fields: dict[str, Any] = {}
        if "display_name" in payload:
            display_name = str(payload["display_name"] or "").strip()
            if not display_name or len(display_name) > 160:
                raise OssiRepositoryError("Nimi puuttuu tai on liian pitkä")
            fields["display_name"] = display_name
        if "email" in payload:
            fields["email"] = str(payload["email"] or "").strip()
        if "role" in payload:
            role = str(payload["role"] or "").strip().lower()
            if role not in TEAM_ROLES:
                raise OssiRepositoryError("Tuntematon Ossi-rooli")
            fields["role"] = role
        if "active" in payload:
            if not isinstance(payload["active"], bool):
                raise OssiRepositoryError("active-kentän pitää olla boolean")
            fields["active"] = 1 if payload["active"] else 0
        if not fields:
            raise OssiRepositoryError("Ei muutettavia tiimikenttiä")
        now = time.time()
        with self.transaction() as cursor:
            cursor.execute("SELECT 1 FROM ossi_team_members WHERE organization_id=%s AND user_id=%s", (organization_id, user_id))
            if not cursor.fetchone():
                raise OssiRepositoryError("Tiimin jäsentä ei löydy", 404)
            sets = ",".join(f"{key}=%s" for key in fields)
            cursor.execute(
                f"UPDATE ossi_team_members SET {sets},updated_at=%s WHERE organization_id=%s AND user_id=%s",
                (*fields.values(), now, organization_id, user_id),
            )
            cursor.execute(
                "INSERT INTO ossi_configuration_events(id,organization_id,actor,summary,created_at) VALUES(%s,%s,%s,%s,%s)",
                (uuid.uuid4().hex, organization_id, actor, f"Tiimin jäsen päivitettiin: {user_id}", now),
            )
            cursor.execute("SELECT id,user_id,display_name,email,role,active,created_at,updated_at FROM ossi_team_members WHERE organization_id=%s AND user_id=%s", (organization_id, user_id))
            return dict(cursor.fetchone())

    def list_customers(self, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM ossi_customers WHERE organization_id=%s ORDER BY updated_at DESC", (organization_id,))
                customers = [dict(customer) for customer in cursor.fetchall()]
                for customer in customers:
                    _decorate_customer(customer)
                    cursor.execute("SELECT * FROM ossi_activities WHERE customer_id=%s ORDER BY created_at DESC", (customer["id"],))
                    customer["activities"] = [dict(activity) for activity in cursor.fetchall()]
                    cursor.execute("SELECT * FROM ossi_tasks WHERE customer_id=%s ORDER BY due_date", (customer["id"],))
                    customer["tasks"] = [dict(task) for task in cursor.fetchall()]
        return customers

    def create_customer(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> str:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise OssiRepositoryError("Yrityksen nimi puuttuu")
        customer_id, now = str(uuid.uuid4()), time.time()
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            cursor.execute(
                "INSERT INTO ossi_customers(id,name,domain,area,country,segment,icp_status,revenue,software_used,contact,role,phone,email,source,source_url,external_id,stage,priority,owner,task,due_date,notes,pain_points,pilot_status,pilot_start_date,pilot_end_date,pilot_data_status,pilot_notes,done,organization_id,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (customer_id, name, payload.get("domain", ""), payload.get("area", ""), payload.get("country", ""),
                 payload.get("segment", ""), payload.get("icp_status", ""), payload.get("revenue", ""), payload.get("software_used", ""),
                 payload.get("contact", ""), payload.get("role", ""), payload.get("phone", ""), payload.get("email", ""),
                 payload.get("source", payload.get("lead_source", "Manuaalinen")), payload.get("source_url", ""), payload.get("external_id", payload.get("notion_page_id", "")),
                 payload.get("stage", "Varaamaton"), payload.get("priority", "Normaali"), payload.get("owner", payload.get("account_owner", "")),
                 payload.get("task", payload.get("next_action", "")), payload.get("due_date", payload.get("next_follow_up", "")), payload.get("notes", ""), payload.get("pain_points", ""),
                 payload.get("pilot_status", "Ei pilottia"), payload.get("pilot_start_date", ""), payload.get("pilot_end_date", ""), payload.get("pilot_data_status", "Ei pyydetty"), payload.get("pilot_notes", ""),
                 0, organization_id, now, now),
            )
            cursor.execute(
                "INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)",
                (uuid.uuid4().hex, customer_id, "Luonti", "Yritys lisättiin Ossi CRM:ään", actor, now),
            )
        return customer_id

    def import_customers(self, rows: list[dict[str, Any]], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> list[str]:
        if not rows:
            raise OssiRepositoryError("Supply a non-empty leads array")
        if len(rows) > 500:
            raise OssiRepositoryError("Import is limited to 500 leads", 413)
        created, now = [], time.time()
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            for row in rows:
                if not isinstance(row, dict) or not str(row.get("name", "")).strip():
                    continue
                customer_id = str(uuid.uuid4())
                created.append(customer_id)
                cursor.execute(
                    "INSERT INTO ossi_customers(id,name,domain,area,country,segment,icp_status,revenue,software_used,contact,role,phone,email,source,source_url,external_id,stage,priority,owner,task,due_date,notes,pain_points,pilot_status,pilot_start_date,pilot_end_date,pilot_data_status,pilot_notes,done,organization_id,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (customer_id, str(row["name"]).strip(), row.get("domain", ""), row.get("area", ""), row.get("country", ""),
                     row.get("segment", ""), row.get("icp_status", ""), row.get("revenue", ""), row.get("software_used", ""), row.get("contact", ""),
                     row.get("role", ""), row.get("phone", ""), row.get("email", ""), row.get("source", row.get("lead_source", "CSV-tuonti")), row.get("source_url", ""),
                     row.get("external_id", row.get("notion_page_id", "")), row.get("stage", "Varaamaton"), row.get("priority", "Normaali"), row.get("owner", row.get("account_owner", "")),
                     row.get("task", row.get("next_action", "")), row.get("due_date", row.get("next_follow_up", "")), row.get("notes", ""), row.get("pain_points", ""),
                     row.get("pilot_status", "Ei pilottia"), row.get("pilot_start_date", ""), row.get("pilot_end_date", ""), row.get("pilot_data_status", "Ei pyydetty"), row.get("pilot_notes", ""),
                     0, organization_id, now, now),
                )
                cursor.execute(
                    "INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)",
                    (uuid.uuid4().hex, customer_id, "Import", "Yritys tuotiin Ossi CRM:ään", actor, now),
                )
        return created

    def update_customer(self, customer_id: str, patch: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        normalized = _normalize_patch(patch)
        fields = {key: value for key, value in normalized.items() if key in {"name", "stage", "owner", "priority", "task", "due_date", "done", "notes", "pain_points", "source_url", "external_id", "source", "domain", "area", "country", "segment", "icp_status", "revenue", "software_used", "contact", "role", "phone", "email", "pilot_status", "pilot_start_date", "pilot_end_date", "pilot_data_status", "pilot_notes"}}
        if not fields:
            raise OssiRepositoryError("Ei muutettavia kenttiä")
        with self.transaction() as cursor:
            cursor.execute("SELECT owner FROM ossi_customers WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
            before = cursor.fetchone()
            if not before:
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            sets = ",".join(f"{key}=%s" for key in fields)
            cursor.execute(f"UPDATE ossi_customers SET {sets},updated_at=%s WHERE id=%s AND organization_id=%s", (*fields.values(), time.time(), customer_id, organization_id))
            if fields.get("owner") and not before["owner"]:
                cursor.execute("UPDATE ossi_customers SET stage='Työstettävä' WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Muutos", "Liiditietoja päivitettiin", actor, time.time()))

    def add_activity(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> None:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            cursor.execute("SELECT 1 FROM ossi_customers WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
            if not cursor.fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            now = time.time()
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, payload.get("type", "Muistiinpano"), payload.get("summary", ""), actor, now))
            if payload.get("stage"):
                cursor.execute("UPDATE ossi_customers SET stage=%s,updated_at=%s WHERE id=%s AND organization_id=%s", (payload["stage"], now, customer_id, organization_id))

    def run_follow_up_rules(self, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system", today: str | None = None) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        today = today or date.today().isoformat()
        date.fromisoformat(today)
        configuration = self.get_configuration(organization_id)
        follow_up_days = {stage["label"]: stage["follow_up_days"] for stage in configuration["stages"]}
        terminal_stages = {stage["label"] for stage in configuration["stages"] if stage.get("terminal")}
        proposal_stages = {stage["label"] for stage in configuration["stages"] if stage.get("key") == "proposal"}
        now = time.time()
        created: list[dict[str, Any]] = []
        with self.transaction() as cursor:
            cursor.execute("SELECT * FROM ossi_customers WHERE organization_id=%s ORDER BY updated_at DESC", (organization_id,))
            leads = [dict(row) for row in cursor.fetchall()]
            for lead in leads:
                stage = str(lead.get("stage") or "Varaamaton")
                if stage in terminal_stages:
                    continue
                candidates: list[str] = []
                if stage in follow_up_days and not str(lead.get("task") or "").strip():
                    candidates.append("new-lead")
                if stage in proposal_stages:
                    candidates.append("proposal-review")
                cursor.execute("SELECT MAX(created_at) AS created_at FROM ossi_activities WHERE customer_id=%s", (lead["id"],))
                last_activity = cursor.fetchone()["created_at"]
                if last_activity and float(last_activity) <= now - 14 * 86400:
                    candidates.append("inactive-open")
                for rule_key in candidates:
                    cursor.execute("SELECT 1 FROM ossi_tasks WHERE customer_id=%s AND rule_key=%s AND status='Avoin' LIMIT 1", (lead["id"], rule_key))
                    if cursor.fetchone():
                        continue
                    title, due_date = _rule_task(rule_key, lead, today, follow_up_days)
                    task_id = uuid.uuid4().hex
                    cursor.execute(
                        "INSERT INTO ossi_tasks(id,customer_id,title,due_date,status,owner,rule_key) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                        (task_id, lead["id"], title, due_date, "Avoin", lead.get("owner") or actor, rule_key),
                    )
                    if not str(lead.get("task") or "").strip():
                        cursor.execute(
                            "UPDATE ossi_customers SET task=%s,due_date=%s,updated_at=%s WHERE id=%s AND organization_id=%s",
                            (title, due_date, now, lead["id"], organization_id),
                        )
                    created.append({"id": task_id, "customer_id": lead["id"], "title": title, "due_date": due_date, "rule": rule_key})
        return {"created": len(created), "tasks": created, "today": today}

    def ingest_notetaker_event(self, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "notetaker") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "notetaker")
        provider, event_id, customer_id, summary, payload_hash = _notetaker_event(payload)
        with self.transaction() as cursor:
            cursor.execute("SELECT 1 FROM ossi_customers WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
            if not cursor.fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            cursor.execute("SELECT id FROM ossi_webhook_events WHERE provider=%s AND event_id=%s AND organization_id=%s", (provider, event_id, organization_id))
            if cursor.fetchone():
                return {"accepted": True, "duplicate": True, "event_id": event_id}
            now = time.time()
            cursor.execute("INSERT INTO ossi_webhook_events(id,provider,event_id,organization_id,payload_hash,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, provider, event_id, organization_id, payload_hash, now))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Notetaker", summary, actor, now))
        return {"accepted": True, "duplicate": False, "event_id": event_id}

    def book_customer(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, str]:
        slot = str(payload.get("slot", "")).strip()
        if not slot:
            raise OssiRepositoryError("Valitse Teams-aika")
        summary, now = f"Teams-tapaaminen vahvistettu: {slot}", time.time()
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            cursor.execute("SELECT 1 FROM ossi_customers WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
            if not cursor.fetchone():
                raise OssiRepositoryError("Liidiä ei löydy", 404)
            cursor.execute("UPDATE ossi_customers SET stage='Varaus tehty',task=%s,updated_at=%s WHERE id=%s AND organization_id=%s", (summary, now, customer_id, organization_id))
            cursor.execute("INSERT INTO ossi_tasks(id,customer_id,title,due_date,status,owner,provider,external_id,meeting_url) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, summary, payload.get("due_date", ""), "Avoin", payload.get("owner", actor), payload.get("provider", "local"), payload.get("external_event_id", ""), payload.get("meeting_url", "")))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Tapaaminen", summary, actor, now))
        return {"stage": "Varaus tehty", "task": summary}

    def _customer_for_draft(self, cursor, customer_id: str, organization_id: str):
        cursor.execute("SELECT id,name,contact,email FROM ossi_customers WHERE id=%s AND organization_id=%s", (customer_id, organization_id))
        customer = cursor.fetchone()
        if not customer:
            raise OssiRepositoryError("Liidiä ei löydy", 404)
        return dict(customer)

    def list_email_drafts(self, customer_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> list[dict[str, Any]]:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                self._customer_for_draft(cursor, customer_id, organization_id)
                cursor.execute("SELECT * FROM ossi_email_drafts WHERE customer_id=%s AND organization_id=%s ORDER BY updated_at DESC", (customer_id, organization_id))
                return [dict(row) for row in cursor.fetchall()]

    def create_email_draft(self, customer_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        draft_id, now = uuid.uuid4().hex, time.time()
        with self.transaction() as cursor:
            customer = self._customer_for_draft(cursor, customer_id, organization_id)
            subject, body = _draft_content(payload, customer)
            draft = {
                "id": draft_id, "customer_id": customer_id, "organization_id": organization_id,
                "to_email": customer["email"], "subject": subject, "body": body,
                "status": "draft", "created_by": actor, "approved_by": "", "sent_by": "",
                "created_at": now, "updated_at": now,
            }
            cursor.execute("INSERT INTO ossi_email_drafts(id,customer_id,organization_id,to_email,subject,body,status,created_by,approved_by,sent_by,created_at,updated_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", tuple(draft.values()))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnos luotiin", actor, now))
        return draft

    def update_email_draft(self, customer_id: str, draft_id: str, payload: dict[str, Any], organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            self._customer_for_draft(cursor, customer_id, organization_id)
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s AND customer_id=%s AND organization_id=%s", (draft_id, customer_id, organization_id))
            current = cursor.fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] != "draft":
                raise OssiRepositoryError("Hyväksyttyä luonnosta ei voi enää muokata")
            subject, body = _draft_content({"subject": payload.get("subject", current["subject"]), "body": payload.get("body", current["body"])}, dict(current) | {"email": current["to_email"]})
            now = time.time()
            cursor.execute("UPDATE ossi_email_drafts SET subject=%s,body=%s,updated_at=%s WHERE id=%s AND customer_id=%s AND organization_id=%s", (subject, body, now, draft_id, customer_id, organization_id))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnosta muokattiin", actor, now))
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s", (draft_id,))
            return dict(cursor.fetchone())

    def get_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID) -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        with self._connect() as connection:
            with connection.cursor() as cursor:
                self._customer_for_draft(cursor, customer_id, organization_id)
                cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s AND customer_id=%s AND organization_id=%s", (draft_id, customer_id, organization_id))
                draft = cursor.fetchone()
        if not draft:
            raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
        return dict(draft)

    def mark_email_draft_sent(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            self._customer_for_draft(cursor, customer_id, organization_id)
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s AND customer_id=%s AND organization_id=%s", (draft_id, customer_id, organization_id))
            current = cursor.fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] == "sent":
                return dict(current)
            if current["status"] != "approved":
                raise OssiRepositoryError("Sähköpostiluonnos pitää hyväksyä ennen lähetystä")
            now = time.time()
            cursor.execute("UPDATE ossi_email_drafts SET status='sent',sent_by=%s,updated_at=%s WHERE id=%s AND customer_id=%s AND organization_id=%s", (actor, now, draft_id, customer_id, organization_id))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Sähköposti", "Hyväksytty sähköpostiluonnos lähetettiin", actor, now))
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s", (draft_id,))
            return dict(cursor.fetchone())

    def approve_email_draft(self, customer_id: str, draft_id: str, organization_id: str = DEFAULT_ORGANIZATION_ID, actor: str = "system") -> dict[str, Any]:
        organization_id = _organization_id(organization_id)
        actor = str(actor or "system")
        with self.transaction() as cursor:
            self._customer_for_draft(cursor, customer_id, organization_id)
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s AND customer_id=%s AND organization_id=%s", (draft_id, customer_id, organization_id))
            current = cursor.fetchone()
            if not current:
                raise OssiRepositoryError("Sähköpostiluonnosta ei löydy", 404)
            if current["status"] == "approved":
                return dict(current)
            now = time.time()
            cursor.execute("UPDATE ossi_email_drafts SET status='approved',approved_by=%s,updated_at=%s WHERE id=%s AND customer_id=%s AND organization_id=%s", (actor, now, draft_id, customer_id, organization_id))
            cursor.execute("INSERT INTO ossi_activities(id,customer_id,type,summary,actor,created_at) VALUES(%s,%s,%s,%s,%s,%s)", (uuid.uuid4().hex, customer_id, "Sähköpostiluonnos", "Sähköpostiluonnos hyväksyttiin", actor, now))
            cursor.execute("SELECT * FROM ossi_email_drafts WHERE id=%s", (draft_id,))
            return dict(cursor.fetchone())
