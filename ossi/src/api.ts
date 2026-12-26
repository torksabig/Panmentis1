export type Activity = { id?: string; type: string; summary: string; created_at?: number };
export type Contact = { id: string; customer_id: string; name: string; role: string; email: string; phone: string; is_primary: number };
export type Weights = Record<'icp_industry'|'icp_size'|'icp_geo'|'icp_software'|'icp_pain'|'icp_signal',number>;
export type Customer = Record<keyof Weights,number|null> & {
  updated_at:number; expected_updated_at?:number; icp:{score:number|null;coverage:number};
  id: string; name: string; domain: string; area: string; country: string; segment: string;
  contact: string; role: string; phone: string; email: string; owner: string; stage: string;
  task: string; call_prompt: string; due_date: string; source: string; notes: string; pain_points: string;
  icp_status: string; revenue: string; software_used: string; buying_signal: string; pilot_status: string;
  pilot_agreement_status: string; pilot_data_status: string; pilot_responsibilities: string; pilot_results: string; pilot_feedback: string; pilot_conversion_decision: string;
  pilot_notes: string; pilot_start_date: string; pilot_end_date: string; opportunity_value: number; expected_close_date: string; lost_reason: string; activities: Activity[]; tasks: FollowUp[];
  contacts: Contact[];
};
export type FollowUp = { id: string; title: string; due_date: string; status: string; owner: string };
export type AuthUser = { user_id: string; display_name: string; email: string; organization_id: string; role: string };
export type TeamMember = { user_id: string; display_name: string; email: string; role: string; active: number; password_configured: number };
export type SummaryReport = { period: { from: string; to: string }; totals: { companies: number; qualified: number; calls: number; connections: number; emails: number; meetings: number; active_pilots: number; open_opportunities: number; pipeline_value: number; won: number; lost: number; win_rate: number; meeting_per_call_rate: number }; by_owner: Record<string, { calls: number; meetings: number }> };

const base = '/api/ossi/v1';
const headers = { 'Content-Type': 'application/json', 'X-Company-Brain': '1' };
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${base}${path}`, { credentials: 'same-origin', ...init });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || `CRM request failed (${response.status})`);
  return payload as T;
}
export const askAssistant = async (question: string): Promise<{
  answer: string;
  sources?: {
    id: string;
    name: string;
    detail?: string;
  }[];
  suggestions?: string[];
}> => {
  return request('/assistant/query', {
    method: 'POST',
    headers,
    body: JSON.stringify({ question }),
  });
};

export async function loginWithPassword(email: string, password: string): Promise<AuthUser> {
  const response = await request<{ user: AuthUser }>('/auth/login', { method: 'POST', headers, body: JSON.stringify({ email, password }) });
  return response.user;
}
export async function getAuthSession(): Promise<{ authenticated: boolean; user: AuthUser | null }> {
  return request<{ authenticated: boolean; user: AuthUser | null }>('/auth/session');
}
export async function logout(): Promise<void> {
  await request('/auth/logout', { method: 'POST', headers, body: '{}' });
}
export async function changeOwnPassword(currentPassword: string, newPassword: string): Promise<void> {
  await request('/auth/password', { method: 'POST', headers, body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }) });
}
export async function listTeamMembers(): Promise<TeamMember[]> {
  const response = await request<{ members: TeamMember[] }>('/team/members');
  return response.members;
}
export async function createTeamMember(member: Pick<TeamMember, 'user_id' | 'display_name' | 'email' | 'role'> & { password: string }): Promise<void> {
  await request('/team/members', { method: 'POST', headers, body: JSON.stringify(member) });
}
export async function updateTeamMember(userId: string, patch: { display_name?: string; email?: string; role?: string; active?: boolean; password?: string }): Promise<void> {
  await request(`/team/members/${encodeURIComponent(userId)}`, { method: 'PATCH', headers, body: JSON.stringify(patch) });
}
export function listCustomers() {
  return request<{leads: Customer[];weights:Weights;defaults:Weights}>('/customers');
}
export function saveWeights(icp_weights:Weights,expected_weights:Weights) {
  return request('/config',{method:'PATCH',headers,body:JSON.stringify({icp_weights,expected_weights})});
}
export async function getSummaryReport(from: string, to: string, owner = '', stage = ''): Promise<SummaryReport> {
  const query = new URLSearchParams({ from, to });
  if (stage) query.set('stage', stage);
  if (owner) query.set('owner', owner);
  return request(`/reports/summary?${query}`);
}
export async function createCustomer(name: string): Promise<void> {
  await request('/customers', { method: 'POST', headers, body: JSON.stringify({ name }) });
}
export async function createContact(id: string, contact: Pick<Contact, 'name' | 'role' | 'email' | 'phone'>): Promise<void> {
  await request(`/customers/${encodeURIComponent(id)}/contacts`, { method: 'POST', headers, body: JSON.stringify(contact) });
}
export async function updateCustomer(id: string, patch: Partial<Customer>): Promise<void> {
  await request(`/customers/${encodeURIComponent(id)}`, { method: 'PATCH', headers, body: JSON.stringify(patch) });
}
export async function addActivity(id: string, type: string, summary: string, stage?: string): Promise<void> {
  await request(`/customers/${encodeURIComponent(id)}/activities`, { method: 'POST', headers, body: JSON.stringify({ type, summary, stage }) });
}
export async function createFollowUp(id: string, task: Pick<FollowUp, 'title' | 'due_date' | 'owner'>): Promise<void> {
  await request(`/customers/${encodeURIComponent(id)}/follow-ups`, { method: 'POST', headers, body: JSON.stringify(task) });
}
export async function completeFollowUp(id: string, taskId: string): Promise<void> {
  await request(`/customers/${encodeURIComponent(id)}/follow-ups/${encodeURIComponent(taskId)}/complete`, { method: 'POST', headers, body: '{}' });
}

export function reviseFollowUp(id:string, taskId:string, due_date:string, owner:string) {
  return request('/customers/'+encodeURIComponent(id)+'/follow-ups/'+encodeURIComponent(taskId), {
    method:'PATCH', headers, body:JSON.stringify({due_date,owner})
  });
}

export type Priority = 'low' | 'normal' | 'high' | 'urgent';
export type Work = {id:string;title:string;owner_id:string;due_date:string;completed:number;version:number;archived:number;priority:Priority};
export type WorkspaceData = {tasks:Work[];people:Record<string,string>;me:string};
export const getWork=(includeArchived=false)=>request<WorkspaceData>('/work'+(includeArchived?'?include_archived=true':''));
export const saveWork=(task:Partial<Work> & { request_id?: string })=>request('/work'+(task.id?'/'+encodeURIComponent(task.id):''),{
  method:task.id?'PATCH':'POST',headers,body:JSON.stringify(task)
});
export const archiveTask=(id:string, version:number)=>request('/work/'+encodeURIComponent(id)+'/archive',{
  method:'POST',headers,body:JSON.stringify({version})
});
export const restoreTask=(id:string, version:number)=>request('/work/'+encodeURIComponent(id)+'/restore',{
  method:'POST',headers,body:JSON.stringify({version})
});
