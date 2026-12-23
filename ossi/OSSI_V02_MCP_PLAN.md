# Ossi v0.2 — Company OS foundation

Approved work order for the MCP coordinator. Deliver one shared workspace with a personal Home and an independent CRM dashboard. Sales must keep working throughout. The first release covers P0. P1–P3 are sequenced follow-on work.

## Operating rules

- Target torksabig/Panmentis1, codex/ossi-crm-icp. Resolve the current worktree with git worktree list. Read ossi/MCP_WORKFLOW.md, UX-AUDIT.md, ROLLOUT.md and DEPLOY_AWS.md. Check the actual branch, SHA and status before each write.
- Keep one local writer. Remote workers receive only the named files required for their ticket. Return changed_files and test suggestions. Reject unexpected paths, traversal, symlinks, credentials, database files and generated results. Never send customer data. Preserve unrelated work. Do not use the Macro-specific qdev branch target for Ossi.
- Use GLM 4.7 Flash first for routine work and Finnish/English copy. Use MiniMax M2.5 for implementation, Qwen3 Coder for Python, Devstral 2 for review and Kimi K3 for architecture. Reserve Opus for explicit premium approval. Track cumulative spend against €200 including earlier runs. Check remaining funds before paid batches. If uncertain, continue locally. No unbounded retries.
- Each dispatch names one ticket, dependencies, permitted paths, expected output and acceptance tests. Log model, usage, actual cost if available, source SHA, diff, test commands, results and blockers. Retry transient errors twice after checking for prior success. Stop dependent work on failure. Continue independent tickets. No force pushes, main merges, live imports or production deployment.
- States are pending, active, blocked and verified. Only the coordinator marks verified after inspecting evidence. Resume from the last verified SHA. An MCP response alone does not schedule another worker.

## P0.1 — Stabilize the CRM

1. Confirm upstream f4b50330f or inspect subsequent changes. Preserve local commits 50f273e1b and ff784820e. Review the pending Today/Päivä to CRM rename in ossi/src/App.tsx and web-agent-testers/tests/crm-read-only.spec.ts. Exclude SQLite sidecars and test results.
2. Run the checks below. Commit the rename separately, check the exact staged files, push the approved feature branch only after passing checks and verify the remote SHA. If upstream diverges, isolate and reconcile first.
3. Document one reproducible setup for the Flask API, SolidJS frontend and disposable PostgreSQL. Record ports, environment variable names, migrations and reset instructions for test data only. Keep the existing preview intact.

## P0.2 — Unified shell

Start from the reviewed CRM baseline. Work in ossi/src and web-agent-testers/tests. Keep the current Flask contracts and /app/ossi/crm deep link.

1. Extract navigation from App.tsx into a typed module registry and sidebar. Use stable IDs independent of translated labels. Separate active route, expanded groups and selected record. Use a single shared shell with a content slot.
2. Add /app/ossi/home as the company landing page. Ensure server refresh and browser Back work for both URLs. Serve the existing bundle with correct asset paths. Home shows signed-in priorities from authorized data. CRM keeps its sales dashboard, counts, calls and follow-ups. Never show fabricated metrics.
3. Navigation order is Home, Search (Cmd/Ctrl+K), Inbox, CRM, Tasks, Projects, Investors, Documents, Intelligence, Settings. CRM contains Prospects, Companies, People, Calls, Follow-ups, Pipeline, Pilots and Reports. Move Team to Settings with admin-only access. Hide unavailable destinations until functional.
4. Clicking CRM opens its dashboard and expands the group. The chevron only toggles the group. Preserve ossi-nav-closed or migrate once to a compact preference. Store no customer data or search terms in local storage. Retain search and scroll per view in memory. Clear session state on logout.
5. Match existing dark surfaces, type scale, spacing, focus rings, icons, active states and drawer behavior. Use accessible buttons, aria-expanded, aria-controls and aria-current. Escape closes overlays and returns focus. Support touch and keyboard. Keep the Finnish and English labels equally usable. Keep the eight company columns and mobile cards.
6. Verify Home and CRM independently, refresh collapsed and expanded, switch languages, open a filtered company and return, verify Team permissions and confirm no horizontal page overflow. Test 320, 390, 768 and 1440 px. Retain before and after screenshots using synthetic data.

## P0.3 — Staging readiness in parallel

1. Use official AWS MCP read operations for identity, account, region, stacks, certificate, secret metadata, alarms and backups. Prior checks found root access and no applicable DNS zone. Use cf CLI for Cloudflare unless a Wrangler configuration exists. Never expose secret values.
2. Run infra/cdk build and strict synthesis using CI placeholders from .github/workflows/ossi-ci.yml. Record costs, missing permissions and DNS requirements. Block deployment under root or without an approved role, staging cost, domain, certificate, secret and alarm recipient. Continue local shell work.
3. Once authorized, deploy staging with separate PostgreSQL and synthetic fixtures. Test HTTPS, login limits, tenant isolation, role restrictions, migrations, alert delivery, restore and rollback. Have two test users verify that a customer and assigned task survive a redeploy. Keep production separate.

## P1–P3 — Expansion order

- P1.1 Tasks. Support independent and customer-linked tasks, owner, due date, status, history and permissions. Map existing follow-ups once by stable ID. Verify that completing a task anywhere updates the company next action and Home exactly once.
- P1.2 Home. Show my priorities, overdue work, meetings and recent activity. Scope management totals by role. Use Helsinki dates. Empty states must lead to useful actions.
- P1.3 Search. Add a keyboard and mobile command palette for authorized companies, contacts, tasks and navigation. Verify permission changes, cancellation, keyboard selection and focus restoration.
- P2 Inbox, projects and documents. Start with deduplicated assignment notifications. Then link project tasks and access-controlled documents. Test revoked access and retention before enabling uploads.
- P3 Intelligence. Start with source-linked answers and draft-only follow-ups. Require review for record changes and sending. Keep customer content out of model requests until approved.

## Verification and release

- Backend from the repository root: python -m unittest discover -s tests -v with OSSI_TEST_POSTGRES_URL set to a disposable database. Report skips explicitly. Check migrations against fresh and existing synthetic records.
- Frontend in ossi: npm ci, npm run type-check, npm run build. In web-agent-testers run npm ci. Supply disposable OSSI_TEST_EMAIL and OSSI_TEST_PASSWORD, launch python -m web-agent-testers.ux_fixture from root and run BASE_URL=http://127.0.0.1:5097 npm test from web-agent-testers. Use a separate fixture for the ratings mutation test. Never mutate the shared preview.
- Run git diff --check and inspect the staged diff. Build Docker from a clean source tree, check /health/ossi and verify persistence after restart. Run GitHub CI after publishing. Record local, remote and staging results separately.
- Return a morning report with verified tickets, hashes, screenshots, replay steps, skipped checks, cost evidence and the next safe action. Roll back by reverting only the affected commit or redeploying the previous verified image after checking schema compatibility.

