# OSSI — Engineering Implementation Work Order

**Owner:** Teodor / Panmentis
**Status:** 26 December 2026, 18:45 Helsinki
**Product goal:** An AI-first business workspace that unifies CRM, tasks, company knowledge and governed AI execution. Macro is an interaction reference, not a source of mock data or an exact implementation.

## Baseline and release process
- Published baseline: Panmentis1 draft PR #5, codex/ossi-unified, commit 42ac13d, prior CI green.
- Verified preview: Macro-style rail and contextual navigation, Home composer, session-only Intelligence conversations, real read-only CRM answers and clickable sources, responsive scaling, Home activity.
- One active writer. Work against verified branch in an isolated synthetic checkout. Qorina generates implementation/test code via abstract prompts only; runner applies reviewed output and reports exact tests. Do not send proprietary source, records, credentials, or communications to model.
- GLM 4.7 Flash for atomic tasks, Qwen3 Coder / Devstral for non-premium corrections or complex implementation; no premium model unless explicitly authorized. Track tokens and actual spend if available. No retention-policy changes.
- Every ticket: specify contract → generate → inspect → apply smallest reversible change → compile/test → verify real UI → package only intended files. Reject fake functions and unknown/zero conflation. No push/merge/deployment without applicable authorization.

## Priority revision — 26 December 2026, 18:25 Helsinki

**OSSI Intelligence is the immediate next major deliverable.** After P0, prioritize P5 and the lead-research portion of P2 before further general workspace polish. Projects and Documents extend the tool catalog when their real services become available. Every user gets an individual, permission-scoped assistant, not a generic chatbot.

### Agent console
- Retain the verified Macro-inspired interaction patterns: contextual history/sidebar, centered command composer, pinned/recent conversations, compact workspace scaling. Add real @record context, /skills, tool execution timeline, citations, result tables and approval cards. Only display enabled providers and tools. Use original OSSI-native SolidJS components; Macro's local source is AGPLv3, so avoid incorporating it into the private application without licensing review.
- Create persistent per-user and tenant-scoped conversation, message and run-event storage with bounded retention, cancellation and an optional temporary mode. Authenticate and authorize each operation.
- Connect Qorina server-side via protected configuration, initially low-cost GLM; support structured plans and typed tool calls, max rounds/tokens, retry/cancel and sanitized failures. Do not send private source, customer records or communications to external models without explicit appropriate authorization. No browser-side secrets.
- Optional local Hermes/Ollama worker, pulling scoped jobs with leases and fallback to authorized cloud providers; no public local endpoint. Durable jobs, deduplication, audit and rate/budget ceilings.

### First six capabilities and subsequent skills
- CRM search, overdue follow-ups, pipeline and recorded signals; my assigned open work; reports summary. The isolated Qorina-generated registry passed 24+ strict synthetic assertions for permissions, input validation, handler isolation and output shape. **Not integrated:** implement lazy authenticated adapters and end-to-end tenant/role tests. Do not claim a live model connection.
- Lead research: approved web/MCP connectors, source URL/date and company identification, Panmentis ICP qualification, decision-makers and verified public work numbers (direct vs main number), buying signals and call reasons. Unknown facts explicitly marked; deduplicate Y-tunnus/domain and exclude suppressed/existing records before draft import. No fabricated data or outreach.
- Summaries/reports: quote source records and date range, use verified CRM metrics, distinguish confirmed meetings from proposed, no invented financial figures. Draft company briefs, meeting summaries and weekly reports.
- Personal assistant: own assigned tasks, follow-up suggestions, individual context and routine scheduling. Role-bound actions, preview changes, explicit approval for external or sensitive actions, audit and idempotent application. No arbitrary shell/database execution or permission escalation.
- E2E acceptance: find 25 eligible OEMs → sourced and deduplicated draft CRM import; weekly report → actual records and citations; today briefing → signed-in user's tasks; rejected/unauthorized calls never execute; model/API outages are visible and recoverable. Verify with synthetic data before any live rollout.

### Execution order
1. P0 baseline publication and CI.
2. P5a authenticated six-tool adapters and tests.
3. P5b persistent conversations, events and native command console.
4. P5c protected Qorina model gateway, source-linked tool loop, synthetic evaluation.
5. P2/P5d research, reports, signals and reviewable CRM drafts.
6. P6 personal routines, Hermes/Ollama optional worker, durable runs and approved actions.
7. Remaining workspace improvements, Projects, Documents and P7 security/production acceptance.

## P0 — Preserve and publish verified baseline
- Verify latest GitHub head and apply consolidated patch once; check file list and hashes.
- Run frontend type-check/build, backend checks and CI. Preserve draft PR and leave main untouched.
- Acceptance: remote head verified, CI successful, no live database changes.

## P1 — Macro-style workspace
- P1a **Verified locally:** dynamic secondary sidebar; existing role-aware routes, AI-first Home, searchable assigned-task feed grouped by real due date, click opens canonical task; no fabricated activity timestamps.
- P1b **Next:** universal Create palette with only currently implemented actions (company/task forms and new conversation); search, keyboard navigation, Escape, focus restoration, permission-aware action visibility. No record created until user submits existing form.
- P1c: contextual search and split details; existing company drawer and task records; safe deep links/keyboard navigation; mobile fallback.
- P1d: real chronological activity feed when timestamps exist, scoped unread/action state and reversible completion. Home composer remains available.
- Acceptance: desktop/tablet/mobile, 14px navigation/56px rail/256px sidebar, no horizontal overflow, existing search and keyboard functions work. Unauthorized routes/actions unavailable via direct URL and API.

## P2 — CRM and GTM
- Score coverage and actual opportunity value: unknown is not zero; score source/evidence timestamp; sort missing values predictably. Display call reason and buyer signal.
- Import pipeline with stable company/contact IDs and source provenance, deduplicate using business ID/domain; preserve existing owner, call history, opt-outs, follow-ups.
- ICP screen, prospect enrichment, decision-maker and verified public work contact workflows, review queue.
- Acceptance: synthetic duplicate import does not overwrite human fields, clear source evidence and role-gated record updates; no outbound sends by default.

## P3 — Projects
- Tenant-owned project model, stable UUID, customer association, owner ID, status, due date, milestones and actor history. SQLite/PostgreSQL migration compatibility.
- Link existing tasks canonically, do not copy tasks or delete them by archive/cascade. Archive and restore prior state.
- List, project details, milestone progress, linked task creation, owner and due-date filtering.
- Acceptance: create/edit/archive/restore, one task appears once in Home/Tasks/Project, role/tenant isolation validated.

## P4 — Documents and knowledge
- Permission-scoped document metadata, project/company links, uploads, immutable version history and revocation. No actual user files in test fixtures.
- Search only authorized entities; source links open the right record. Implement retention and deletion workflows.
- Acceptance: separate users/tenants cannot retrieve links or versions they lack permission for.

## P5 — Intelligence harness
- Typed server-side OSSI tool registry, allowlisted typed args, actor and tenant authorization checked server side. Start with read-only CRM, tasks, projects and documents.
- Real Qorina provider gateway via protected configuration, model menu with available models only; timeouts, max steps/tokens, cancellation, provider failures. Persist chat scoped to user/org with retention, explicit temporary mode.
- Record tool-call events/tool results, citations, accessible source links, draft proposed changes. Separate planning from execution.
- Approval gateway: validate intent, authorizations, explicit approval for external/sensitive writes, recheck state on commit, audit/replay protection.
- Acceptance: synthetic query returns real authorized sources, injection content cannot invoke tools, no secrets exposed, disabled capability never appears as working.

## P6 — Agent and routine management
- Worker jobs with leases/heartbeat, durable run state, bounded retries and deduplication. No duplicate follow-up or outreach.
- Private optional Hermes/Ollama worker pulls scoped jobs from OSSI, cloud Qorina fallback when allowed, rate/cost caps and audit.
- Web search citations, approved MCP server registry with connection capabilities and scoped credentials.
- Sales assistant: prioritize lead, draft follow-up only, stop when reply or opt-out; scheduled daily briefing. Operations/finance/marketing assistants follow same authorization model.
- Acceptance: simulated worker outage/fallback, cancel/resume safe, approvals and opt-out respected, dashboards show actual jobs and costs.

## P7 — Production acceptance
- Auth/tenant/role browser and API tests, migrations, backup and restore, logging/monitoring, secrets and least privilege.
- Reconcile old CRM and active queue before cutover, preserve history and IDs, test one record and rollback; team acceptance.
- Review January 8 checkpoint, aim for a usable January 18 staging milestone, not an unconditional production promise.

## Current run
The program backlog was sent to Qorina MCP using GLM 4.7 Flash. P1a accepted after non-premium Qorina correction, compiled and browser-tested against real synthetic assigned tasks: exact two records grouped today, search no-match and matching counts, opening a task navigates to actual Tasks view. Remaining date groups and role-specific browser tests pending. This work order is published for review on draft PR #5; no merge or deployment. Current live model gateway remains unimplemented.
