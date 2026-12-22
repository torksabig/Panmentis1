-- Ossi v1: idempotency ledger for signed notetaker deliveries.
CREATE TABLE IF NOT EXISTS ossi_webhook_events (
  id TEXT PRIMARY KEY, provider TEXT NOT NULL, event_id TEXT NOT NULL,
  organization_id TEXT NOT NULL, payload_hash TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL,
  UNIQUE(provider, event_id, organization_id)
);
