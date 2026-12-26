export type Stage =
  | 'Varaamaton'
  | 'Työstettävä'
  | 'Vastasi'
  | 'Ei vastausta'
  | 'Palaa myöhemmin'
  | 'Tarjous / pilotti'
  | 'Ei kiinnostunut'
  | 'Varaus tehty'
  | (string & {});

export type Activity = {
  id?: string;
  type: string;
  summary: string;
  created_at?: number;
};

export type EmailDraft = {
  id: string;
  lead_id: string;
  organization_id: string;
  to_email: string;
  subject: string;
  body: string;
  status: 'draft' | 'approved' | 'sent';
  created_by: string;
  approved_by?: string;
  sent_by?: string;
  created_at: number;
  updated_at: number;
};

export type IntegrationStatus = {
  key: 'calendar' | 'email' | 'notetaker' | string;
  label: string;
  provider: string;
  status: 'configured' | 'demo' | 'not_configured' | string;
  message: string;
};

export type Lead = {
  id: string;
  name: string;
  domain: string;
  area: string;
  country?: string;
  segment: string;
  icp_status?: string;
  revenue?: string;
  software_used?: string;
  contact: string;
  role: string;
  phone: string;
  email: string;
  source: string;
  stage: Stage;
  priority?: string;
  owner: string;
  task: string;
  due_date: string;
  notes?: string;
  pain_points?: string;
  pilot_status?: string;
  pilot_start_date?: string;
  pilot_end_date?: string;
  pilot_data_status?: string;
  pilot_notes?: string;
  source_url?: string;
  external_id?: string;
  done?: boolean | number;
  next_action?: string;
  next_follow_up?: string;
  activities?: Activity[];
};

type LeadListResponse = { leads: Lead[] };
export type PipelineReport = {
  report: 'pipeline';
  generated_at: string;
  total: number;
  by_stage: Record<string, number>;
  by_owner: Record<string, number>;
};
export type OverdueReport = {
  report: 'overdue-follow-ups';
  generated_at: string;
  total: number;
  customers: Array<Lead>;
};
export type InactiveReport = {
  report: 'inactive-open';
  threshold_days: number;
  generated_at: string;
  total: number;
  customers: Array<Lead>;
};
export type SourceConversionReport = {
  report: 'source-conversion';
  generated_at: string;
  by_source: Record<string, { total: number; won: number; lost: number; open: number }>;
};
export type OssiConfigurationField = {
  key: string;
  label: string;
  type: string;
  required: boolean;
  purpose: string;
  options?: string[];
};
export type OssiConfigurationFunction = {
  key: string;
  label: string;
  summary: string;
  status: 'mvp' | 'partial' | 'planned';
  modules: string[];
  launch_criteria: string;
};
export type OssiConfiguration = {
  version: string;
  name: string;
  launch_definition: string;
  functions: OssiConfigurationFunction[];
  fields: OssiConfigurationField[];
  stages: Array<{ key: string; label: string; follow_up_days: number; terminal?: 'won' | 'lost' }>;
  follow_up_rules: Array<{ key: string; when: string; action: string; owner: string }>;
  roles: Record<string, { label: string; permissions: string[] }>;
  reports: Array<{ key: string; label: string; definition: string }>;
  notion_column_map: Record<string, string>;
  agent_instructions: string[];
  email_approval: {
    draft_by_default: boolean;
    send_requires_explicit_approval: boolean;
    permitted_approvers: string[];
    automatic_sending: boolean;
  };
};
export type OssiTeamMember = {
  id: string;
  user_id: string;
  display_name: string;
  email: string;
  role: 'admin' | 'sales' | 'member' | 'viewer';
  active: boolean | number;
  created_at: number;
  updated_at: number;
};
export type FollowUpRun = {
  created: number;
  today: string;
  tasks: Array<{ id: string; customer_id: string; title: string; due_date: string; rule: string }>;
};
export type AssistantSource = {
  id: string;
  name: string;
  stage: string;
  owner: string;
  due_date: string;
};
export type AssistantResponse = {
  answer: string;
  intent: 'overdue_follow_ups' | 'pipeline' | 'owners' | 'customer_lookup' | 'unknown';
  sources: AssistantSource[];
  suggestions: string[];
};
export type ImportIssue = {
  index: number;
  errors?: string[];
  reason?: string;
  row: unknown;
};
export type ImportPreview = {
  valid: Array<Partial<Lead>>;
  invalid: ImportIssue[];
  duplicates: ImportIssue[];
  valid_count: number;
  invalid_count: number;
  duplicate_count: number;
  source: string;
};
export type ImportResult = {
  created: number;
  ids: string[];
  valid_count: number;
  invalid_count: number;
  duplicate_count: number;
  invalid: ImportIssue[];
  duplicates: ImportIssue[];
};

const apiOrigin = () =>
  import.meta.env.VITE_CRM_API_ORIGIN ??
  (import.meta.env.DEV ? 'http://127.0.0.1:5000' : '');

const writeHeaders = {
  'Content-Type': 'application/json',
  'X-Company-Brain': '1',
};

type OssiIdentity = {
  userId: string;
  organizationId: string;
  role: 'admin' | 'sales' | 'member' | 'viewer';
};

let identity: OssiIdentity = {
  userId: 'ossi-demo-user',
  organizationId: import.meta.env.VITE_OSSI_ORGANIZATION_ID ?? 'panmentis-demo',
  role: import.meta.env.VITE_OSSI_ROLE ?? 'sales',
};

export function configureOssiIdentity(next: Partial<OssiIdentity>) {
  identity = { ...identity, ...next };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const requestHeaders = new Headers(init?.headers ?? writeHeaders);
  for (const [key, value] of Object.entries({
    'X-Ossi-User': identity.userId,
    'X-Ossi-Organization': identity.organizationId,
    'X-Ossi-Role': identity.role,
  })) requestHeaders.set(key, value);
  const response = await fetch(`${apiOrigin()}${path}`, { ...init, headers: requestHeaders });
  const data = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new Error(data.error || `Ossi CRM request failed (${response.status})`);
  return data as T;
}

export const ossiCrmAdapter = {
  listLeads: () => request<LeadListResponse>('/api/ossi/v1/customers'),
  getConfiguration: () => request<OssiConfiguration>('/api/ossi/v1/config'),
  updateConfiguration: (configuration: Partial<OssiConfiguration>) =>
    request<OssiConfiguration>('/api/ossi/v1/config', {
      method: 'PATCH',
      headers: writeHeaders,
      body: JSON.stringify(configuration),
    }),
  listTeamMembers: () => request<{ members: OssiTeamMember[] }>('/api/ossi/v1/team/members'),
  createTeamMember: (member: Pick<OssiTeamMember, 'user_id' | 'display_name' | 'email' | 'role'>) =>
    request<{ member: OssiTeamMember }>('/api/ossi/v1/team/members', {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify(member),
    }),
  updateTeamMember: (userId: string, patch: Partial<Pick<OssiTeamMember, 'display_name' | 'email' | 'role' | 'active'>>) =>
    request<{ member: OssiTeamMember }>(`/api/ossi/v1/team/members/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      headers: writeHeaders,
      body: JSON.stringify(patch),
    }),
  listIntegrations: () => request<{ integrations: IntegrationStatus[] }>('/api/ossi/v1/integrations'),
  createLead: (lead: Partial<Lead> & Pick<Lead, 'name'>) =>
    request<{ id: string }>('/api/ossi/v1/customers', {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify(lead),
    }),
  pipelineReport: () => request<PipelineReport>('/api/ossi/v1/reports/pipeline'),
  overdueFollowUpsReport: () => request<OverdueReport>('/api/ossi/v1/reports/overdue-follow-ups'),
  inactiveOpenReport: () => request<InactiveReport>('/api/ossi/v1/reports/inactive-open'),
  sourceConversionReport: () => request<SourceConversionReport>('/api/ossi/v1/reports/source-conversion'),
  runFollowUpRules: () => request<FollowUpRun>('/api/ossi/v1/automation/follow-ups/run', {
    method: 'POST',
    headers: writeHeaders,
    body: '{}',
  }),
  askAssistant: (question: string) =>
    request<AssistantResponse>('/api/ossi/v1/assistant/query', {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify({ question }),
    }),
  updateLead: (id: string, patch: Partial<Lead>) =>
    request(`/api/ossi/v1/customers/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      headers: writeHeaders,
      body: JSON.stringify(patch),
    }),
  addActivity: (
    id: string,
    input: { type: string; summary: string; stage?: Stage }
  ) =>
    request(`/api/ossi/v1/customers/${encodeURIComponent(id)}/activities`, {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify(input),
    }),
  bookMeeting: (id: string, slot: string) =>
    request<{ ok: boolean; integration: string; meeting_url?: string; stage: Stage; task: string }>(`/api/ossi/v1/customers/${encodeURIComponent(id)}/bookings`, {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify({ slot }),
    }),
  previewImport: (leads: unknown[], source = 'CSV-tuonti') =>
    request<ImportPreview>('/api/ossi/v1/customers/import/preview', {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify({ leads, source }),
    }),
  importLeads: (leads: unknown[], source = 'CSV-tuonti') =>
    request<ImportResult>('/api/ossi/v1/customers/batch', {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify({ leads, source }),
    }),
  listEmailDrafts: (id: string) =>
    request<{ drafts: EmailDraft[] }>(`/api/ossi/v1/customers/${encodeURIComponent(id)}/email-drafts`),
  createEmailDraft: (id: string, input: Partial<Pick<EmailDraft, 'subject' | 'body'>> = {}) =>
    request<{ draft: EmailDraft }>(`/api/ossi/v1/customers/${encodeURIComponent(id)}/email-drafts`, {
      method: 'POST',
      headers: writeHeaders,
      body: JSON.stringify(input),
    }),
  updateEmailDraft: (customerId: string, draftId: string, input: Pick<EmailDraft, 'subject' | 'body'>) =>
    request<{ draft: EmailDraft }>(`/api/ossi/v1/customers/${encodeURIComponent(customerId)}/email-drafts/${encodeURIComponent(draftId)}`, {
      method: 'PATCH',
      headers: writeHeaders,
      body: JSON.stringify(input),
    }),
  approveEmailDraft: (customerId: string, draftId: string) =>
    request<{ draft: EmailDraft }>(`/api/ossi/v1/customers/${encodeURIComponent(customerId)}/email-drafts/${encodeURIComponent(draftId)}/approve`, {
      method: 'POST',
      headers: writeHeaders,
      body: '{}',
    }),
  sendEmailDraft: (customerId: string, draftId: string) =>
    request<{ draft: EmailDraft; delivery: { provider: string; status: string } }>(`/api/ossi/v1/customers/${encodeURIComponent(customerId)}/email-drafts/${encodeURIComponent(draftId)}/send`, {
      method: 'POST',
      headers: writeHeaders,
      body: '{}',
    }),
};
