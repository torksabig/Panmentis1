# Ossi operating system plan

Ossi is an internal operating system for Panmentis. Macro is the interaction and
visual reference, not Ossi's business backend. Ossi owns its domain model,
permissions, event history, and integrations.

## Product boundary

The Macro shell provides navigation, split layouts, drawers, search patterns,
responsive behavior, and shared UI tokens. Ossi provides:

- customer, contact, opportunity, project, and investor data;
- Finnish sales fields and pipeline rules;
- a durable activity and audit log;
- role-based permissions;
- approved automation and assistant guardrails;
- adapters for Flask during migration and PostgreSQL in production.

## Five Ossi functions

The Ossi operating model is explicitly split into five functions:

1. **Account and contact CRM** — companies, executives, roles, contact details,
   ICP status, country, revenue, software used, pain points, and ownership.
2. **Outreach and activity tracking** — calls, emails, follow-ups, the
   72-hour close-out rule, bounce tracking, Teams meetings, and notetaker
   activity on one timeline.
3. **Qualification and pipeline management** — ICP classification, objections,
   qualified meetings, next steps, sales stages, and pipeline value.
4. **Pilot tracking** — pilot proposals, signed pilots, customer data delivery,
   implementation tasks, pilot progress, and conversion to a recurring
   agreement.
5. **Analytics and leadership reporting** — contacts, calls, connections,
   emails, meetings, pilots, conversion rates, pipeline value, revenue, and
   repeatable Friday reporting.

The investor CRM is a later domain module, not a hidden part of the sales
pipeline. A function is considered launched only when it is operational,
tested, documented, and used for live work. The active five-function contract
is exposed through `/api/ossi/v1/config` and displayed in the Ossi command
centre and Settings page. Pilot tracking is intentionally marked partial until
its dedicated implementation and conversion fields are complete.

## Delivery sequence

### Phase 1 — Sales CRM MVP

Ship the sales team workflow first:

1. Companies and people with Panmentis fields.
2. Ossi Sales view with the eight-column Finnish queue.
3. Ownership, stages, next actions, follow-up dates, notes, and call history.
4. CSV/JSON and Notion import with validation results.
5. Teams booking and activity creation.
6. Email drafts requiring explicit approval before sending.

Acceptance criteria: a salesperson can import, claim, call, update, follow up,
book, and review a customer without leaving Macro.

### Phase 2 — Operating data foundation

1. Move the Flask SQLite adapter behind a versioned Ossi API.
2. Introduce PostgreSQL as the source of truth.
3. Store every mutation as an activity and audit event.
4. Add team roles, record ownership, and permission checks server-side.
5. Add idempotent webhook ingestion for Notion, Teams, and notetakers.

Acceptance criteria: Macro is only a client; another Ossi client can use the
same API without duplicating business logic.

### Phase 3 — Company command centre

Add projects, customer status, documents, risks, open decisions, and a unified
timeline. Keep each module behind the same customer and activity identifiers.

### Phase 4 — Reports and assistant

Add pipeline, conversion, overdue follow-up, and source reports. The assistant
starts read-only, drafts emails and summaries, and never sends or changes
records without an explicit user action.

### Phase 5 — Investor CRM

Add investor records, conversations, commitments, funding stages, and reporting
without coupling investor data to the sales pipeline.

## Technical rules

- One Ossi domain contract, many adapters.
- Macro-specific components may render Ossi data but may not define Ossi rules.
- Every write has an actor, timestamp, entity, and activity/audit entry.
- Integrations are asynchronous and idempotent.
- Outbound email is draft-only until approved by an authorised user.
- Demo data is enabled only in local development.
- New modules must include a typed API adapter, permission boundary, and empty,
  loading, error, and mobile states.

## Current implementation

- Macro-native Ossi command centre: `/app/ossi`.
- Ossi CRM workspace: `/app/ossi/crm` (the older `/app/ossi/customers` path remains as a compatibility alias).
- Ossi Sales call-cockpit workspace: `/app/ossi/sales`.
- Ossi Reports workspace: `/app/ossi/reports`.
- Ossi Assistant workspace: `/app/ossi/assistant` (read-only MVP).
- Ossi Settings workspace: `/app/ossi/settings` (versioned business contract).
- Existing Customers route remains unchanged.
- Versioned Flask-backed Ossi API is available under `/api/ossi/v1`, with the
  legacy `/api/crm/*` contract retained during migration. It supports leads,
  notes, activities, bookings, batch import, and a dry-run import preview.
- `ossi_import.py` maps Finnish/English CSV headers and common Notion API page
  properties into the flat customer contract. `/customers/import/preview`
  returns accepted, invalid, and duplicate rows before any write; `/batch`
  runs the same validation again and preserves `external_id` for safe Notion
  re-imports.
- The versioned API uses `ossi_repository.py`; SQLite is the first adapter and
  can be replaced by PostgreSQL without changing route or frontend contracts.
- Follow-up email drafts are persisted under `/api/ossi/v1/customers/<id>/email-drafts`.
  Sales can create and edit a draft; `email.approve` is required to approve it,
  and there is no automatic send. An approved draft can be sent only through
  the explicit `/send` action when the backend Graph provider is configured.
- `GET /api/ossi/v1/integrations` exposes secret-free readiness for M365
  Calendar/Teams, Graph email, and the AI notetaker webhook. The drawer uses
  this response instead of claiming integrations are healthy by default.
- `ossi_microsoft_graph.py` provides the backend Graph client for explicit
  approved-email delivery and Teams event creation; credentials never cross
  into the Macro frontend.
- Signed `POST /api/ossi/v1/webhooks/notetaker` deliveries append call summaries
  to the customer timeline and use an organization-scoped idempotency ledger.
- PostgreSQL support is now available through `OSSI_DATABASE_URL`; the schema is
  documented in `migrations/ossi/001_initial.sql`.
- Hosted Ossi API requests require trusted `X-Ossi-User`,
  `X-Ossi-Organization`, and `X-Ossi-Role` headers from the auth gateway.
  Local demo mode is restricted to loopback development.
- The Macro Ossi Sales view derives `X-Ossi-User`, organization, and admin/sales
  role from Macro's authenticated user and current team context. Deployment
  configuration remains the fallback for local demo mode.
- Ossi v1 now exposes pipeline and overdue-follow-up reports from the same
  customer repository, ready for a command-centre view.
- Ossi v1 also exposes inactive-open and source-conversion reports. The
  `POST /api/ossi/v1/automation/follow-ups/run` action applies the configured
  new-lead, proposal-review, and 14-day inactivity rules with idempotent task
  keys, so it can be called by the Reports workspace or a production scheduler.
- `GET /api/ossi/v1/config` exposes the secret-free versioned business contract
  used by Ossi Settings: customer fields, stages, follow-up rules, roles,
  reports, Notion mapping, assistant instructions, and email approval rules.
- `PATCH /api/ossi/v1/config` lets only `admin.configure` users save a validated,
  organization-scoped business contract. Configuration changes are recorded in
  an Ossi configuration audit table, and the active stage follow-up schedule
  and terminal stages are read from that contract.
- Ossi team administration is available under `/api/ossi/v1/team/members`.
  Admins can add, deactivate, and change Ossi roles for organization members;
  the roster is organization-scoped and every change is audited.
- The API resolves a missing role header from an active roster member during
  gateway rollout, while explicit trusted gateway roles remain authoritative.
- Ossi customer rows are organization-scoped at the repository boundary. Hosted
  requests must provide trusted identity headers; a user from another
  organization cannot read or mutate the record.
- The flat customer contract includes `pain_points`, `source_url`, account
  qualification fields (`country`, `icp_status`, `revenue`, `software_used`),
  pilot fields (`pilot_status`, `pilot_start_date`, `pilot_end_date`,
  `pilot_data_status`, `pilot_notes`), and the import-friendly aliases
  `next_action`, `next_follow_up`, `lead_source`, and `account_owner`.
- Customer creation, imports, notes, call outcomes, and bookings write an
  activity with the authenticated Ossi user as actor. Local demo data is
  bootstrapped into the real repository only when `OSSI_SEED_DEMO_DATA=true`.
- Ossi is available as a first-class item in Macro's native sidebar and uses
  Macro's typed split-router search state when opening a specific customer from
  Reports or Ossi Assistant.
- Shared Ossi domain contract is in
  `apps/web/src/features/crm/ossi-operating-system.ts`.
- Existing field, stage, follow-up, import, report, agent, and email policy
  definitions remain in `apps/web/src/features/crm/ossi-config.ts`.
