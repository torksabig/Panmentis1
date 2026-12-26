"""Configuration-only integration boundary for Ossi.

The CRM domain must not know how Microsoft Graph, Teams, or a notetaker
provider stores credentials. This module exposes a safe status contract for the
UI and gives the future provider implementations one place to attach.
It deliberately never returns secret values and never makes network calls.
"""

from __future__ import annotations

import os
from typing import Any


def _configured(*names: str) -> bool:
    return all(bool(os.getenv(name, "").strip()) for name in names)


def integration_statuses() -> list[dict[str, Any]]:
    """Return operator-safe readiness for Ossi's external integrations."""

    graph_configured = _configured(
        "OSSI_GRAPH_TENANT_ID",
        "OSSI_GRAPH_CLIENT_ID",
        "OSSI_GRAPH_CLIENT_SECRET",
        "OSSI_GRAPH_ORGANIZER_EMAIL",
    )
    notetaker_configured = _configured("OSSI_NOTETAKER_WEBHOOK_URL", "OSSI_NOTETAKER_WEBHOOK_SECRET")
    demo_mode = os.getenv("OSSI_SEED_DEMO_DATA", "false").lower() == "true"

    def status(key: str, label: str, configured: bool, missing: str) -> dict[str, Any]:
        return {
            "key": key,
            "label": label,
            "provider": "microsoft-graph" if key in {"calendar", "email"} else "webhook",
            "status": "configured" if configured else ("demo" if demo_mode else "not_configured"),
            "message": "Valmis käytettäväksi" if configured else missing,
        }

    return [
        status(
            "calendar",
            "M365 Calendar / Teams",
            graph_configured,
            "Lisää Graph-salaisuudet ja OSSI_GRAPH_ORGANIZER_EMAIL ennen oikeaa varausta",
        ),
        status(
            "email",
            "Microsoft Graph Email",
            graph_configured,
            "Luonnokset toimivat; Graph-lähetys ei ole vielä konfiguroitu",
        ),
        status(
            "notetaker",
            "AI Notetaker webhook",
            notetaker_configured,
            "Webhook-osoite ja allekirjoitussalaisuus puuttuvat",
        ),
    ]
