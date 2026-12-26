# Ossi CRM rollout plan

Ossi is Panmentis's sales system of record. Its operating journey is

`Prospect → Contact → Call → Follow-up → Opportunity → Pilot → Customer`

## Three-stage delivery and launch gates

This plan is the release checklist. A stage is ready only when its acceptance
checks have evidence in the repository or a documented operational sign-off.
Code being present does not by itself mean the company rollout gate has passed.

| Stage | Outcome | Current state |
| --- | --- | --- |
| 1. CRM foundation and daily work | A salesperson can securely manage companies, contacts, calls, notes, tasks, and daily priorities in the Ossi page. | Core workflows implemented and locally verified. Production identity and account hardening remain open. |
| 2. Pipeline and pilot operations | Sales can qualify, value, advance, lose, and pilot an opportunity with owners, dates, responsibilities, outcomes, and follow-up history. | Core fields and actions implemented. Team workflow acceptance with realistic records remains open. |
| 3. Verified migration and team rollout | Approved source data is reconciled, real team members can use Ossi, and production has tested security, backups, monitoring, restore, and rollback. | Local import rehearsal and infrastructure definition exist. Production rollout is blocked on account/DNS access and operational verification. |

### Stage 1 acceptance checks

- [x] Company, contacts, buying signal, owner, stage, notes, calls, follow-ups, search, and daily views are exposed in the Ossi customer page.
- [x] Role enforcement is applied by the Flask API, including password login, active-roster role checks, tenant-scoped data, and manager restrictions.
- [x] Signed-in users can change their own password after confirming the current password. Password or roster changes invalidate all sessions for that team member, and login with the old password fails.
- [x] SQLite and PostgreSQL customer workflows pass automated tests, including authenticated Flask workflows against PostgreSQL.
- [x] Frontend type-check/build, Docker image build, local login, health endpoint, and read-only customer API smoke checks pass.
- [x] Read-only Playwright checks pass for desktop column order, search, company details, and mobile cards/drawer without horizontal page overflow.
- [x] An Ossi GitHub Actions workflow is configured to run backend and PostgreSQL tests, frontend checks, CDK synthesis, and a Docker build. Local frontend and infrastructure dependency audits report zero advisories.
- [x] Production CDK synthesis now fails without an alarm email. CI synthesis uses a non-production stack name and a reserved `.test` address.
- [ ] Run the workflow on GitHub after the branch is published and confirm all jobs pass there.
- [ ] Sales team signs off that the everyday workflow covers its real call, follow-up, and ownership process.
- [ ] Production identity, secret values, HTTPS domain/certificate, and least-privilege AWS deployment identity are configured and independently verified.

### Stage 2 acceptance checks

- [x] Pipeline stage, owner, value, expected close date, and loss reason are editable and included in reports.
- [x] Pilot agreement, customer-data status, dates, responsibilities, results, feedback, and conversion decision are structured fields.
- [x] Dated pilot milestones can be tracked as follow-up tasks and appear in company activity history.
- [x] An isolated API test follows a synthetic account from prospect through qualification, follow-up, pilot, task completion, and customer conversion, then verifies company history and pipeline reporting.
- [ ] Sales lead validates stage definitions, required fields, pilot hand-off, and conversion/loss criteria against current company practice.
- [ ] Sales team pilots the workflow with approved realistic records and confirms task ownership and report totals.

### Stage 3 acceptance checks

- [x] CSV/JSON and Notion-shaped imports support preview, duplicate detection, multiple contacts, and next-action task creation.
- [x] Finnish `Soittosyy` / call-reason import is stored separately from dated follow-up tasks and shown in company detail.
- [x] The sample spreadsheet has been rehearsed locally, with 15 companies and 19 contacts retained in the local preview database.
- [ ] Data owner reconciles source records and signs off on mapping, duplicates, freshness, contact validity, ownership, dates, and monetary values before importing live data.
- [ ] Confirm company email addresses for Lucas, Ina, and Leevi before creating accounts. Teodor's `teodor@panmentis.com` address was supplied by the user.
- [ ] Confirm Teodor's Ossi role. The current proposed access mapping is Lucas and Ina as admins and Leevi as manager/commercial lead.
- [ ] Deploy through a least-privilege AWS role after correct Panmentis DNS access, HTTPS certificate, and bootstrap-admin secret are in place.
- [ ] Configure alarm recipients, run a database restore test and deployment rollback drill, then complete a sales-team pilot and collect sign-off.

### Current next actions

1. Keep implementation and verification moving locally while production access is resolved.
2. Obtain an AWS deployment role rather than using the connected root identity, then re-check identity and resource inventory through AWS MCP.
3. Obtain access to the actual `panmentis.com` DNS zone, then create and validate the chosen Ossi hostname and certificate.
4. Confirm Lucas, Ina, and Leevi's company emails and Teodor's Ossi role, then provision accounts only after the production auth boundary is verified.
5. Have the data owner validate the research snapshot and approve a staged live-data import.

## Stage 1 — Foundation and daily CRM

### Implemented

- Dedicated Ossi frontend at `/app/ossi/crm`, built with SolidJS and TypeScript and styled for the Macro-inspired app shell.
- Flask API for company records, contacts, notes, call activities, follow-ups, CSV/JSON import, reports, sales stages, and pilot tracking.
- Organization-scoped SQLite and PostgreSQL repositories.
- PostgreSQL company, contact, import, activity, follow-up, booking, notetaker-idempotency, and email-draft workflows passed integration tests against PostgreSQL 16. Imported next actions now also appear in the task list.
- Multiple linked company contacts. The first is synchronized to legacy primary-contact fields.
- Daily workspace with open-company, due-today, overdue, and active-pilot counts, plus the next 12 open follow-ups.
- Email/password authentication option with PBKDF2-SHA256 password hashes, HTTP-only SameSite=Lax sessions, eight-hour expiry, and role revalidation against the active roster on each API call.
- Existing localhost demo identity remains limited to local development.
- Docker image builds and serves the frontend and API together. The persistent local preview has 15 companies and 19 contacts, and its health endpoint, admin login, and authenticated CRM API were smoke-tested after rebuild.

### Production account setup still required

1. Create a Secrets Manager bootstrap secret containing `email`, `password`, and `name` JSON fields.
2. Select the Ossi company DNS name, issue an HTTPS ACM certificate ARN, and create the bootstrap secret ARN for CDK.
3. Set `OSSI_AUTH_MODE=password`, session secret, database connection, and organization values using secrets or infrastructure configuration.
4. Provision the team with confirmed company emails. Intended roles are Lucas and Ina as admins and Leevi as manager/commercial lead. Teodor's role still needs confirmation.
5. Put the service behind HTTPS and AWS WAF. Never expose trusted identity headers directly to browsers.

## Stage 2 — Pipeline and pilot operations (partially implemented)

- Track prospect, contacted, qualified, meeting, proposal/pilot, recurring customer, and lost stages.
- Store opportunity owner, value, expected close date, next action, notes, and loss reason.
- Track pilot agreement status, delivery status, data readiness, start/end dates, responsibilities, outcomes, feedback, and the conversion decision as explicit company fields.
- Assign pilot implementation milestones as dated follow-up tasks with owners and completion history.
- Exercise stage transitions, loss handling, pilot conversion, task completion, and company history with realistic sample records before migration.

Pilot information is intentionally kept flat on the company record for CSV/JSON interoperability. Milestones use the shared dated follow-up task model and are visible in company history.

## Stage 3 — Migration, reports, and team rollout (partially implemented)

1. Export Notion and spreadsheets to CSV or JSON.
2. Map source properties to companies, contacts, activities, tasks, stages, buying signals, opportunities, and pilots.
3. Run import preview. Resolve invalid fields and duplicates before batch import.
4. Import into staging and verify a sample against source records, including relationships, ownership, dates, and currency values.
5. Review pipeline, overdue follow-up, source conversion, and inactivity reports with the team.
6. Run a sales-team pilot using real work and correct workflow gaps.
7. Deploy production after identity, backups, restore, monitoring, and rollback checks pass.

### Local migration rehearsal

- Imported 15 companies and 19 linked contacts from the user-provided one-page Google Sheets PDF export into the persistent, loopback-only Docker preview.
- The import preserves the source ICP/verification labels, ERP context, buying signals, call prompts, and source references. Missing close dates and owners remain blank.
- `Soittosyy` maps to the company's call-preparation field. It is not treated as an open task unless a separate next-action field and due date are provided.
- The rows are a research snapshot, not verified production CRM data. Confirm company/domain mapping, source freshness, financial figures, contact authority, and phone numbers with the data owner before a production import.
- Repeat import preview correctly reports all 15 companies as duplicates. The import API now accepts a `contacts` array and persists secondary contacts in both SQLite and PostgreSQL adapters.
- CSV/JSON and Notion-style imports map a source next action into the open task list in both adapters. PostgreSQL integration tests exercise authenticated Flask requests and the supporting database workflows.

## Deployment state and limits

- AWS CDK describes the Ossi container, PostgreSQL, HTTPS ALB, WAF rate limit, Secrets Manager values, CloudWatch logs retained for 90 days, five service/database/target alarms, and daily RDS backups retained for 35 days. It has not been deployed.
- All five CloudWatch alarms publish to a dedicated SNS topic. Production CDK synthesis now requires `OSSI_ALARM_EMAIL`; confirm its SNS subscription from the recipient inbox before launch. A configured but unconfirmed address does not receive alerts.
- AWS MCP inventory checked all 17 enabled regions and found no Ossi stack, matching ACM certificate, or Ossi bootstrap secret. No Route 53 hosted zones are available. Cloudflare CLI inventory showed access only to an unrelated domain zone. Production needs DNS validation through the domain's actual DNS account, a matching ACM certificate ARN, and a bootstrap-admin secret ARN. These values are intentionally not stored in Git.
- AWS MCP currently identifies as the account root principal. The connected Cloudflare account contains only an unrelated domain zone. A least-privilege deployment role and Panmentis DNS access must be connected and verified before infrastructure deployment or team access is provisioned.
- Configure CloudWatch alarm notification recipients, a restore test, and a rollback drill before live sales data is loaded. Alarm resources exist in CDK, but no SNS/email recipient is configured.
- Calendar booking stays local unless Microsoft Graph is configured. Ossi does not send outbound email.
- Lucas's, Ina's, and Leevi's company email addresses and Teodor's Ossi role are not confirmed, so no company accounts have been provisioned. The user supplied `teodor@panmentis.com`. Proposed access remains Lucas and Ina as admins and Leevi as manager/commercial lead. Manager can manage CRM and sales records, read reports, draft and approve email drafts, but cannot send email or change Ossi configuration.

## Verification

```sh
./.venv/bin/python -m unittest discover -s tests -v
cd ossi && npm run type-check && npm run build
cd ../web-agent-testers && OSSI_TEST_EMAIL=... OSSI_TEST_PASSWORD=... npm test
cd ../infra/cdk && npm run build
OSSI_DOMAIN_NAME=ossi.example.com ACM_CERTIFICATE_ARN=arn:aws:acm:eu-west-1:111111111111:certificate/00000000-0000-0000-0000-000000000000 OSSI_BOOTSTRAP_ADMIN_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:111111111111:secret:ossi-bootstrap-placeholder-Ab12Cd npx cdk synth --strict
cd ../..
OSSI_TEST_POSTGRES_URL=postgresql://ossi_test:password@127.0.0.1:5432/ossi_test ./.venv/bin/python -m unittest tests.test_ossi_postgres -v
```

## Bilingual UI verification

- The Ossi CRM interface supports Finnish (`fi`, default) and English (`en`).
- Users can switch language with the `EN` / `FI` control in the CRM header or on the sign-in page.
- The selected language is stored in browser local storage and restored after reload. CRM data and stored sales-stage values remain unchanged when switching language.
- Playwright coverage verifies both language views, translated company-table headings and detail drawer, language persistence, desktop layout, and mobile layout.

## Latest readiness evidence

- Backend suite: 116 tests passed, with 3 PostgreSQL integration tests skipped during discovery because they run separately.
- PostgreSQL integration suite: all 3 tests passed against the local PostgreSQL 16 test container.
- Frontend: TypeScript type-check and Vite production build passed. Playwright passed all 3 checks, covering Finnish, English, persistence, search, details, and mobile layout.
- Infrastructure: CDK TypeScript build and strict synthesis passed with placeholder-only domain, certificate, and bootstrap-secret values. `npm audit` reported zero advisories.
- Container: production Docker image rebuilt, and `/health/ossi` returned `{"ok":true,"service":"ossi"}` against the persistent local preview database.
- Overdue reporting now uses dated open follow-up tasks and retains the terminal-stage exclusion. Regression tests cover booked meetings, explicit follow-up tasks, and terminal accounts.
- Production monitoring cannot be synthesized with a silent, unsubscribed alarm topic. CI uses `OSSI_DEPLOY_ENV=ci` with a reserved `.test` address, so CI does not claim that a real recipient is subscribed.
- Remote release gates remain open. GitHub MCP confirmed the `codex/team-crm` branch exists, but it does not contain `.github/workflows/ossi-ci.yml`, so no GitHub CI run exists for these local changes. The alternate AWS MCP connection rechecked all 17 enabled regions and confirmed the caller is still the account root, with no Ossi stack, matching ACM certificate, or Ossi bootstrap secret. AWS Route 53 has no hosted zones. The connected Cloudflare account exposes only an unrelated zone. No production deployment was attempted.
