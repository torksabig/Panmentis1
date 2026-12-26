CREATE TABLE IF NOT EXISTS ossi_work (
    id TEXT PRIMARY KEY, organization_id TEXT NOT NULL, title TEXT NOT NULL,
    owner_id TEXT NOT NULL, due_date TEXT NOT NULL, version INTEGER NOT NULL,
    completed INTEGER NOT NULL, created_by TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ossi_work_by_org ON ossi_work(organization_id, owner_id);
CREATE TABLE IF NOT EXISTS ossi_work_history (
    task_id TEXT NOT NULL REFERENCES ossi_work(id), version INTEGER NOT NULL,
    actor TEXT NOT NULL, changed_at DOUBLE PRECISION NOT NULL, owner_id TEXT NOT NULL,
    due_date TEXT NOT NULL, completed INTEGER NOT NULL, PRIMARY KEY(task_id, version)
);
