"""Public Ossi business configuration.

This is deliberately limited to the configuration the client needs to render
the Ossi workspace. Secrets, connector credentials, and tenant-specific data
remain server-side and are never included in this contract.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


OSSI_CONFIGURATION = {
    "version": "v1",
    "name": "Ossi Customer CRM",
    "launch_definition": "A function is launched when it is operational, tested, documented, and used for live work.",
    "functions": [
        {
            "key": "account-contact-crm",
            "label": "Account- ja kontakt CRM",
            "summary": "Yritykset, yhteyshenkilöt, roolit, ICP-tiedot, kipupisteet ja omistajuus samassa asiakastietueessa.",
            "status": "mvp",
            "modules": ["customers"],
            "launch_criteria": "Myynti voi luoda, tuoda, hakea ja päivittää yritys- ja kontaktitiedot.",
        },
        {
            "key": "outreach-activity",
            "label": "Outreach ja aktiviteetit",
            "summary": "Puhelut, sähköpostiluonnokset, Teams-tapaamiset, notetaker-tapahtumat ja seurannat yhdellä aikajanalla.",
            "status": "mvp",
            "modules": ["sales"],
            "launch_criteria": "Jokainen yhteydenotto kirjautuu toiminnoksi ja seuraava tehtävä on näkyvissä.",
        },
        {
            "key": "qualification-pipeline",
            "label": "Kvalifiointi ja myyntiputki",
            "summary": "ICP-arvio, vastaväitteet, myyntivaiheet, seuraavat askeleet ja putken arvo ohjaavat priorisointia.",
            "status": "mvp",
            "modules": ["sales", "reports"],
            "launch_criteria": "Myynti voi luokitella tilin, siirtää sitä vaiheesta toiseen ja nähdä omistajakohtaisen putken.",
        },
        {
            "key": "pilot-tracking",
            "label": "Pilotit ja käyttöönotto",
            "summary": "Pilottiehdotus, allekirjoitettu pilotti, asiakasdatan toimitus, toteutustehtävät ja siirtyminen jatkuvaan sopimukseen.",
            "status": "partial",
            "modules": ["sales", "customers"],
            "launch_criteria": "Pilotti voidaan seurata tarjouksesta toimitukseen ja konversioon ilman erillistä taulukkoa.",
        },
        {
            "key": "analytics-reporting",
            "label": "Analytiikka ja raportointi",
            "summary": "Kontaktit, puhelut, yhteydet, sähköpostit, tapaamiset, pilotit, konversiot, putken arvo ja liikevaihto.",
            "status": "mvp",
            "modules": ["reports"],
            "launch_criteria": "Johto saa toistettavan tilannekuvan ja perjantairaportin samoista lähdetiedoista.",
        },
    ],
    "fields": [
        {"key": "name", "label": "Yritys", "type": "text", "required": True, "purpose": "Primary company name."},
        {"key": "domain", "label": "Verkkotunnus", "type": "text", "required": False, "purpose": "Company website domain."},
        {"key": "area", "label": "Alue", "type": "text", "required": False, "purpose": "Geographic sales territory."},
        {"key": "country", "label": "Maa", "type": "text", "required": False, "purpose": "Country used for territory and reporting."},
        {"key": "segment", "label": "Segmentti", "type": "select", "required": False, "purpose": "Groups companies for targeting and reporting.", "options": ["Rakentaminen", "Kiinteistöt", "Teollisuus", "Talotekniikka", "Asuminen", "Muu"]},
        {"key": "icp_status", "label": "ICP-status", "type": "select", "required": False, "purpose": "Records whether the account fits the Panmentis ideal customer profile.", "options": ["Ei arvioitu", "Kyllä", "Ehkä", "Ei"]},
        {"key": "revenue", "label": "Liikevaihto", "type": "text", "required": False, "purpose": "Optional company revenue context for qualification."},
        {"key": "software_used", "label": "Käytössä oleva ohjelmisto", "type": "text", "required": False, "purpose": "Current software used by the account."},
        {"key": "buying_signal", "label": "Ostosignaali", "type": "text", "required": False, "purpose": "Observed signal of buying intent."},
        {"key": "opportunity_value", "label": "Myyntimahdollisuuden arvo", "type": "number", "required": False, "purpose": "Estimated value of the open opportunity in euros."},
        {"key": "expected_close_date", "label": "Arvioitu sulkeutumispäivä", "type": "date", "required": False, "purpose": "Expected opportunity close date."},
        {"key": "lost_reason", "label": "Häviön syy", "type": "text", "required": False, "purpose": "Reason recorded when an opportunity is lost."},
        {"key": "contact", "label": "Yhteyshenkilö", "type": "text", "required": False, "purpose": "Primary contact person."},
        {"key": "role", "label": "Rooli", "type": "text", "required": False, "purpose": "Contact's role or title."},
        {"key": "phone", "label": "Puhelin", "type": "text", "required": False, "purpose": "Direct contact phone number."},
        {"key": "email", "label": "Sähköposti", "type": "text", "required": False, "purpose": "Contact email address."},
        {"key": "pain_points", "label": "Kipupisteet", "type": "text", "required": False, "purpose": "Customer problems and desired outcomes."},
        {"key": "notes", "label": "Muistiinpanot", "type": "text", "required": False, "purpose": "Internal context and call notes for the team."},
        {"key": "priority", "label": "Prioriteetti", "type": "select", "required": True, "purpose": "Controls sales focus.", "options": ["Matala", "Normaali", "Korkea", "Strateginen"]},
        {"key": "source", "label": "Lähde", "type": "select", "required": False, "purpose": "Measures acquisition and prospecting sources.", "options": ["Suositus", "Verkkosivu", "LinkedIn", "Tapahtuma", "Panmentis ICP", "Muu"]},
        {"key": "pilot_status", "label": "Pilotin tila", "type": "select", "required": False, "purpose": "Tracks pilot progress from proposal to recurring agreement.", "options": ["Ei pilottia", "Ehdotus", "Hyväksytty", "Data vastaanotettu", "Käynnissä", "Valmis", "Muunnettu jatkuvaksi", "Ei jatkoon"]},
        {"key": "pilot_agreement_status", "label": "Pilotin sopimus", "type": "select", "required": False, "purpose": "Tracks proposal and signature separately from delivery progress.", "options": ["Ei ehdotettu", "Ehdotus", "Lähetetty", "Allekirjoitettu", "Ei hyväksytty"]},
        {"key": "pilot_start_date", "label": "Pilotin aloitus", "type": "date", "required": False, "purpose": "Pilot start date for implementation planning."},
        {"key": "pilot_end_date", "label": "Pilotin päättyminen", "type": "date", "required": False, "purpose": "Pilot target end date for conversion review."},
        {"key": "pilot_data_status", "label": "Asiakasdatan tila", "type": "select", "required": False, "purpose": "Tracks delivery and readiness of customer data for a pilot.", "options": ["Ei pyydetty", "Odottaa", "Vastaanotettu", "Tarkistettu"]},
        {"key": "pilot_responsibilities", "label": "Pilotin vastuut", "type": "text", "required": False, "purpose": "Records named customer and Panmentis responsibilities."},
        {"key": "pilot_results", "label": "Pilotin tulokset", "type": "text", "required": False, "purpose": "Records measurable pilot outcomes and evidence."},
        {"key": "pilot_feedback", "label": "Asiakaspalaute pilotista", "type": "text", "required": False, "purpose": "Records customer feedback and open concerns."},
        {"key": "pilot_conversion_decision", "label": "Pilotin päätös", "type": "select", "required": False, "purpose": "Records the decision to convert, extend, close, or keep the decision open.", "options": ["Avoin", "Muunna asiakkaaksi", "Jatka pilottia", "Sulje"]},
        {"key": "pilot_notes", "label": "Pilotin muistiinpanot", "type": "text", "required": False, "purpose": "Implementation notes, risks, and conversion context."},
        {"key": "task", "label": "Seuraava tehtävä", "type": "text", "required": False, "purpose": "The next concrete customer action."},
        {"key": "due_date", "label": "Seuraava seuranta", "type": "date", "required": False, "purpose": "Drives overdue follow-up reporting and routines."},
        {"key": "owner", "label": "Omistaja", "type": "person", "required": False, "purpose": "Person responsible for the relationship."},
        {"key": "source_url", "label": "Lähde-URL", "type": "url", "required": False, "purpose": "Originating prospect or research link."},
    ],
    "stages": [
        {"key": "unassigned", "label": "Varaamaton", "follow_up_days": 1},
        {"key": "working", "label": "Työstettävä", "follow_up_days": 2},
        {"key": "answered", "label": "Vastasi", "follow_up_days": 3},
        {"key": "no-answer", "label": "Ei vastausta", "follow_up_days": 1},
        {"key": "later", "label": "Palaa myöhemmin", "follow_up_days": 7},
        {"key": "qualified", "label": "Kvalifioitu", "follow_up_days": 3},
        {"key": "meeting", "label": "Tapaaminen sovittu", "follow_up_days": 2},
        {"key": "proposal", "label": "Tarjous", "follow_up_days": 5},
        {"key": "pilot", "label": "Pilotti", "follow_up_days": 5},
        {"key": "legacy-proposal", "label": "Tarjous / pilotti", "follow_up_days": 5},
        {"key": "legacy-booked", "label": "Varaus tehty", "follow_up_days": 2},
        {"key": "won", "label": "Asiakas", "follow_up_days": 0, "terminal": "won"},
        {"key": "not-interested", "label": "Ei kiinnostunut", "follow_up_days": 0, "terminal": "lost"},
    ],
    "follow_up_rules": [
        {"key": "new-lead", "when": "A company enters Varaamaton or Työstettävä", "action": "Create a follow-up task due in one or two business days.", "owner": "record_owner"},
        {"key": "overdue", "when": "Seuraava seuranta is before today and the stage is not terminal", "action": "Show the record in the Overdue follow-ups report and notify the owner.", "owner": "record_owner"},
        {"key": "no-activity", "when": "No customer activity for 14 days in an open stage", "action": "Create a review task; never send an email automatically.", "owner": "record_owner"},
        {"key": "proposal-review", "when": "A record enters Tarjous / pilotti", "action": "Create a proposal review task due in five business days.", "owner": "record_owner"},
    ],
    "roles": {
        "admin": {"label": "Admin", "permissions": ["crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send", "admin.configure"]},
        "manager": {"label": "Manager", "permissions": ["crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve"]},
        "sales": {"label": "Sales", "permissions": ["crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send"]},
        "member": {"label": "Member", "permissions": ["crm.read", "crm.write", "assistant.use", "email.draft"]},
        "viewer": {"label": "Viewer", "permissions": ["crm.read", "reports.read"]},
    },
    "reports": [
        {"key": "pipeline", "label": "Myyntiputki", "definition": "Open records grouped by sales stage and owner."},
        {"key": "overdue-follow-ups", "label": "Myöhästyneet seurannat", "definition": "Non-terminal records whose next follow-up date is before today."},
        {"key": "inactive-open", "label": "Passiiviset avoimet asiakkaat", "definition": "Open records with no activity in the last 14 days."},
        {"key": "source-conversion", "label": "Lähteen tehokkuus", "definition": "Records grouped by source and terminal outcome."},
    ],
    "notion_column_map": {
        "Company": "name",
        "Domain": "domain",
        "Country": "country",
        "Contact": "contact",
        "Email": "email",
        "Phone": "phone",
        "Segment": "segment",
        "ICP status": "icp_status",
        "Revenue": "revenue",
        "Software used": "software_used",
        "Pain points": "pain_points",
        "Pilot status": "pilot_status",
        "Pilot agreement status": "pilot_agreement_status",
        "Pilot responsibilities": "pilot_responsibilities",
        "Pilot results": "pilot_results",
        "Pilot feedback": "pilot_feedback",
        "Pilot conversion decision": "pilot_conversion_decision",
        "Pilot start": "pilot_start_date",
        "Pilot end": "pilot_end_date",
        "Pilot data status": "pilot_data_status",
        "Pilot notes": "pilot_notes",
        "Owner": "owner",
        "Stage": "stage",
        "Next action": "task",
        "Next follow-up": "due_date",
        "Source": "source",
        "Source URL": "source_url",
    },
    "agent_instructions": [
        "Treat the Ossi CRM record as the source of truth for customer status.",
        "When asked about a customer, summarize current stage, owner, pain points, last activity, and next action.",
        "Create tasks and email drafts only when requested; never send an outbound email without explicit human approval.",
        "Do not invent customer facts. Link the source record or document for every material claim.",
        "When a follow-up is overdue, propose the smallest useful next action and identify the owner.",
    ],
    "email_approval": {
        "draft_by_default": True,
        "send_requires_explicit_approval": True,
        "permitted_approvers": ["admin", "manager", "sales"],
        "automatic_sending": False,
    },
}


_CONFIGURATION_SECTIONS = (
    "functions",
    "fields",
    "stages",
    "follow_up_rules",
    "roles",
    "reports",
    "notion_column_map",
    "agent_instructions",
    "email_approval",
)
_FIELD_TYPES = {"text", "number", "select", "date", "person", "url"}
_FUNCTION_STATUSES = {"mvp", "partial", "planned"}
_FUNCTION_KEYS = {
    "account-contact-crm",
    "outreach-activity",
    "qualification-pipeline",
    "pilot-tracking",
    "analytics-reporting",
}
_ROLE_PERMISSIONS = {
    "admin": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send", "admin.configure"},
    "manager": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve"},
    "sales": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send"},
    "member": {"crm.read", "crm.write", "assistant.use", "email.draft"},
    "viewer": {"crm.read", "reports.read"},
}


def _text(value: Any, label: str, *, required: bool = True, max_length: int = 500) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{label} is required")
    if len(value) > max_length:
        raise ValueError(f"{label} is too long")
    return value


ICP_DEFAULT = dict(icp_industry=25, icp_size=20, icp_geo=15, icp_software=15, icp_pain=15, icp_signal=10)


def score_icp(customer, weights):
    rated = [(customer[k], w) for k, w in weights.items() if customer.get(k) is not None]
    coverage = sum(w for _, w in rated)
    points = sum(v*w for v,w in rated)
    score = (40*points + coverage)//(2*coverage) if coverage else None
    return {"score": score, "coverage": coverage}


def validate_ossi_configuration(payload: dict[str, Any] | None = None, base: dict[str, Any] | None = None) -> dict:
    """Merge and validate an organization-level Ossi configuration.

    Only business configuration is accepted. Permission capabilities and the
    v1 contract version are fixed in code so an admin cannot grant a role more
    access than the API enforces.
    """

    if payload is not None and not isinstance(payload, dict):
        raise ValueError("Configuration must be a JSON object")
    merged = deepcopy(base or OSSI_CONFIGURATION)
    payload = payload or {}
    unknown = set(payload) - {"version", "name", "launch_definition", "icp_weights", *_CONFIGURATION_SECTIONS}
    if unknown:
        raise ValueError(f"Unknown configuration keys: {', '.join(sorted(unknown))}")
    if "version" in payload and payload["version"] != "v1":
        raise ValueError("Only configuration version v1 is supported")
    if "name" in payload:
        merged["name"] = _text(payload["name"], "name", max_length=120)
    if "launch_definition" in payload:
        merged["launch_definition"] = _text(payload["launch_definition"], "launch_definition", max_length=500)
    for section in _CONFIGURATION_SECTIONS:
        if section in payload:
            merged[section] = deepcopy(payload[section])

    weights = payload.get("icp_weights", merged.get("icp_weights", ICP_DEFAULT))
    if (not isinstance(weights, dict) or weights.keys() != ICP_DEFAULT.keys()
            or any(type(w) is not int or w < 0 for w in weights.values()) or sum(weights.values()) != 100):
        raise ValueError("ICP weights must be six nonnegative integers totaling 100")
    merged["icp_weights"] = dict(weights)
    functions = merged.get("functions")
    if not isinstance(functions, list) or len(functions) != 5:
        raise ValueError("functions must contain exactly five Ossi functions")
    function_keys: set[str] = set()
    for function in functions:
        if not isinstance(function, dict):
            raise ValueError("Each Ossi function must be an object")
        key = _text(function.get("key"), "function.key", max_length=80)
        if key in function_keys:
            raise ValueError(f"Duplicate function key: {key}")
        function_keys.add(key)
        if key not in _FUNCTION_KEYS:
            raise ValueError(f"Unknown Ossi function: {key}")
        function["key"] = key
        function["label"] = _text(function.get("label"), f"function {key}.label", max_length=120)
        function["summary"] = _text(function.get("summary"), f"function {key}.summary", max_length=1000)
        function["launch_criteria"] = _text(function.get("launch_criteria"), f"function {key}.launch_criteria", max_length=1000)
        status = _text(function.get("status"), f"function {key}.status", max_length=20)
        if status not in _FUNCTION_STATUSES:
            raise ValueError(f"function {key}.status must be mvp, partial, or planned")
        function["status"] = status
        modules = function.get("modules")
        if not isinstance(modules, list) or not modules or any(not isinstance(module, str) or not module.strip() for module in modules):
            raise ValueError(f"function {key}.modules must contain values")
        function["modules"] = [_text(module, f"function {key}.module", max_length=80) for module in modules]
    if function_keys != _FUNCTION_KEYS:
        raise ValueError("functions must define the five standard Ossi functions")

    fields = merged["fields"]
    if not isinstance(fields, list) or not fields:
        raise ValueError("fields must be a non-empty array")
    field_keys: set[str] = set()
    for field in fields:
        if not isinstance(field, dict):
            raise ValueError("Each field must be an object")
        key = _text(field.get("key"), "field.key", max_length=80)
        if key in field_keys:
            raise ValueError(f"Duplicate field key: {key}")
        field_keys.add(key)
        field["key"] = key
        field["label"] = _text(field.get("label"), f"field {key}.label", max_length=120)
        field["purpose"] = _text(field.get("purpose"), f"field {key}.purpose", max_length=500)
        field_type = _text(field.get("type"), f"field {key}.type", max_length=20)
        if field_type not in _FIELD_TYPES:
            raise ValueError(f"Unsupported field type: {field_type}")
        field["type"] = field_type
        if not isinstance(field.get("required"), bool):
            raise ValueError(f"field {key}.required must be boolean")
        if field_type == "select":
            options = field.get("options")
            if not isinstance(options, list) or not options or any(not isinstance(option, str) or not option.strip() for option in options):
                raise ValueError(f"field {key}.options must contain values")
            field["options"] = [_text(option, f"field {key}.option", max_length=120) for option in options]
        else:
            field.pop("options", None)
    if "name" not in field_keys:
        raise ValueError("The customer fields must include name")

    stages = merged["stages"]
    if not isinstance(stages, list) or not stages:
        raise ValueError("stages must be a non-empty array")
    stage_keys: set[str] = set()
    for stage in stages:
        if not isinstance(stage, dict):
            raise ValueError("Each stage must be an object")
        key = _text(stage.get("key"), "stage.key", max_length=80)
        if key in stage_keys:
            raise ValueError(f"Duplicate stage key: {key}")
        stage_keys.add(key)
        stage["key"] = key
        stage["label"] = _text(stage.get("label"), f"stage {key}.label", max_length=120)
        days = stage.get("follow_up_days")
        if isinstance(days, bool) or not isinstance(days, int) or days < 0 or days > 365:
            raise ValueError(f"stage {key}.follow_up_days must be an integer from 0 to 365")
        terminal = stage.get("terminal")
        if terminal is not None and terminal not in {"won", "lost"}:
            raise ValueError(f"stage {key}.terminal must be won or lost")

    rules = merged["follow_up_rules"]
    if not isinstance(rules, list):
        raise ValueError("follow_up_rules must be an array")
    rule_keys: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError("Each follow-up rule must be an object")
        key = _text(rule.get("key"), "follow_up_rule.key", max_length=80)
        if key in rule_keys:
            raise ValueError(f"Duplicate follow-up rule key: {key}")
        rule_keys.add(key)
        rule["key"] = key
        rule["when"] = _text(rule.get("when"), f"rule {key}.when", max_length=500)
        rule["action"] = _text(rule.get("action"), f"rule {key}.action", max_length=500)
        rule["owner"] = _text(rule.get("owner"), f"rule {key}.owner", max_length=80)

    roles = merged["roles"]
    if not isinstance(roles, dict) or set(roles) != set(_ROLE_PERMISSIONS):
        raise ValueError("roles must contain exactly admin, manager, sales, member, and viewer")
    for role, definition in roles.items():
        if not isinstance(definition, dict):
            raise ValueError(f"role {role} must be an object")
        definition["label"] = _text(definition.get("label"), f"role {role}.label", max_length=80)
        permissions = definition.get("permissions")
        if not isinstance(permissions, list) or set(permissions) != _ROLE_PERMISSIONS[role]:
            raise ValueError(f"role {role}.permissions are fixed by the API")

    reports = merged["reports"]
    if not isinstance(reports, list):
        raise ValueError("reports must be an array")
    report_keys: set[str] = set()
    for report in reports:
        if not isinstance(report, dict):
            raise ValueError("Each report must be an object")
        key = _text(report.get("key"), "report.key", max_length=80)
        if key in report_keys:
            raise ValueError(f"Duplicate report key: {key}")
        report_keys.add(key)
        report["key"] = key
        report["label"] = _text(report.get("label"), f"report {key}.label", max_length=120)
        report["definition"] = _text(report.get("definition"), f"report {key}.definition", max_length=500)

    mapping = merged["notion_column_map"]
    if not isinstance(mapping, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in mapping.items()):
        raise ValueError("notion_column_map must map strings to strings")
    merged["notion_column_map"] = {str(key).strip(): str(value).strip() for key, value in mapping.items()}

    instructions = merged["agent_instructions"]
    if not isinstance(instructions, list) or not instructions or any(not isinstance(item, str) or not item.strip() for item in instructions):
        raise ValueError("agent_instructions must contain at least one instruction")
    merged["agent_instructions"] = [_text(item, "agent instruction", max_length=1000) for item in instructions]

    approval = merged["email_approval"]
    if not isinstance(approval, dict):
        raise ValueError("email_approval must be an object")
    for key in ("draft_by_default", "send_requires_explicit_approval", "automatic_sending"):
        if not isinstance(approval.get(key), bool):
            raise ValueError(f"email_approval.{key} must be boolean")
    if approval["automatic_sending"]:
        raise ValueError("Automatic outbound email is disabled by Ossi policy")
    approvers = approval.get("permitted_approvers")
    if not isinstance(approvers, list) or not approvers or any(item not in _ROLE_PERMISSIONS for item in approvers):
        raise ValueError("email_approval.permitted_approvers must contain valid roles")
    approval["permitted_approvers"] = list(dict.fromkeys(approvers))

    merged["version"] = "v1"
    return merged


def public_ossi_configuration(overrides: dict[str, Any] | None = None) -> dict:
    """Return a validated copy so request handlers cannot mutate defaults."""

    return validate_ossi_configuration(overrides)


def upgrade_ossi_configuration_roles(payload: dict[str, Any]) -> dict:
    """Add current built-in roles while preserving organization role labels."""
    upgraded = deepcopy(payload)
    current_roles = public_ossi_configuration()["roles"]
    stored_roles = upgraded.get("roles") if isinstance(upgraded.get("roles"), dict) else {}
    upgraded["roles"] = {
        role: {**definition, "label": stored_roles.get(role, {}).get("label", definition["label"])}
        for role, definition in current_roles.items()
    }
    return validate_ossi_configuration(upgraded)
