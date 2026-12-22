# Ossi internal deployment

This document is the deployment handoff for Panmentis internal use. Ossi is a
rebranded self-hosted build of Macro with the Ossi CRM workspace enabled.

The Ossi settings workspace is available at `/app/ossi/settings`. It reads the
public configuration contract from `GET /api/ossi/v1/config`; this contract
contains business rules only and never connector secrets.

Admins can edit the contract from that workspace. Writes use
`PATCH /api/ossi/v1/config`, are organization-scoped, validated server-side,
and require the `admin.configure` permission. Sales and viewer roles can inspect
the contract but cannot change it.

The same workspace includes Ossi team administration. Add the employee's
trusted gateway `user_id`, name, email, and Ossi role there. This roster is a
CRM authorization/ownership model; it does not replace the identity gateway or
allow a browser to self-assign an admin role.

During a staged gateway rollout, the API can resolve an omitted role header
from an active organization roster member. An explicit role from the trusted
gateway always takes precedence; deactivating a roster member removes this
fallback access.

## Environments

- `ossi/staging`: private staging workspace for releases and migrations.
- `ossi/prod`: private employee workspace at `ossi.panmentis.com`.

Both environments must use separate databases, object-storage prefixes,
FusionAuth tenants/applications, secrets, and CRM data.

## Required production settings

- `VITE_OSSI_DEMO_MODE=false`
- `OSSI_AUTH_MODE=gateway` so the API accepts Ossi identity headers only from
  the trusted authentication gateway (never from an arbitrary public client)
- `VITE_CRM_API_ORIGIN=/api` once the native Ossi CRM service is routed through
  the gateway
- private ALB access through the Panmentis VPN or identity-aware network layer
- TLS certificate for `ossi.panmentis.com`
- production secrets supplied through the repository's Doppler/ECS mechanism
- RDS backups, Redis monitoring, S3 versioning, and CloudWatch alarms enabled

## Integration configuration

The Ossi API exposes `GET /api/ossi/v1/integrations` as a safe, secret-free
readiness check. Configure these values only in the backend secret store:

- `OSSI_GRAPH_TENANT_ID`
- `OSSI_GRAPH_CLIENT_ID`
- `OSSI_GRAPH_CLIENT_SECRET`
- `OSSI_GRAPH_ORGANIZER_EMAIL` for the calendar mailbox that owns Teams events
- `OSSI_NOTETAKER_WEBHOOK_URL` for the approved notetaker receiver
- `OSSI_NOTETAKER_WEBHOOK_SECRET` for HMAC verification of inbound events

The frontend never receives Graph credentials. Until the Graph provider is
enabled, CRM bookings and email drafts remain local records and the drawer
shows the integration as demo or not configured. No email is sent merely by
creating or approving a draft. Sending is a separate explicit action, requires
an approved draft, and is only enabled when the Graph Email status is
configured.

Run the follow-up rules from a private scheduled worker, not from a browser
timer. The repository includes `scripts/run_ossi_followups.py`; configure
`OSSI_ORGANIZATION_ID` and `OSSI_AUTOMATION_ACTOR`, then run it daily (for
example as an ECS scheduled task or a private cron job). The task rule keys make
retries safe.

Notetaker providers must send `X-Ossi-Signature: sha256=<HMAC-SHA256>` and the
trusted gateway must supply the organization and webhook identity headers.
Repeated `event_id` values are acknowledged without creating duplicate
timeline entries.

## Deployment sequence

1. Bootstrap the Panmentis AWS account, Pulumi state, DNS, ACM, and private VPC
   access.
2. Deploy shared gateway, database, cache, storage, authentication, and queue
   resources to staging.
3. Deploy the Macro/Ossi services and run database migrations.
4. Create FusionAuth administrators and employee accounts.
5. Deploy the native CRM service, preview the approved CRM export, resolve
   invalid/duplicate rows, and then commit the accepted import.
6. Run browser/API smoke tests and database restore validation.
7. Promote the same images and migrations to production.
8. Keep the Flask CRM read-only as a rollback/reference source until the
   internal pilot is accepted.

Do not enable the local demo identity in staging or production. Do not deploy
Pulumi changes without an explicit infrastructure approval and a reviewed
preview.
