CREATE TABLE IF NOT EXISTS ossi_contacts (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES ossi_customers(id),
    organization_id TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT DEFAULT '',
    email TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    is_primary INTEGER NOT NULL DEFAULT 0,
    created_at DOUBLE PRECISION NOT NULL,
    updated_at DOUBLE PRECISION NOT NULL
);

INSERT INTO ossi_contacts(id, customer_id, organization_id, name, role, email, phone, is_primary, created_at, updated_at)
SELECT 'primary-' || id, id, organization_id, contact, role, email, phone, 1, created_at, updated_at
FROM ossi_customers
WHERE TRIM(COALESCE(contact, '')) <> ''
ON CONFLICT(id) DO NOTHING;
