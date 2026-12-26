"""Normalize and validate flat Ossi CSV/JSON/Notion import rows."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


FIELDS = (
    "name", "domain", "area", "country", "segment", "icp_status", "revenue", "software_used", "buying_signal", "contact", "role", "phone", "email",
    "source", "source_url", "stage", "priority", "owner", "task", "call_prompt", "due_date",
    "notes", "pain_points", "pilot_status", "pilot_agreement_status", "pilot_start_date", "pilot_end_date", "pilot_data_status", "pilot_responsibilities", "pilot_results", "pilot_feedback", "pilot_conversion_decision", "pilot_notes", "opportunity_value", "expected_close_date", "lost_reason", "external_id", "contacts",
)


def _key(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


ALIASES = {
    "company": "name", "company_name": "name", "yritys": "name", "company_title": "name",
    "domain_name": "domain", "website": "domain", "verkkotunnus": "domain",
    "region": "area", "location": "area", "alue": "area",
    "country_name": "country", "maa": "country",
    "industry": "segment", "segmentti": "segment",
    "icp": "icp_status", "icp_status": "icp_status", "icp_status_value": "icp_status",
    "annual_revenue": "revenue", "liikevaihto": "revenue", "revenue": "revenue",
    "software": "software_used", "software_used": "software_used", "kaytossa_oleva_ohjelmisto": "software_used",
    "ostosignaali": "buying_signal", "ost_signaali": "buying_signal", "signal": "buying_signal", "buying_signal": "buying_signal",
    "contact_name": "contact", "person": "contact", "yhteyshenkilo": "contact",
    "people": "contacts", "yhteyshenkilot": "contacts",
    "title": "role", "job_title": "role", "rooli": "role",
    "puhelin": "phone", "phone_number": "phone",
    "sahkoposti": "email", "email_address": "email",
    "vaihe": "stage", "prioriteetti": "priority",
    "source_url": "source_url", "url": "source_url", "notion_url": "source_url",
    "notion_page_id": "external_id", "notion_id": "external_id", "page_id": "external_id", "record_id": "external_id", "id": "external_id",
    "lead_source": "source", "leadsource": "source", "lahde": "source",
    "next_action": "task", "next_task": "task", "seuraava_tehtava": "task",
    "tehtava": "task",
    "soittosyy": "call_prompt", "call_reason": "call_prompt", "call_script": "call_prompt",
    "next_follow_up": "due_date", "follow_up_date": "due_date", "seuraava_seuranta": "due_date",
    "paivamaara": "due_date", "maarapaiva": "due_date", "maaraaika": "due_date", "seurantapaiva": "due_date",
    "account_owner": "owner", "omistaja": "owner",
    "painpoints": "pain_points", "pain_point": "pain_points", "kipupisteet": "pain_points",
    "pilot": "pilot_status", "pilot_status": "pilot_status", "pilotin_tila": "pilot_status",
    "pilot_agreement_status": "pilot_agreement_status", "pilot_agreement": "pilot_agreement_status",
    "pilot_responsibilities": "pilot_responsibilities", "pilot_results": "pilot_results",
    "pilot_feedback": "pilot_feedback", "pilot_conversion_decision": "pilot_conversion_decision",
    "opportunity_value": "opportunity_value", "deal_value": "opportunity_value", "pipeline_value": "opportunity_value", "myyntimahdollisuuden_arvo": "opportunity_value",
    "expected_close_date": "expected_close_date", "close_date": "expected_close_date", "arvioitu_sulkemispaiva": "expected_close_date", "arvioitu_sulkeutumispaiva": "expected_close_date",
    "lost_reason": "lost_reason", "reason_lost": "lost_reason", "havitty_syy": "lost_reason",
    "opportunity_value": "opportunity_value", "deal_value": "opportunity_value", "pipeline_value": "opportunity_value", "myyntimahdollisuuden_arvo": "opportunity_value",
    "expected_close_date": "expected_close_date", "close_date": "expected_close_date", "arvioitu_sulkemispaiva": "expected_close_date",
    "lost_reason": "lost_reason", "reason_lost": "lost_reason", "havitty_syy": "lost_reason",
    "pilot_start": "pilot_start_date", "pilot_start_date": "pilot_start_date", "pilotin_aloitus": "pilot_start_date",
    "pilot_end": "pilot_end_date", "pilot_end_date": "pilot_end_date", "pilotin_paattyminen": "pilot_end_date",
    "pilot_data": "pilot_data_status", "pilot_data_status": "pilot_data_status", "asiakasdatan_tila": "pilot_data_status",
    "pilot_notes": "pilot_notes", "pilotin_muistiinpanot": "pilot_notes",
}
ALIASES.update({field: field for field in FIELDS})


def _notion_value(value: Any) -> str:
    """Extract the visible value from a Notion API property or JSON value."""
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(part for part in (_notion_value(item) for item in value) if part)
    if isinstance(value, dict):
        property_type = value.get("type")
        if property_type and property_type in value:
            raw = value[property_type]
            if property_type == "date" and isinstance(raw, dict):
                return str(raw.get("start") or "")
            return _notion_value(raw)
        for key in ("plain_text", "text", "content", "name", "email", "phone_number", "url", "start"):
            if key in value and value[key] not in (None, ""):
                return _notion_value(value[key])
        return ""
    return str(value).strip()


def _flatten_notion_page(row: dict[str, Any]) -> dict[str, Any]:
    properties = row.get("properties")
    if not isinstance(properties, dict):
        return row
    flattened = {key: value for key, value in row.items() if key != "properties"}
    if row.get("id"):
        flattened.setdefault("notion_page_id", row["id"])
    if row.get("url"):
        flattened.setdefault("notion_url", row["url"])
    for property_name, property_value in properties.items():
        flattened[property_name] = _notion_value(property_value)
    return flattened


def normalize_row(row: Any, source: str = "CSV-tuonti") -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError("Rivin pitää olla JSON-objekti")
    normalized: dict[str, Any] = {}
    for raw_key, raw_value in _flatten_notion_page(row).items():
        field = ALIASES.get(_key(raw_key))
        if field is None:
            continue
        if field == "contacts":
            normalized[field] = raw_value
            continue
        value = _notion_value(raw_value)
        if value:
            normalized[field] = value
    if not normalized.get("source"):
        normalized["source"] = source
    return normalized


def _identity(row: dict[str, str]) -> str:
    external_id = row.get("external_id", "").strip().lower()
    if external_id:
        return f"external:{external_id}"
    return f"name:{row.get('name', '').strip().lower()}|domain:{row.get('domain', '').strip().lower()}"


def validate_rows(rows: Any, existing: list[dict[str, Any]] | None = None, source: str = "CSV-tuonti") -> dict[str, Any]:
    if not isinstance(rows, list):
        return {"valid": [], "invalid": [{"index": 0, "errors": ["Tuonnin pitää olla lista rivejä"], "row": rows}], "duplicates": []}
    existing_keys = {_identity({key: str(value or "") for key, value in item.items()}) for item in (existing or [])}
    seen: set[str] = set()
    valid: list[dict[str, str]] = []
    invalid: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for index, raw in enumerate(rows, start=1):
        try:
            normalized = normalize_row(raw, source)
        except ValueError as error:
            invalid.append({"index": index, "errors": [str(error)], "row": raw})
            continue
        errors: list[str] = []
        if not normalized.get("name"):
            errors.append("Yrityksen nimi puuttuu")
        if len(normalized.get("name", "")) > 200:
            errors.append("Yrityksen nimi on liian pitkä")
        if normalized.get("email") and ("@" not in normalized["email"] or len(normalized["email"]) > 320):
            errors.append("Sähköpostiosoite on virheellinen")
        raw_contacts = normalized.get("contacts") or []
        if isinstance(raw_contacts, dict):
            raw_contacts = [raw_contacts]
        if not isinstance(raw_contacts, list):
            errors.append("Yhteyshenkilöiden pitää olla JSON-lista")
            raw_contacts = []
        if len(raw_contacts) > 50:
            errors.append("Yrityksellä voi olla enintään 50 tuotua yhteyshenkilöä")
        contacts: list[dict[str, Any]] = []
        for contact_index, raw_contact in enumerate(raw_contacts, start=1):
            if not isinstance(raw_contact, dict):
                errors.append(f"Yhteyshenkilö {contact_index} ei ole JSON-objekti")
                continue
            contact = {
                "name": _notion_value(raw_contact.get("name") or raw_contact.get("contact") or raw_contact.get("yhteyshenkilo")),
                "role": _notion_value(raw_contact.get("role") or raw_contact.get("title") or raw_contact.get("rooli")),
                "email": _notion_value(raw_contact.get("email") or raw_contact.get("sahkoposti")),
                "phone": _notion_value(raw_contact.get("phone") or raw_contact.get("phone_number") or raw_contact.get("puhelin")),
                "is_primary": bool(raw_contact.get("is_primary", False)),
            }
            if not contact["name"] or len(contact["name"]) > 160:
                errors.append(f"Yhteyshenkilöltä {contact_index} puuttuu kelvollinen nimi")
            if contact["email"] and ("@" not in contact["email"] or len(contact["email"]) > 320):
                errors.append(f"Yhteyshenkilön {contact_index} sähköpostiosoite on virheellinen")
            if len(contact["role"]) > 160 or len(contact["phone"]) > 80:
                errors.append(f"Yhteyshenkilön {contact_index} tiedot ovat liian pitkät")
            contacts.append(contact)
        if contacts:
            normalized["contacts"] = contacts
            if not normalized.get("contact"):
                primary = next((contact for contact in contacts if contact["is_primary"]), contacts[0])
                normalized["contact"] = primary["name"]
                normalized["role"] = primary["role"]
                normalized["email"] = primary["email"]
                normalized["phone"] = primary["phone"]
                primary["is_primary"] = True
        else:
            normalized.pop("contacts", None)
        if errors:
            invalid.append({"index": index, "errors": errors, "row": normalized})
            continue
        identity = _identity(normalized)
        if identity in seen or identity in existing_keys:
            duplicates.append({"index": index, "reason": "Yritys on jo tuotu tai löytyy CRM:stä", "row": normalized})
            continue
        seen.add(identity)
        valid.append(normalized)
    return {"valid": valid, "invalid": invalid, "duplicates": duplicates}
