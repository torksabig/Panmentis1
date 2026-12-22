"""Identity and permission boundary for the Ossi API.

In hosted deployments an auth gateway must provide the X-Ossi-* headers. Demo
mode is intentionally limited to local development and is not a production
authentication mechanism.
"""

from __future__ import annotations

from dataclasses import dataclass
import os


ROLES = {"admin", "manager", "sales", "member", "viewer"}
PERMISSIONS = {
    "admin": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send", "admin.configure"},
    "manager": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve"},
    "sales": {"crm.read", "crm.write", "sales.manage", "reports.read", "assistant.use", "email.draft", "email.approve", "email.send"},
    "member": {"crm.read", "crm.write", "assistant.use", "email.draft"},
    "viewer": {"crm.read", "reports.read"},
}


@dataclass(frozen=True)
class OssiIdentity:
    user_id: str
    organization_id: str
    role: str


def resolve_identity(headers, remote_addr: str | None, member_role_lookup=None) -> OssiIdentity | None:
    """Resolve a trusted identity, using the Ossi roster when role is absent.

    A role explicitly supplied by the trusted gateway always wins. The roster
    fallback is useful for internal service clients and staged gateway rollout;
    it never lets a caller choose a role through an untrusted browser field.
    """

    mode = os.getenv("OSSI_AUTH_MODE", "demo")
    user_id = headers.get("X-Ossi-User", "").strip()
    organization_id = headers.get("X-Ossi-Organization", "").strip()
    role_header = headers.get("X-Ossi-Role", "").strip().lower()
    if mode == "demo":
        if remote_addr not in {"127.0.0.1", "::1"}:
            return None
        if not user_id:
            return OssiIdentity("ossi-demo-user", "panmentis-demo", "sales")
    if not user_id or not organization_id:
        return None
    if role_header:
        if role_header not in ROLES:
            return None
        return OssiIdentity(user_id, organization_id, role_header)
    role = member_role_lookup(organization_id, user_id) if member_role_lookup else None
    if role in ROLES:
        return OssiIdentity(user_id, organization_id, role)
    if mode == "demo":
        return OssiIdentity(user_id, organization_id, "sales")
    return None


def has_permission(identity: OssiIdentity, permission: str) -> bool:
    return permission in PERMISSIONS[identity.role]


def required_permission(method: str, path: str) -> str:
    if path.rstrip('/') == '/api/ossi/v1/config' and method not in {'GET', 'HEAD', 'OPTIONS'}:
        return 'admin.configure'
    if path.startswith('/api/ossi/v1/team/') and method not in {'GET', 'HEAD', 'OPTIONS'}:
        return 'admin.configure'
    if path.startswith('/api/ossi/v1/assistant/'):
        return 'assistant.use'
    if path.startswith('/api/ossi/v1/reports/'):
        return 'reports.read'
    if path.startswith('/api/ossi/v1/automation/'):
        return 'sales.manage'
    if '/email-drafts/' in path and path.endswith('/send'):
        return 'email.send'
    if '/email-drafts/' in path and path.endswith('/approve'):
        return 'email.approve'
    if '/email-drafts' in path:
        return 'email.draft'
    if method in {"GET", "HEAD", "OPTIONS"}:
        return "crm.read"
    if path.endswith("/bookings"):
        return "sales.manage"
    return "crm.write"
