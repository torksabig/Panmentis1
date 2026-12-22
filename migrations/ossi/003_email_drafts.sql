-- Ossi v1: draft-only follow-up email storage.
CREATE TABLE IF NOT EXISTS ossi_email_drafts (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
  organization_id TEXT NOT NULL DEFAULT 'panmentis-demo', to_email TEXT NOT NULL,
  subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
  created_by TEXT NOT NULL, approved_by TEXT DEFAULT '', sent_by TEXT DEFAULT '',
  created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
);
ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS provider TEXT DEFAULT 'local';
ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS external_id TEXT DEFAULT '';
ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS meeting_url TEXT DEFAULT '';
