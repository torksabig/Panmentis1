-- Ossi v1: organization-scoped business configuration and audit trail.
CREATE TABLE IF NOT EXISTS ossi_configurations (
  organization_id TEXT PRIMARY KEY,
  config_json TEXT NOT NULL,
  updated_by TEXT NOT NULL,
  updated_at DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ossi_configuration_events (
  id TEXT PRIMARY KEY,
  organization_id TEXT NOT NULL,
  actor TEXT NOT NULL,
  summary TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL
);
