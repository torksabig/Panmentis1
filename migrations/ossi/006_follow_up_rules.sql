-- Ossi v1: idempotency key for generated follow-up tasks.
ALTER TABLE ossi_tasks ADD COLUMN IF NOT EXISTS rule_key TEXT DEFAULT '';
