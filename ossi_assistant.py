"""Read-only, deterministic Ossi Assistant answers over CRM records.

This is the first assistant boundary for Ossi. It is intentionally not an LLM
or an automation runner: every answer is derived from the repository snapshot
and includes source records so a future model can be added behind the same
contract without changing the UI or permissions.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any


TERMINAL_STAGES = {
    "Varaus tehty",
    "Ei kiinnostunut",
    "Voitettu",
    "Hävitty / ei ajankohtainen",
}


DEMO_CUSTOMERS: list[dict[str, Any]] = [
    {
        "id": "ossi-1",
        "name": "Rakennusliike Kallio Oy",
        "domain": "kalliorakennus.fi",
        "area": "Helsinki",
        "segment": "Rakentaminen",
        "contact": "Mikko Kallio",
        "role": "Toimitusjohtaja",
        "phone": "+358 40 123 4567",
        "email": "mikko@kalliorakennus.fi",
        "source": "Suositus",
        "stage": "Työstettävä",
        "priority": "Korkea",
        "owner": "Teodor",
        "task": "Soita ja kartoita nykyinen raportointi",
        "due_date": "2026-12-22",
        "notes": "Kasvu kolmella uudella työmaalla.",
        "pain_points": "Raportointi on hajallaan eri järjestelmissä.",
    },
    {
        "id": "ossi-2",
        "name": "Nordic Facility Partners",
        "domain": "nordicfacility.fi",
        "area": "Espoo",
        "segment": "Kiinteistöt",
        "contact": "Laura Niemi",
        "role": "Kehitysjohtaja",
        "phone": "+358 50 765 4321",
        "email": "laura@nordicfacility.fi",
        "source": "LinkedIn",
        "stage": "Vastasi",
        "priority": "Normaali",
        "owner": "",
        "task": "Lähetä jatkokysymykset",
        "due_date": "2026-12-23",
        "notes": "",
        "pain_points": "",
    },
    {
        "id": "ossi-3",
        "name": "Tampereen Talotekniikka Oy",
        "domain": "tampereentalotekniikka.fi",
        "area": "Tampere",
        "segment": "Talotekniikka",
        "contact": "Antti Laakso",
        "role": "Myyntijohtaja",
        "phone": "+358 44 222 8899",
        "email": "antti@ttt.fi",
        "source": "Panmentis ICP",
        "stage": "Palaa myöhemmin",
        "priority": "Normaali",
        "owner": "Teodor",
        "task": "Palaa asiaan tammikuussa",
        "due_date": "2027-01-08",
        "notes": "",
        "pain_points": "",
    },
]


def _source(customer: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": customer.get("id", ""),
        "name": customer.get("name", ""),
        "stage": customer.get("stage", "Varaamaton"),
        "owner": customer.get("owner", "") or "Unassigned",
        "due_date": customer.get("due_date", ""),
    }


def _overdue(customers: list[dict[str, Any]], today: str) -> list[dict[str, Any]]:
    return [
        customer
        for customer in customers
        if customer.get("due_date")
        and customer["due_date"] < today
        and customer.get("stage") not in TERMINAL_STAGES
    ]


def answer_question(
    question: str,
    customers: list[dict[str, Any]],
    *,
    today: str | None = None,
) -> dict[str, Any]:
    """Return a safe answer, intent, and source records for one question."""

    cleaned = " ".join(str(question or "").split())
    if not cleaned:
        raise ValueError("Kirjoita kysymys")
    normalized = cleaned.casefold()
    current_day = today or date.today().isoformat()

    overdue = _overdue(customers, current_day)
    if any(term in normalized for term in ("myöh", "overdue", "seuranta", "seurannat")):
        if overdue:
            names = ", ".join(customer.get("name", "Yritys") for customer in overdue[:5])
            answer = f"{len(overdue)} yrityksellä on avoin myöhästynyt seuranta: {names}."
        else:
            answer = "Avoimia myöhästyneitä seurantoja ei löytynyt."
        return {
            "answer": answer,
            "intent": "overdue_follow_ups",
            "sources": [_source(customer) for customer in overdue],
            "suggestions": ["Miten myyntiputki jakautuu?", "Kenen vastuulla yritykset ovat?"],
        }

    if any(term in normalized for term in ("putki", "pipeline", "vaihe", "myynti")):
        by_stage: dict[str, int] = {}
        for customer in customers:
            stage = customer.get("stage") or "Varaamaton"
            by_stage[stage] = by_stage.get(stage, 0) + 1
        summary = ", ".join(f"{stage}: {count}" for stage, count in by_stage.items()) or "ei yrityksiä"
        return {
            "answer": f"Myyntiputkessa on {len(customers)} yritystä. Vaiheet: {summary}.",
            "intent": "pipeline",
            "sources": [_source(customer) for customer in customers[:20]],
            "suggestions": ["Mitä seurantoja on myöhässä?", "Kenen vastuulla yritykset ovat?"],
        }

    if any(term in normalized for term in ("omistaja", "vastuu", "kuka")):
        by_owner: dict[str, int] = {}
        for customer in customers:
            owner = customer.get("owner") or "Unassigned"
            by_owner[owner] = by_owner.get(owner, 0) + 1
        summary = ", ".join(f"{owner}: {count}" for owner, count in by_owner.items()) or "ei yrityksiä"
        return {
            "answer": f"Yritysten omistajajakauma on {summary}.",
            "intent": "owners",
            "sources": [_source(customer) for customer in customers[:20]],
            "suggestions": ["Miten myyntiputki jakautuu?", "Mitä seurantoja on myöhässä?"],
        }

    question_tokens = {
        token
        for token in re.split(r"[^\w]+", normalized, flags=re.UNICODE)
        if len(token) >= 3
    }
    matching = []
    for customer in customers:
        searchable = " ".join(
            str(customer.get(field, ""))
            for field in ("name", "domain", "contact", "segment", "area")
        ).casefold()
        if any(token in searchable for token in question_tokens):
            matching.append(customer)
    if matching:
        customer = matching[0]
        owner = customer.get("owner") or "ei omistajaa"
        task = customer.get("task") or "ei seuraavaa tehtävää"
        answer = (
            f"{customer.get('name', 'Yritys')} on vaiheessa {customer.get('stage') or 'Varaamaton'}, "
            f"omistaja on {owner} ja seuraava tehtävä on {task}."
        )
        return {
            "answer": answer,
            "intent": "customer_lookup",
            "sources": [_source(customer)],
            "suggestions": ["Miten myyntiputki jakautuu?", "Mitä seurantoja on myöhässä?"],
        }

    return {
        "answer": "En löytänyt vastausta CRM:n nykyisestä tiedosta. Kokeile yrityksen nimeä tai kysy myyntiputkesta, omistajista tai myöhästyneistä seurannoista.",
        "intent": "unknown",
        "sources": [],
        "suggestions": ["Miten myyntiputki jakautuu?", "Mitä seurantoja on myöhässä?", "Kenen vastuulla yritykset ovat?"],
    }
