# Ossi sales workspace review

Reviewed against Macro's tasks-view/persistence.ts, task-composer/source-context.ts and split-panel/SplitPanel.tsx patterns. Preserve context per view, link to the specific record and reuse the dark list and drawer controls. No Macro runtime dependencies added.

| View | Finding and result |
|---|---|
| Today | Search ignored by dashboard. Metrics and queue now respect search. Added up to five due call candidates and booked-stage companies. These are stage-based suggestions, without calendar sync. |
| Prospects | Retains separate search within the session. Eight columns remain. |
| Companies | Search now covers secondary contact channels and task details. |
| People | Previously a generic company list. Shows individual contacts, roles, phone and email. Selecting a person opens their company. |
| Calls | Previously showed each company once. Each logged call now has its own row, outcome and Helsinki timestamp. |
| Follow-ups | Dated tasks sorted first. Undated tasks no longer count as late. Selecting a row opens the exact task. |
| Pipeline | Preserved horizontal stage board. Validate stage names and totals with sales before rollout. |
| Pilots | Removed hardcoded Finnish buying-signal prefix on mobile. Milestones still use follow-ups. |
| Reports | Removed unrelated search. Helsinki dates align dashboard and reports. |
| Team | Admin navigation checked. No roster or permission changes. |

The browser check exercises page titles and horizontal page overflow across ten views, both languages and three widths, plus contact search, call ordering, task targeting and search retention. It does not certify every edit, role, device or accessibility path. Next verify real task ownership, call retries, full keyboard flow and large data sets. The ICP mutation suite uses a different dedicated fixture.

To reproduce, build ossi, set OSSI_TEST_EMAIL and OSSI_TEST_PASSWORD to disposable values and run python -m web-agent-testers.ux_fixture from the project root. With the same variables, run BASE_URL=http://127.0.0.1:5097 npm test from web-agent-testers.
