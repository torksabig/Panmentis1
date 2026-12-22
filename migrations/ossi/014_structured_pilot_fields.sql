ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_agreement_status TEXT NOT NULL DEFAULT 'Ei ehdotettu';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_responsibilities TEXT NOT NULL DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_results TEXT NOT NULL DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_feedback TEXT NOT NULL DEFAULT '';
ALTER TABLE ossi_customers ADD COLUMN IF NOT EXISTS pilot_conversion_decision TEXT NOT NULL DEFAULT 'Avoin';
