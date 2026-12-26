-- Keep imported call preparation separate from scheduled follow-up tasks.
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS call_prompt TEXT DEFAULT '';
