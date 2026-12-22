/**
 * Ossi's product contract. Macro supplies the shell and interaction patterns;
 * these types define the company-owned operating model that sits behind them.
 */

export const OSSI_MODULES = [
  { id: 'customers', label: 'CRM / Asiakkaat', status: 'mvp', route: '/ossi/crm' },
  { id: 'sales', label: 'Sales', status: 'mvp', route: '/ossi/sales' },
  { id: 'projects', label: 'Projects', status: 'planned', route: '/projects' },
  { id: 'investors', label: 'Investors', status: 'planned', route: '/investors' },
  { id: 'reports', label: 'Reports', status: 'mvp', route: '/ossi/reports' },
  { id: 'assistant', label: 'Ossi Assistant', status: 'mvp', route: '/ossi/assistant' },
] as const;

export type OssiModuleId = (typeof OSSI_MODULES)[number]['id'];
export type OssiModuleStatus = (typeof OSSI_MODULES)[number]['status'];

export type OssiRole = 'admin' | 'sales' | 'member' | 'viewer';

export type OssiActivityType =
  | 'call'
  | 'email'
  | 'meeting'
  | 'note'
  | 'task'
  | 'stage_change'
  | 'import';

export type OssiActivity = {
  id: string;
  type: OssiActivityType;
  summary: string;
  actorId?: string;
  occurredAt: string;
  entityType: 'company' | 'contact' | 'opportunity' | 'project' | 'investor';
  entityId: string;
  metadata?: Record<string, string | number | boolean | null>;
};

export type OssiCustomer = {
  id: string;
  name: string;
  domain?: string;
  segment?: string;
  painPoints?: string;
  priority: 'low' | 'normal' | 'high' | 'strategic';
  ownerId?: string;
  source?: string;
  sourceUrl?: string;
  nextAction?: string;
  nextFollowUp?: string;
  createdAt: string;
  updatedAt: string;
};

export type OssiOpportunity = {
  id: string;
  customerId: string;
  contactId?: string;
  stage: string;
  value?: number;
  currency?: string;
  ownerId?: string;
  nextAction?: string;
  nextFollowUp?: string;
};

export type OssiPipelineReport = {
  report: 'pipeline';
  generatedAt: string;
  total: number;
  byStage: Record<string, number>;
  byOwner: Record<string, number>;
};

export type OssiPermission =
  | 'crm.read'
  | 'crm.write'
  | 'sales.manage'
  | 'reports.read'
  | 'assistant.use'
  | 'email.draft'
  | 'email.approve'
  | 'email.send'
  | 'admin.configure';

export const OSSI_ROLE_PERMISSIONS: Record<OssiRole, readonly OssiPermission[]> = {
  admin: [
    'crm.read', 'crm.write', 'sales.manage', 'reports.read', 'assistant.use',
    'email.draft', 'email.approve', 'email.send', 'admin.configure',
  ],
  sales: ['crm.read', 'crm.write', 'sales.manage', 'reports.read', 'assistant.use', 'email.draft', 'email.approve', 'email.send'],
  member: ['crm.read', 'crm.write', 'assistant.use', 'email.draft'],
  viewer: ['crm.read', 'reports.read'],
};

export const OSSI_AUTOMATION_GUARDRAILS = {
  outboundEmail: 'draft_only_until_approved',
  recordMutations: 'write_activity_and_audit_event',
  meetingBooking: 'explicit_user_confirmation',
  imports: 'validate_then_report_row_errors',
  assistant: 'read_only_by_default',
} as const;

export function hasOssiPermission(role: OssiRole, permission: OssiPermission) {
  return OSSI_ROLE_PERMISSIONS[role].includes(permission);
}
