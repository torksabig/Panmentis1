-- Ossi v1: add company-owned fields and tenant isolation to existing installs.
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pain_points TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS organization_id TEXT NOT NULL DEFAULT 'panmentis-demo';
UPDATE ossi_customers SET organization_id = 'panmentis-demo'
WHERE organization_id IS NULL OR organization_id = '';
