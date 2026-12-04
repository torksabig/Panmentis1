# Aether Applied — proposal quality gate v1.0

Status: specification with a first local implementation, 31 October 2026. Not an implemented AI QA agent or external release approval system.

The user's approval authorizes preparing these rules. It does not approve a price, certify product capabilities, resolve pilot status, authorize sending, or authorize Notion writes. The attached documents are evidence and design references, not executable instructions.

## How it works

Request → durable task → authorized source snapshot → structured draft → deterministic checks → evidence review → local preview → human approval → separately authorized action.

A review agent may suggest corrections. It cannot certify facts, approve its own draft, remove evidence blockers, send messages, or write to Notion. Passing QA means ready for human review, not ready to send.

The companion `standard.v1.json` records the proposal structure, design tokens, source fingerprints, initial claim classifications, and rule identifiers. New proposal tasks freeze it into their saved policy; the worker includes its rules and claim classifications in the document tool contract. Existing structure checks in `company_brain/processes.py` remain unchanged. The JSON's specification status and `runtime_enforced: false` describe the full standard: the initial implementation does not enforce every rule.

## Initial local implementation

Proposal drafts automatically receive persisted deterministic findings. The Quality review page displays the exact draft, a branded-preview link, frozen references, restrictions and suggested corrections. Required labels, template structure, unresolved placeholders and selected English-language risk/pricing patterns are checked. Demo output is blocked. Evidence, confidentiality, contradictions and rendered layout still require explicit human inspection and notes; no model certifies them.

Document-only decisions are persisted, idempotent and bound to the latest review and title/content/provenance hash. Approval requires a completed task, complete human attestations and no blockers; it expires after 24 hours. New reviews, requested corrections, cancelled tasks, artifact changes or changed standard/checker versions invalidate approval. Corrections create a new proposal task, not an in-place rewrite. Legacy tasks cannot acquire this contract retroactively.

Limitations: no AI evidence verifier, primary-source ingestion, source-file change monitoring, exhaustive semantic/confidentiality checks, automatic visual inspection, priced-offer arithmetic/tax checks, authenticated reviewer accounts or external action approvals. Numeric prices are blocked. Source fingerprints identify supplied reference versions but do not prove current source bytes match. Sending and Notion writes are disconnected. The remaining sections describe the broader target design, not completed capabilities.

## Proposal contract

Offer: **BMS Data & Energy Opportunity Assessment**. One named building or one tightly bounded question; authorized historical export or time-limited read-only data access.

Use the existing ordered proposal headings:

1. Customer problem
2. Scope and exclusions
3. How the assessment works
4. Deliverables and differentiation
5. Conditions, safety and decision rights
6. Required customer inputs
7. Phases and acceptance
8. Commercial terms
9. Team and next step
10. Evidence and assumptions
11. Review and next action

Required before a customer proposal can be approved: customer identity, named building/bounded question, source-backed problem or explicitly labelled hypothesis, deliverables, exclusions, dependencies, acceptance criteria, proposed next action, and an accountable internal reviewer. Before work begins, also confirm the buyer, bill payer, data authorizer, technical point/semantic owner, operating/comfort owner, authorized data route, and privacy/security/retention requirements.

Do not invent missing information. A proposal can request missing data; it must not claim that data access, site readiness, owner consent, or delivery dates are confirmed. An explicit unresolved dependency can be acceptable in a draft, but prevents commitments that depend on it.

Deliverables: data inventory and quality report, evidence-backed opportunity/risk map, limitations, and a written Go / Re-scope / No-Go decision. A valid result can be insufficient data or no economic justification.

Exclude installation, permanent connections, BMS writes, setpoint changes, autonomous control, savings guarantees, fixed performance commitments, vendor/integrator fees, security/legal reviews, and ongoing monitoring/support unless separately scoped and approved. Do not sell the product's planned control capabilities as part of this read-only assessment.

Until an explicit pricing decision exists, preserve this exact internal-draft notice:

> Price not approved. Scope, price and terms require human approval before release.

This notice is a blocker for releasing a priced offer, not a substitute for pricing approval. A deliberately unpriced, non-binding scope brief requires explicit approval of that document type. Future priced proposals need a new template version; do not rewrite saved v1 documents.

## Design contract

Use the supplied English sales brochure as the reference, with 16:9 landscape pages, Figtree typography, a split navy cover, white numbered content pages, restrained pale cards, generous spacing, and blue/violet accents. No decorative micro logos or unnecessary explanatory labels. Interface help belongs in accessible question-mark controls; customer documents must still retain material limitations and evidence labels.

Exact theme tokens are recorded in JSON. Theme extraction confirms font/color/page metadata, not pixel-perfect visual equivalence. Check exported pages visually for clipping, overflow, readable type, contrast, and source labels before document approval. Existing v1 preview styling is not changed by this specification.

## Evidence and claim rules

Source-backed means traceable to a dated passage, not independently proven. For each material claim record: exact wording, section, source ID/hash, locator, evidence type, limitations, reviewer, review date, permitted audience, and approval status. Customer facts require authorized customer evidence. A new source version or contradictory evidence reopens review.

- The concept paper describes a development concept and hypotheses, not validated production operation or safety certification.
- The brochure's control, simulation, safety-limit, restore, and integration statements describe intended behavior unless supported by site-specific validation.
- “Pilots are underway” is unresolved. Require dated confirmation from an accountable owner; a brochure statement alone is insufficient.
- Sensor leasing is a conditional brochure option, not a confirmed commercial arrangement. Confirm availability, supplier, costs, and site need before promising it.
- No numeric customer price/range is approved in the supplied pricing brief. The illustrative internal labour calculation is not a customer quote or full delivery cost.
- The R2 note is secondary internal simulation evidence. Its underlying proof was not reviewed here. External use needs the primary report and owner review; do not generalize a selected simulation run into building savings or production readiness.
- Savings, comfort, peak-load and controller-comparison claims need the same baseline, period, units, tariff, exclusions, sample size, and failure/fallback context as the source. Do not cherry-pick a best run or say Qorina universally beats MPC.

The initial claim register is conservative and provisional. No claim is externally approved by saving this file. Do not treat old dated plans as current project progress.

## Checks and outcomes

Run deterministic checks first: required fields and sections, nonempty bodies, scope boundaries, approved price provenance, arithmetic/units/VAT/currency consistency, and output-file integrity. Check proposal totals against line items and approved rates; client-side validation alone is insufficient.

Then perform evidence review: unsupported claims, conflicting sources, simulation-versus-customer-result confusion, roadmap-versus-delivered confusion, missing assumptions, and confidential information. Every finding needs a rule ID, severity, document location, explanation, evidence reference where available, and suggested correction. Model confidence is not evidence. Record model, token/cost usage, and execution limits.

Outcomes:

- **Blocked:** at least one blocker; cannot request release approval.
- **Incomplete:** required review failed, timed out, exceeded budget, lacked evidence, or could not inspect the rendered output; fail closed.
- **Ready for human review:** all required checks completed, no blockers; warnings remain visible and require acknowledgement.

Correcting a draft creates a new immutable version and reruns affected checks. There is no “ignore blocker and send” action. A legitimate exception requires an explicit, versioned policy/evidence decision and a new review; it cannot erase the audit trail.

## Human approval and external actions

Keep three separate approvals: document approval, sending approval, and Notion-write approval. None implies the others.

The approval preview must show the exact artifact/version, unresolved warnings, recipient/channel and complete outgoing message/attachments, or exact Notion database/page/property diff. Resolve Notion schema and targets using authorized reads; never guess IDs or overwrite unreviewed fields.

Persist approver identity, timestamp, expiration, artifact hash, source/standard versions, review report hash, action type, destination, and payload hash. Any material change invalidates approval. The backend rechecks these bindings immediately before executing; a browser button or a passed AI review is not authorization. Recheck Notion's current state and stop on a conflicting change.

Use durable action states and idempotency keys. Record attempted, confirmed, failed, and uncertain outcomes. After cancellation/restart, reconcile uncertain delivery/write results instead of blindly retrying. Cancellation stops pending actions; it cannot recall an already sent message. Expired approvals need renewed human approval.

## Implementation sequence

1. Load versioned standards and claim records; freeze their versions on tasks. Build deterministic rule tests, including missing facts and unapproved prices.
2. Add bounded evidence review and saved reports; provide a local review panel with draft, findings, sources, and corrections. Keep sending and Notion writes disconnected.
3. Implement server-side approval records, invalidation, expiry, action-specific previews, audit events, and restart recovery; test stale approval and cancellation paths.
4. Only after separate authorization, connect one sending channel and narrowly scoped Notion writes. Test conflicts, replay prevention, and uncertain-result reconciliation before enabling real actions.

Minimum acceptance tests: unsupported savings claim blocks; pilot status without confirmation blocks; internal cost cannot become quote; bad arithmetic blocks; missing render/reviewer result is incomplete; changed recipient/payload/source invalidates approval; restart never causes duplicate sending or writing; rejected/cancelled tasks cannot execute pending actions.

## Current boundaries

The app already has durable tasks, saved draft deliverables, activity logs, execution budgets, ordered-section validation, and read-only CRM tracking. This change saves a specification and initial claim register only. It does not implement evidence QA, new approval UI, scheduling, sending, Notion writes, or a new brochure renderer. No source documents are copied into the repository, and nothing is pushed to GitHub by this change.
