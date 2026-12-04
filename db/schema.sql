create extension if not exists "uuid-ossp";

create table if not exists companies (
  id uuid primary key default uuid_generate_v4(),
  notion_page_id text unique,
  name text not null,
  website text,
  segment text,
  owner text,
  status text default 'active',
  source_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists contacts (
  id uuid primary key default uuid_generate_v4(),
  company_id uuid references companies(id) on delete set null,
  notion_page_id text unique,
  full_name text not null,
  role_title text,
  email text,
  phone text,
  phone_verified_at date,
  linkedin_url text,
  qualification_notes text,
  source_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists opportunities (
  id uuid primary key default uuid_generate_v4(),
  company_id uuid references companies(id) on delete set null,
  notion_page_id text unique,
  name text not null,
  stage text not null default 'new',
  owner text,
  customer_problem text,
  next_step text,
  next_contact_date date,
  approval_state text not null default 'proposed',
  source_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists interactions (
  id uuid primary key default uuid_generate_v4(),
  opportunity_id uuid references opportunities(id) on delete set null,
  company_id uuid references companies(id) on delete set null,
  notion_page_id text unique,
  interaction_type text not null,
  occurred_at timestamptz not null default now(),
  summary text,
  decisions jsonb not null default '[]'::jsonb,
  next_actions jsonb not null default '[]'::jsonb,
  raw_source_url text,
  created_at timestamptz not null default now()
);

create table if not exists agent_runs (
  id uuid primary key default uuid_generate_v4(),
  agent_name text not null,
  trigger_source text,
  input_record_type text,
  input_record_id text,
  status text not null default 'started',
  output jsonb not null default '{}'::jsonb,
  error text,
  created_at timestamptz not null default now(),
  completed_at timestamptz
);

create index if not exists idx_opportunities_next_contact_date
  on opportunities(next_contact_date);

create index if not exists idx_agent_runs_agent_name_created_at
  on agent_runs(agent_name, created_at desc);

-- Team CRM tables. The local Flask preview uses the same logical model in
-- SQLite; production deploys these tables to RDS PostgreSQL.
create table if not exists crm_users (
  id text primary key, cognito_sub text unique, email text unique, name text not null,
  role text not null default 'seller', active boolean not null default true,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_companies (
  id uuid primary key default uuid_generate_v4(), name text not null, tax_id text unique,
  domain text unique, website text, region text, municipality text, industry text,
  size_estimate text, source text, source_url text, source_checked_at date,
  data_status text not null default 'unverified', created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_contacts (
  id uuid primary key default uuid_generate_v4(), company_id uuid not null references crm_companies(id) on delete cascade,
  full_name text not null, title text, phone text, phone_type text, email text, linkedin_url text,
  source text, source_checked_at date, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_leads (
  id uuid primary key default uuid_generate_v4(), company_id uuid not null references crm_companies(id) on delete cascade,
  campaign text, stage text not null default 'unassigned', priority text not null default 'normal',
  owner_id text references crm_users(id), owned_at timestamptz, rationale text, last_contact_at timestamptz,
  next_task_id uuid, next_due_at timestamptz, lost_reason text, source text, source_url text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_activities (
  id uuid primary key default uuid_generate_v4(), lead_id uuid references crm_leads(id) on delete cascade,
  company_id uuid references crm_companies(id) on delete cascade, contact_id uuid references crm_contacts(id) on delete set null,
  type text not null, direction text, outcome text, occurred_at timestamptz not null default now(),
  actor_id text not null references crm_users(id), summary text not null, agreements jsonb not null default '[]',
  next_step text, created_at timestamptz not null default now()
);
create table if not exists crm_tasks (
  id uuid primary key default uuid_generate_v4(), title text not null, owner_id text not null references crm_users(id),
  lead_id uuid references crm_leads(id) on delete cascade, company_id uuid references crm_companies(id) on delete cascade,
  due_at timestamptz not null, status text not null default 'open', reminder_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_search_requests (
  id uuid primary key default uuid_generate_v4(), regions jsonb not null default '[]', industry text,
  contact_role text, constraints_text text, requested_count integer not null, priority text not null default 'normal',
  requester_id text not null references crm_users(id), handler_id text references crm_users(id),
  status text not null default 'new', rationale text, comments jsonb not null default '[]',
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists crm_audit_events (
  id uuid primary key default uuid_generate_v4(), actor_id text not null references crm_users(id),
  entity_type text not null, entity_id text not null, action text not null, before_json jsonb,
  after_json jsonb, created_at timestamptz not null default now()
);
create index if not exists idx_crm_leads_stage_owner on crm_leads(stage, owner_id);
create index if not exists idx_crm_tasks_owner_due on crm_tasks(owner_id, status, due_at);
create index if not exists idx_crm_activities_lead_time on crm_activities(lead_id, occurred_at desc);

