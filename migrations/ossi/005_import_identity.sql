-- Ossi v1: preserve Notion/page identifiers for safe re-imports.
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS external_id TEXT DEFAULT '';
