-- Ossi account qualification and pilot tracking fields.
-- The application applies these idempotently for PostgreSQL and SQLite.
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS country TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS icp_status TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS revenue TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS software_used TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_status TEXT DEFAULT 'Ei pilottia';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_start_date TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_end_date TEXT DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_data_status TEXT DEFAULT 'Ei pyydetty';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_notes TEXT DEFAULT '';
