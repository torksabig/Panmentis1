-- Ossi v1 PostgreSQL schema. The application also creates this idempotently.
CREATE TABLE IF NOT EXISTS ossi_customers (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, domain TEXT DEFAULT '', area TEXT DEFAULT '',
  segment TEXT DEFAULT '', contact TEXT DEFAULT '', role TEXT DEFAULT '', phone TEXT DEFAULT '',
  email TEXT DEFAULT '', source TEXT DEFAULT '', source_url TEXT DEFAULT '', external_id TEXT DEFAULT '', stage TEXT DEFAULT 'Varaamaton',
  priority TEXT DEFAULT 'Normaali', owner TEXT DEFAULT '', task TEXT DEFAULT '',
  due_date TEXT DEFAULT '', notes TEXT DEFAULT '', pain_points TEXT DEFAULT '', done INTEGER DEFAULT 0,
  organization_id TEXT NOT NULL DEFAULT 'panmentis-demo',
  created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ossi_activities (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
  type TEXT, summary TEXT, actor TEXT, created_at DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ossi_tasks (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
  title TEXT, due_date TEXT, status TEXT, owner TEXT,
  provider TEXT DEFAULT 'local', external_id TEXT DEFAULT '', meeting_url TEXT DEFAULT '', rule_key TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ossi_email_drafts (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
  organization_id TEXT NOT NULL DEFAULT 'panmentis-demo', to_email TEXT NOT NULL,
  subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
  created_by TEXT NOT NULL, approved_by TEXT DEFAULT '', sent_by TEXT DEFAULT '',
  created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL
);
