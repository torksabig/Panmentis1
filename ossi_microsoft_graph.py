"""Small, dependency-free Microsoft Graph provider for approved Ossi actions.

The provider is deliberately constructed behind the Ossi API. The browser only
sees an integration status and a delivery result; Graph client credentials stay
in the backend secret store.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo


class OssiIntegrationError(Exception):
    def __init__(self, message: str, status: int = 503):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class GraphConfiguration:
    tenant_id: str
    client_id: str
    client_secret: str
    organizer_email: str
    timezone: str = "Europe/Helsinki"

    @property
    def configured(self) -> bool:
        return all((self.tenant_id, self.client_id, self.client_secret, self.organizer_email))

    @classmethod
    def from_env(cls) -> "GraphConfiguration":
        return cls(
            tenant_id=os.getenv("OSSI_GRAPH_TENANT_ID", "").strip(),
            client_id=os.getenv("OSSI_GRAPH_CLIENT_ID", "").strip(),
            client_secret=os.getenv("OSSI_GRAPH_CLIENT_SECRET", "").strip(),
            organizer_email=os.getenv("OSSI_GRAPH_ORGANIZER_EMAIL", "").strip(),
            timezone=os.getenv("OSSI_TIMEZONE", "Europe/Helsinki").strip() or "Europe/Helsinki",
        )


class MicrosoftGraphClient:
    """Graph client using application credentials and explicit user actions."""

    def __init__(
        self,
        configuration: GraphConfiguration | None = None,
        opener: Callable[..., Any] | None = None,
    ):
        self.configuration = configuration or GraphConfiguration.from_env()
        self.opener = opener or urllib.request.urlopen
        self._token: tuple[str, float] | None = None

    @classmethod
    def from_env(cls) -> "MicrosoftGraphClient":
        return cls(GraphConfiguration.from_env())

    def _require_configuration(self) -> None:
        if not self.configuration.configured:
            raise OssiIntegrationError("Microsoft Graph ei ole konfiguroitu")

    def _access_token(self) -> str:
        self._require_configuration()
        if self._token and self._token[1] > time.time() + 60:
            return self._token[0]
        token_url = f"https://login.microsoftonline.com/{urllib.parse.quote(self.configuration.tenant_id)}/oauth2/v2.0/token"
        payload = urllib.parse.urlencode({
            "client_id": self.configuration.client_id,
            "client_secret": self.configuration.client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }).encode()
        request = urllib.request.Request(
            token_url,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with self.opener(request, timeout=15) as response:
                result = json.loads(response.read().decode() or "{}")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as error:
            raise OssiIntegrationError("Microsoft Graph -tokenia ei voitu hakea") from error
        token = result.get("access_token")
        if not isinstance(token, str) or not token:
            raise OssiIntegrationError("Microsoft Graph palautti virheellisen tokenin")
        expires_in = int(result.get("expires_in", 3600))
        self._token = (token, time.time() + max(60, expires_in))
        return token

    def _request(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"https://graph.microsoft.com/v1.0{path}",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {self._access_token()}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=20) as response:
                raw = response.read().decode()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as error:
            raise OssiIntegrationError("Microsoft Graph -pyyntö epäonnistui") from error
        if not raw:
            return {}
        try:
            result = json.loads(raw)
        except ValueError as error:
            raise OssiIntegrationError("Microsoft Graph palautti virheellisen vastauksen") from error
        if not isinstance(result, dict):
            raise OssiIntegrationError("Microsoft Graph palautti virheellisen vastauksen")
        return result

    def send_email(self, draft: dict[str, Any]) -> dict[str, str]:
        """Send one already-approved draft through the configured mailbox."""
        self._request(
            f"/users/{urllib.parse.quote(self.configuration.organizer_email)}/sendMail",
            {
                "message": {
                    "subject": draft["subject"],
                    "body": {"contentType": "Text", "content": draft["body"]},
                    "toRecipients": [{"emailAddress": {"address": draft["to_email"]}}],
                },
                "saveToSentItems": True,
            },
        )
        return {"provider": "microsoft-graph", "status": "sent"}

    def create_teams_event(self, customer: dict[str, Any], slot: str) -> dict[str, str]:
        """Create a 30-minute Teams event for a customer and return its link."""
        self._require_configuration()
        if not str(customer.get("email") or "").strip():
            raise OssiIntegrationError("Asiakkaalla ei ole sähköpostiosoitetta Teams-kutsua varten", 400)
        try:
            start = datetime.fromisoformat(slot.replace("Z", "+00:00"))
            if start.tzinfo is None:
                start = start.replace(tzinfo=ZoneInfo(self.configuration.timezone))
        except (TypeError, ValueError, ZoneInfoNotFoundError) as error:
            raise OssiIntegrationError("Teams-ajan muoto ei ole kelvollinen", 400) from error
        end = start + timedelta(minutes=30)
        result = self._request(
            f"/users/{urllib.parse.quote(self.configuration.organizer_email)}/calendar/events",
            {
                "subject": f"Ossi: {customer.get('name', 'asiakas')}",
                "start": {"dateTime": start.isoformat(), "timeZone": self.configuration.timezone},
                "end": {"dateTime": end.isoformat(), "timeZone": self.configuration.timezone},
                "attendees": [{"emailAddress": {"address": customer["email"], "name": customer.get("contact", "")}, "type": "required"}],
                "isOnlineMeeting": True,
                "onlineMeetingProvider": "teamsForBusiness",
            },
        )
        online_meeting = result.get("onlineMeeting") if isinstance(result.get("onlineMeeting"), dict) else {}
        return {
            "provider": "microsoft-graph",
            "event_id": str(result.get("id", "")),
            "join_url": str(online_meeting.get("joinUrl", "")),
        }


try:
    from zoneinfo import ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python 3.9 always provides zoneinfo
    ZoneInfoNotFoundError = LookupError
