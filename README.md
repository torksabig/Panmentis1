# Aether Applied Automation Backend

> **Panmentis backend — English | Suomi**
>
> This repository contains the Panmentis/Aether Python app; it is not the Twenty CRM
> source tree. Local mode remains a **single-user, localhost-only** preview. The AWS
> stack now implements a Cognito-authenticated, PostgreSQL-backed single-company
> deployment foundation, but it has not yet been deployed or verified in a company
> account. Do not treat it as production-ready until login, shared persistence,
> backup-restore, and rollback steps have been exercised.
>
> See [Open-source and team-workspace plan](docs/open-source-workspace-plan.md)
> for the current status, configuration principles, release gates, and implementation
> milestones.

Panmentis source code and documentation are licensed under Apache-2.0; see
[`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Research/contact datasets, generated
reports, and imported materials are excluded from that grant. Review those files
before redistributing the repository. No Twenty source code is included here.

**Suomeksi:** Tämä repositorio sisältää Panmentis-sovelluksen, ei Twenty CRM:n
lähdekoodia. Paikallinen tila on yhä yhden käyttäjän SQLite-esikatselu. AWS:n CDK
määrittelee Cognito-tunnistautumisen, jaetun PostgreSQL-tallennuksen ja erillisen
työntekijän yhden yrityksen julkaisua varten, mutta sitä ei ole vielä julkaistu tai
varmennettu yrityksen AWS-tilillä. Älä pidä sitä tuotantovalmiina ennen kirjautumisen,
yhteisten tietojen, palautuksen ja peruutuksen kokeilua. Twenty-liitin on vain lukeva.
Katso
[avoimen lähdekoodin ja tiimikäytön suunnitelma](docs/open-source-workspace-plan.md).

## Company Brain — Local Durable Workspace

For the dedicated old-laptop pilot, see `docs/laptop-hosting.md`: private localhost
dashboard, independent auto-restarting Linux (systemd) or macOS (launchd) services,
daily verified SQLite backups and SSH-forwarded access. macOS requires the host
user to remain logged in; Linux supports logout via lingering. Neon migration is
not implemented yet.

The root app now serves a general-purpose chat-to-task workspace. Requests become
durable tasks, not work performed inside an HTTP request. A separate Python worker
selects authorized tools, checkpoints model responses and tool results, and saves
Markdown deliverables with model provenance. The existing Supabase health endpoint
and business schema are unchanged.

An optional read-only connector can fetch company records from a self-hosted or
hosted Twenty workspace and inspect the Companies field layout in English or
Finnish. When configured, the Company Brain worker can also use its bounded,
read-only `search_twenty_companies` tool. Open `/twenty/schema` from the dashboard.
Configure `TWENTY_BASE_URL` and `TWENTY_API_KEY` on the server; see
[the Twenty connector guide](docs/twenty-connector.md).

### Start the preview

Install `requirements.txt` in your virtual environment, then run these in two terminals:

```sh
source .venv/bin/activate
python app.py
```

```sh
source .venv/bin/activate
python -m company_brain.worker
```

Open `http://127.0.0.1:5000`. `PORT=5050 python app.py` selects another port.
For a single queued task, run `python -m company_brain.worker --once`.
Default **demo mode is deterministic**, makes no AWS calls, and creates an explicitly
labeled demonstration artifact. It does not perform AI research or generate real answers.

### Enable Bedrock inference

Set `BRAIN_MODEL_MODE=bedrock`, `AWS_REGION`, and an accessible, Converse-compatible
`BEDROCK_MODEL_ID` in `.env`. Configure **both** token prices for that exact model in
USD per million tokens: `BEDROCK_INPUT_USD_PER_MILLION` and
`BEDROCK_OUTPUT_USD_PER_MILLION`. No model or price is silently selected. Use an AWS
profile/session or a workload IAM role through the standard boto3 credential chain;
do not put credentials into a task or browser. The app only displays the configured
mode; it does not prove model connectivity. Restart both app and worker after changes.

The model must support `CountTokens` with Converse inputs and text-only Converse
responses. If token counting fails, inference fails closed. The worker counts the
exact messages and system prompt, reserves input cost plus the maximum output cost
atomically, and reconciles the reservation with returned usage. Use standard on-demand
inference with verified prices; special pricing, thinking modes, caching and provider
tools are not enabled. Grant only the required Bedrock invocation/token-counting
access for the configured model/profile. No AWS resources are provisioned by this app.

### Enable the company Kimi MCP route

The worker can use the configured Kimi MCP endpoint with
`BRAIN_MODEL_MODE=kimi_mcp`, `KIMI_MCP_ENDPOINT`, and a server-only
`KIMI_K3_MCP_TOKEN`. Set `BRAIN_MCP_CALL_USD` to a conservative per-call budget
reservation. The endpoint does not return token usage to this client, so cost is
tracked at that configured fixed reservation rather than as provider-reconciled
tokens. The worker keeps its existing task, daily, tool, and deadline limits.
Never put the MCP token in browser settings or a task prompt.

### Authority and execution guarantees

- Server configuration controls task/daily budgets, model/input/output/tool-call
  limits, wall-clock deadlines, and tool grants. Clients cannot change them.
- Tools are explicitly granted per task. They include `calculate` (bounded arithmetic),
  `save_document` (internal Markdown deliverables), and optionally
  `search_twenty_companies` (name/domain lookup only when a Twenty key is configured).
  Email, CRM writes, arbitrary code execution, and deployment actions are not enabled.
- SQLite WAL persists local development data. Setting `BRAIN_DATABASE_URL` or the
  `BRAIN_DATABASE_HOST` family selects PostgreSQL for shared deployments. HTTP
  submissions require an idempotency key; PostgreSQL worker claims use row locks so
  multiple workers do not claim the same task.
- Worker leases heartbeat and carry fencing tokens. After a crash, a worker reclaims
  the expired lease (normally within 30 seconds). Deadlines include time spent down.
  Transient provider failures retry with bounded backoff, at most three claim attempts.
- Cancellation is durable and blocks subsequent tool/checkpoint commits. It cannot
  abort an already-running Bedrock HTTP request. A lost/cancelled/timed-out response
  retains its worst-case reservation because its charge is uncertain. Model inference
  itself may repeat after recovery; external side effects are deliberately not enabled.
- Daily budgets aggregate this local workspace's reservations in UTC. Budget figures
  cover model inference using configured prices, **not** AWS infrastructure, taxes,
  external tools or independent AWS callers. Partial deliverables survive failures,
  cancellation and limit exhaustion; exhausted tasks stop with status `limited`.
- Deliverables include model/mode provenance, not independent factual verification.
  Activity and usage are inspectable through `/api/tasks/<id>`.

### Scope and production boundary

`AUTH_MODE=local` keeps the laptop preview loopback-only. The AWS CDK profile now
defines Cognito-hosted MFA sign-in, ALB authentication, PostgreSQL, separate web and
worker services, private database access, managed secrets, and automated RDS backups.
It is a single-company deployment foundation; it is not a multi-tenant SaaS. See
[`infra/cdk/README.md`](infra/cdk/README.md) for setup and current limitations. Do
not call a deployment production-ready until the CDK stack has been synthesized and
deployed in the owning company account, employee sign-in and shared task persistence
have been checked, and restore/upgrade procedures have been exercised.

Run the isolated tests (no AWS or Supabase network calls):

```sh
python -m unittest discover -s tests -v
```

This is the first backend shell for the Aether automation and AI-agent project.

### Slack Events pilot

The repository includes a narrow Slack Events API bridge in
`company_brain.slack_bridge`. It verifies signatures, rejects stale requests,
filters an explicit channel allowlist, deduplicates `event_id`, and records
`action:` messages in the local SQLite action register. It does not perform
arbitrary AI work or send replies unless `SLACK_SEND_REPLIES=1` and a
`SLACK_BOT_TOKEN` are explicitly configured.

Run it locally with:

```sh
source .venv/bin/activate
python -m company_brain.slack_bridge
```

The endpoint is `/slack/events` on port 5051. With replies enabled, an
`@Aether Assistant` mention or direct message receives an immediate
acknowledgement and the Kimi worker posts the reasoned result in the thread.
Enable both `app_mention` and `message.im` subscriptions in Slack. Slack still needs a public
HTTPS endpoint or managed tunnel to deliver events to a laptop.

The queued actions can be processed by the Kimi MCP brain with a separate
worker:

```sh
source .venv/bin/activate
python -m company_brain.slack_worker
```

The worker uses the routed `model_chat` tool with `model=auto`, records the
returned reasoning in the action register, and keeps external actions disabled.

The intended architecture is:

- Notion: human-facing company shell
- Python/Rust workers: production sync and agent execution
- Postgres/Supabase: structured company memory
- n8n: workflow sketchpad and prototype layer
- Onyx/local AI/ChatGPT: intelligence and retrieval layer

## Versioned Process Templates

The chat's process selector supports 14 manual draft workflows: commitments,
account progression, data readiness, weekly briefs, assessment delivery, claims
review, delivery economics, engineering/AI operations, bounded opportunity watches,
discovery, outreach/data requests, assessment proposals, partner briefs and findings
reports. `/api/processes` exposes each template's suggested trigger, required inputs,
ordered sections, evidence rules and design contract. These triggers are descriptive;
no scheduler, automatic source ingestion, CRM updates or external sending is enabled.

Each task freezes its selected template in the durable execution policy. Idempotency
keys bind both objective and process. The worker validates exact section order,
nonempty bodies and fixed commercial notices before saving a process deliverable,
and refuses completion without one. General tasks retain their original behavior.
Invalid model documents fail safely rather than silently changing the template.

Branded previews follow the supplied Aether sales brochure's split navy cover,
white landscape pages, violet accents, pale cards and spacious typography. Open
**Branded preview / PDF** on a process deliverable and use **Print / save PDF** in
the browser. This is a print-ready HTML view, not a server-generated PDF attachment.
Long content can span additional printed pages. Text is HTML-escaped; arbitrary
model HTML is never executed. Template definitions live in
`company_brain/processes.py`; layout rules live in `static/process_document_v1.css`.
Keep the v1 stylesheet unchanged when introducing a future design version; add a
new versioned stylesheet and renderer selection instead of restyling saved v1 work.

Version 1.0 is a proposed baseline for review, not a record of commercial approval.
The reference PDF establishes style only: its control capabilities, pilot status,
savings and pricing are not imported as approved facts. Proposals retain an
unapproved-price notice. All outputs are drafts; structure validation does not verify
facts or catch every unsupported claim. Human review must precede customer release.
Demo mode produces empty-evidence scaffolds with explicit demo labels, not real
proposals or completed business analysis. Bedrock remains subject to existing budgets.

## Local proposal quality gate

`docs/quality-gate/README.md` defines the assessment proposal contract, evidence
checks, brochure-derived design rules, and separate document/send/Notion approvals.
`docs/quality-gate/standard.v1.json` saves source fingerprints, initial claim
classifications and rule IDs. New proposal tasks freeze that standard and save
deterministic review reports alongside their draft. Open **Quality review** on a
proposal deliverable to inspect the exact text, branded preview, findings and frozen
source/claim register. Record reviewer notes and evidence/layout/unpriced-scope
confirmations, then approve the document only or request changes.

Approval requires a completed task and no blockers or incomplete checks. Decisions
and activity survive restart; approval expires after 24 hours and becomes invalid
after a new review, requested corrections, task cancellation, changed artifact or
changed standard/checker version. Corrections require a new proposal task; the
saved draft is not edited. Legacy tasks need a new task to adopt the standard.

This is a conservative, English-text gate plus human attestations, not an AI
fact-checker or full implementation of every specification rule. Numeric prices
are blocked rather than arithmetically validated. Source files are not imported
or monitored for changes. Reviewer identity is self-declared in this localhost-only
app. Demo drafts cannot be approved. Sending and Notion writes remain disabled;
document approval never authorizes an external action.

## Legacy read-only Notion CRM tracking

The dashboard reuses the existing **CRM — Databases** Deals, Pipelines and Pipeline
stages data sources. Mapping and exact required properties live in
`company_brain/crm.py`. It does not create another CRM or modify Notion.

- **Refresh** manually reads all pages and saves an atomic SQLite snapshot.
- **Next actions**, **Overdue**, **Missing info** and **Pipeline** are local views.
- Checks identify missing owners, company links, actions, dates and stage/pipeline
  inconsistencies. They are deterministic checks, not an AI QA agent.
- Due dates use Europe/Helsinki time; on-hold and closed deals are not overdue.
- Restarting preserves the snapshot. Failed, incomplete or schema-incompatible
  reads preserve previous data and show a warning. Snapshots older than 24 hours
  are marked stale. No snapshot is never represented as zero deals.

Set `NOTION_TOKEN` in local `.env` to a valid Notion integration secret with **read
content** permission, and share **CRM — Databases** with that integration. Restart
the Flask app, then click Refresh. Do not paste credentials into chat. The connected
Notion chat plugin is separate from this server-side credential. A present token
is not proof of authorized access; the dashboard reports 401/403/404 explicitly.

Reads are limited to 90 seconds, 15 seconds per HTTP request, 8 MiB per response
and 5,000 records per source. All requests target the fixed Notion API; redirects
are refused. `GET /api/crm` returns only cached data. `POST /api/crm/refresh` requires
the same localhost/same-origin guard as task submission. CRM data stays local in
the existing task database, so protect that database and backups accordingly.

This phase tracks Deals, including unassigned deals; it does not yet surface all
Companies or Contacts without deals, ingest meeting notes, attach CRM context to
task prompts, schedule work, use Bedrock for QA, or write next actions back to
Notion. Those steps need explicit permissions and an approval workflow.

## Local Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Put the real Supabase and Notion values in `.env`.

## Database Setup

Open Supabase SQL editor and run:

```sql
-- paste db/schema.sql
```

## Run

```sh
source .venv/bin/activate
python app.py
```

Then open:

```text
http://127.0.0.1:5000/
http://127.0.0.1:5000/health/supabase
```

## First Workflow To Build

Call note or meeting summary -> AI extraction -> `interactions` row -> update `opportunities.next_step` -> push missing-field warning back to Notion.

## Filtered Building-System Data

BMS and Building Brain material stays in the original research files. Separate,
non-overlapping primary views live in `data/filtered-building-systems/`; nothing is removed
from the original data or its existing ingestion pipeline.

- `bms_sources.csv` and `bms_records.jsonl` select building-energy research context without explicit Building Brain mentions.
- `building_brain_sources.csv` and `building_brain_records.jsonl` select explicit Building Brain mentions.
- `shared_context_sources.csv` and `shared_context_records.jsonl` separate reference and operational material.
- `screened_records.jsonl` consolidates exact duplicate payloads within each category/topic, keeping every source occurrence in `provenance`.
- `raw_records.jsonl` retains every original record, including duplicates.
- `category_*.jsonl` separates companies, contacts, evidence, city results, opportunities, queues and supporting records; use either these or the topic views, not both together.
- `screening_report.md`, `field_differences.jsonl`, `company_overlaps.jsonl`, and `similar_documents.jsonl` flag overlaps for review, without merging different values.
- `workspace_inventory.csv` and `workspace_duplicates.jsonl` inventory this workspace and identify identical files. Non-research files, including PDFs and images, receive hash-only checks, not content review. Secrets are not read.
- `summary.json` records counts and classification limitations.

BMS tagging identifies research context, not a verified installation or qualified
customer. Building Brain is not inferred from generic BMS references. Documents
are linked in the catalogs rather than converted into factual claims. Each record
has a category (company, contact, evidence, opportunity, queue, reference or run
metadata). Secondary topic labels may overlap, but primary record views do not.
Different confidence, date and contact values remain separate and require review.

Refresh locally, without network access or source changes:

```sh
cd municipal-building-energy-research
python3 -m research.filter_data
```

Only the generated view files are replaced on refresh. Filtering currently covers
this workspace's building-energy research folder; broader workspace files are
checked for exact copies only. External accounts and other projects are not screened.

