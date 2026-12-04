# Operational diagnostics

The local dashboard polls `/api/worker-health` and `/api/needs-attention` every five seconds. Both routes are read-only and use the existing localhost restrictions.

Run the worker separately with `.venv/bin/python -m company_brain.worker`. The worker records its presence in SQLite every five seconds, including while idle. A heartbeat older than 30 seconds reports offline. Graceful shutdown removes that worker's presence; abrupt shutdown becomes offline after the threshold. Online means a worker is reporting, not that model access or every task is healthy.

Pending counts include queued and retrying tasks only. Running tasks and expired execution leases are reported separately. Existing worker lease recovery, execution budgets and cancellation remain unchanged.

Needs attention uses existing CRM checks on the saved snapshot, prioritizes overdue actions, and displays up to five deals with the full affected count. Missing facts are not automatically overdue. No snapshot, stale data and refresh failures remain explicit; freshness is snapshot-wide, not a per-deal activity inference. Refresh CRM with the existing Refresh button.

This is a monitoring view, not an enforcement or CRM-write mechanism. It does not link deal context to tasks, send messages, change Notion or bypass document approvals.
