# Aether Applied Company Brain — Automation Plan

Date: 3 November 2026  
Status: Proposed implementation roadmap; not authorization to send messages, change Notion, deploy services or incur model costs.

## 1. Objective

Turn leads, meetings and building information into reviewed next actions and reusable deliverables across:

**Sales → assessment → proposal → project delivery → verified results → customer follow-up**

Prioritize fewer missed commitments, faster proposal preparation and safer customer communication. Company Brain supports decisions; it does not replace accountable owners or control building equipment.

## 2. Current foundation and gaps

The repository already contains:

- A local chat-to-task dashboard and independent worker.
- Durable SQLite tasks, checkpoints, cancellation, recovery, activity logs and deliverables.
- Configured Bedrock budgets and execution limits; deterministic demo mode by default.
- A first proposal quality gate with local, document-bound human decisions.
- Read-only Notion CRM snapshot tracking.
- Linux/systemd and macOS/launchd hosting scripts and verified SQLite backup support.

These are local capabilities, not proof of live credentials, deployed hosting or successful external integrations. The existing proposal standard is only partially enforced. Numeric customer pricing remains blocked until an approved pricing contract and checks exist.

Missing capabilities include meeting ingestion, automated scheduling, comprehensive evidence verification, approved-price arithmetic, authenticated multi-user review and approval-gated external actions. Neon migration is not implemented.

Reuse the current CRM and quality-gate foundations rather than creating competing trackers or a second approval system. Treat Notion as the source of truth for commercial records; Company Brain owns execution history, source snapshots, drafts and review records.

## 3. Priorities

| Priority | Workflow | Business benefit | Initial boundary |
| --- | --- | --- | --- |
| P0 | Next Actions dashboard | Fewer forgotten leads and commitments | Read-only CRM; internal suggestions |
| P0 | Structured proposal preparation | Faster, consistent proposals | Draft and review only |
| P1 | Meeting-to-action capture | Less administration; clearer accountability | Authorized notes; suggested actions |
| P1 | Building assessment preparation | Better input quality before engineering work | Missing-data checklist; no control access |
| P1 | Project kickoff and handover | Fewer gaps between sales and delivery | Approved scope to internal checklist |
| P2 | Weekly company review | Visibility into stalled work and approvals | Evidence-linked internal report |
| P2 | Customer progress reporting | More consistent communication | Reviewed drafts only |
| P3 | Energy-performance evidence workflows | More defensible product and savings claims | Validated data and engineering review |

## 4. Phase 0 — Agree contracts and establish a baseline

- [ ] Name an accountable commercial owner, delivery owner and technical reviewer. One person may hold several roles during the pilot.
- [ ] Inspect the existing Notion Deals, Pipelines and Pipeline Stages schemas and identify where ownership, next actions and dates are stored.
- [ ] Agree required lead/project fields, stage definitions and stale-record rules. Present proposed schema changes for approval; do not apply them automatically.
- [ ] Confirm authorized product facts, evidence sources, confidentiality rules and document retention requirements.
- [ ] Approve the proposal structure and brochure-derived design rules using the existing quality-gate standard.
- [ ] Establish an owner-maintained pricing policy: permitted offer types, rates, units, currency, VAT treatment, discounts, validity and exclusions.
- [ ] Measure current proposal preparation time, leads without next actions and overdue follow-ups before setting improvement targets.

**Exit criteria:** Owners accept the contracts; unresolved product capabilities and prices are explicitly marked unavailable. No commercial claims are approved merely because they appear in an old brochure.

## 5. Phase 1 — Build the read-only Next Actions workflow

### Implementation

- [ ] Extend the existing CRM snapshot view with owner, next action, due date, missing fields and snapshot age.
- [ ] Distinguish missing information from intentionally absent information and failed/incomplete source reads.
- [ ] Add deterministic rules for missing next actions, overdue actions and stage-specific missing inputs.
- [ ] Explain each flag with the source record, rule and observed value; do not infer progress from dates alone.
- [ ] Let the user create a durable task from a selected lead, freezing the relevant authorized CRM context.
- [ ] Provide actions such as prepare follow-up draft, prepare assessment checklist and prepare proposal brief.
- [ ] Separate suggested actions from accepted tasks. Deduplicate using source identity, workflow version and a persisted trigger identity; do not create a new task on every refresh.
- [ ] Preserve human dismissal/resolution state and show stale or inaccessible source data clearly.

### Acceptance criteria

- In isolated tests, missing and overdue actions are identified without changing Notion.
- Refreshing identical data does not duplicate accepted tasks or suggestions.
- Every task links to its CRM source and saved context version.
- Source failures never appear as an empty, healthy pipeline.
- Follow-up drafts remain internal and contain no invented commitments.

**Deliverable:** A daily-use dashboard for pending work, lead context and reviewed next actions.

## 6. Phase 2 — Complete structured proposal preparation

**Workflow:** Customer brief → missing-data check → source-backed facts → scope → approved pricing inputs → branded draft → quality review → human document approval.

### Implementation

- [ ] Reuse the ordered assessment-proposal headings in `quality-gate/README.md` and the versioned `quality-gate/standard.v1.json`.
- [ ] Add structured customer/building inputs, scope boundaries, deliverables, assumptions, acceptance criteria and next action.
- [ ] Stop and request missing required information instead of filling gaps with model guesses.
- [ ] Maintain a versioned facts register with claim text, evidence location, accountable owner, permitted use, verification status and review date.
- [ ] Capture source content or fingerprints with acquisition timestamps; detect changed or unavailable evidence before approval.
- [ ] Freeze template, facts and pricing versions into each proposal task.
- [ ] Implement server-side line-item arithmetic, units, currency, VAT and discount checks only after the pricing policy is approved.
- [ ] Add approved branded output generation and rendered-layout inspection. Agree the first required format before adding multiple export formats.
- [ ] Extend persisted findings with evidence references, severity, document location and suggested corrections.
- [ ] Keep evidence and confidentiality review human-accountable. Optional model QA may identify issues but cannot clear its own blockers or approve a document.
- [ ] Retain document-bound approval, expiry and invalidation; changes to the draft or governing contract require re-review.

### Acceptance criteria

- Missing required facts, unsupported claims and unapproved prices block approval.
- Arithmetic tests cover totals, rounding, VAT, currency mismatches and unauthorized discounts.
- Example outputs match the approved structure and visual reference under human inspection.
- Demo artifacts cannot be approved as customer-ready documents.
- Passing QA or approving a document never sends it or changes Notion.

**Deliverable:** A repeatable proposal workbench with a saved draft, evidence package and review history.

## 7. Phase 3 — Meeting-to-action capture

- [ ] Start with user-supplied, authorized notes before adding a meeting-service connector.
- [ ] Extract decisions, open questions, proposed actions, owners and deadlines with source passages.
- [ ] Mark uncertain speaker identities, ownership and dates as unresolved; do not assign them automatically.
- [ ] Let the user confirm the meeting-to-lead/project association and proposed tasks.
- [ ] Save a follow-up message draft and a proposed Notion change preview.
- [ ] Deduplicate imports by source identity/version and action identity.

**Exit criteria:** Confirmed actions become durable tasks; uncertain actions stay suggestions. Re-importing a meeting does not duplicate work. No email or CRM write occurs.

## 8. Phase 4 — Assessment and project delivery

### Building assessment preparation

- [ ] Define required information by assessment type: building identity, system inventory, data availability, measurement period, units, access authorization and relevant operating constraints.
- [ ] Produce a missing-data checklist, customer questionnaire and bounded assessment brief.
- [ ] Check available exports for timestamps, gaps, duplicate records and known unit inconsistencies.
- [ ] Route uncertain point semantics and engineering conclusions to a qualified reviewer.

### Project kickoff and handover

- [ ] Use only the accepted scope and reviewed commitments to generate the kickoff brief.
- [ ] Record milestones, owners, dependencies, customer inputs, risks and acceptance checks.
- [ ] Include data authorization, technical contacts and operating/comfort decision rights.
- [ ] Flag scope changes for review instead of silently incorporating them.

**Exit criteria:** Each checklist item traces to approved scope or an explicit proposed requirement. Delivery does not inherit unsupported promises from a sales draft.

## 9. Phase 5 — Reports and explicit scheduling

- [ ] Generate on-demand weekly internal reviews from CRM snapshots and task/activity records.
- [ ] Show stalled leads/projects, approaching commitments, failed tasks and pending reviews.
- [ ] Separate verified activity from planned work; include source timestamps and coverage gaps.
- [ ] Produce customer-report drafts using approved project information and permitted evidence.
- [ ] Add durable schedules only after the user selects workflows, cadence, timezone and notification audience.
- [ ] Persist schedule/run identities, bounded retry policy, cancellation and missed-run behavior.
- [ ] Notify only on actionable changes; deduplicate repeated alerts.

**Exit criteria:** On-demand reports are useful before scheduling begins. Restart recovery does not generate duplicate scheduled work or repeated notifications.

## 10. Phase 6 — Approval-gated external actions

This phase requires separate implementation and explicit authorization; it is not enabled by this plan.

- [ ] Implement authenticated reviewer identity and resource authorization before shared use or remote public access.
- [ ] Add narrowly scoped Notion-write and sending capabilities, each disabled by default.
- [ ] Show the exact destination, recipient, document version and proposed field changes before requesting action approval.
- [ ] Bind approval to that exact action payload and its source preconditions, not just the task title.
- [ ] Recheck source freshness, permissions, document validity and approval expiry immediately before execution.
- [ ] Reject changed records or changed payloads and require renewed review.
- [ ] Persist an action ledger and reconcile uncertain external outcomes before retrying. Do not promise exactly-once sending when the provider cannot support it.
- [ ] Test revoked permissions, expired approvals, concurrent changes, cancellation and partial failures.

**Exit criteria:** No external effect can occur without valid action-specific approval. Repeated requests cannot blindly resend or overwrite newer CRM data.

## 11. Later — Energy-performance evidence

- [ ] Define approved datasets and benchmark protocols before running analyses.
- [ ] Validate baseline, period, units, tariffs, weather/occupancy adjustments, exclusions and uncertainty.
- [ ] Separate simulation findings from measured customer results and roadmap capabilities from delivered capabilities.
- [ ] Produce reproducible analysis packages with reviewer sign-off before using results in sales material.

Autonomous HVAC actuation, production control changes and model training are outside this business-automation roadmap. They require separate engineering, safety and validation plans.

## 12. Reliability, privacy and operating cost

- Preserve server-enforced tool permissions, task budgets, bounded retries and cancellation throughout every phase.
- Validate the dedicated-host installation, browser-independent completion, worker recovery and backup restoration before real customer work.
- Linux can use explicit user lingering; the current macOS setup requires a logged-in, awake host. Closing the main device is not the same as powering off the worker host.
- Keep the current single-user app private and localhost-only with SSH forwarding. Do not expose it publicly as a substitute for authentication.
- Keep credentials out of prompts, source control, generated documents and logs. Treat customer notes and database backups as sensitive.
- Use approved retention rules and encrypted off-device backups; local snapshots alone do not protect against disk loss.
- Measure model usage, connector calls, storage and operator review effort. Configured inference budgets do not cover every infrastructure or provider charge.
- Keep SQLite for the pilot. Evaluate Neon/PostgreSQL separately when shared access or hosting needs justify migration; require equivalent transaction, lease, idempotency and budget guarantees.

## 13. Measures of benefit

| Measure | How to measure | Desired direction |
| --- | --- | --- |
| Proposal preparation time | Comparable proposal start-to-review time, including human corrections | Lower |
| Leads without next actions | Eligible active deals lacking a confirmed next step | Lower |
| Overdue follow-ups | Confirmed actions past their agreed due date | Lower |
| Proposal corrections | Review findings by severity and proposal version | Fewer recurring mistakes |
| Handover completeness | Required kickoff fields and acceptance checks present | Higher |
| Reliability | Accepted tasks completed, failed, limited or cancelled; recovery outcomes | Fewer unexplained failures |
| Cost per useful deliverable | Recorded model cost plus measured review effort | Within agreed limits |

Set numeric targets after the baseline and a small pilot. Do not claim time savings or conversion improvements before measuring them.

## 14. First implementation milestone

**Build Phase 1: read-only Next Actions, using the existing Notion snapshot connector.**

1. Confirm the CRM field mappings and owner-approved flag rules.
2. Add missing/overdue/stale indicators and source links to the dashboard.
3. Add user-confirmed follow-up and proposal-brief tasks with frozen CRM context.
4. Verify deduplication, incomplete-source behavior, restart recovery and no external writes.
5. Pilot with a small authorized set of real leads; review usefulness before expanding.

Defer external sending, Notion writes, scheduling and database migration until their prerequisites are satisfied. Implementation of this roadmap starts only when requested; creating this document does not enable any automation.
