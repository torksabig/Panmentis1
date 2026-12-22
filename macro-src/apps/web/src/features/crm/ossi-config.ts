export type OssiFieldType = 'text' | 'select' | 'date' | 'person' | 'url';

export type OssiCustomerField = {
  key: string;
  label: string;
  type: OssiFieldType;
  required: boolean;
  purpose: string;
  options?: readonly string[];
};

export type OssiSalesStage = {
  key: string;
  label: string;
  followUpDays: number;
  terminal?: 'won' | 'lost';
};

export type OssiFollowUpRule = {
  key: string;
  when: string;
  action: string;
  owner: 'record_owner' | 'sales_admin';
};

export type OssiFunctionStatus = 'mvp' | 'partial' | 'planned';

export type OssiFunction = {
  key: string;
  label: string;
  summary: string;
  status: OssiFunctionStatus;
  modules: readonly string[];
  launchCriteria: string;
};

export const OSSI_LAUNCH_DEFINITION = 'A function is launched when it is operational, tested, documented, and used for live work.';

export const OSSI_FUNCTIONS = [
  { key: 'account-contact-crm', label: 'Account- ja kontakt CRM', summary: 'Yritykset, yhteyshenkilöt, roolit, ICP-tiedot, kipupisteet ja omistajuus samassa asiakastietueessa.', status: 'mvp', modules: ['customers'], launchCriteria: 'Myynti voi luoda, tuoda, hakea ja päivittää yritys- ja kontaktitiedot.' },
  { key: 'outreach-activity', label: 'Outreach ja aktiviteetit', summary: 'Puhelut, sähköpostiluonnokset, Teams-tapaamiset, notetaker-tapahtumat ja seurannat yhdellä aikajanalla.', status: 'mvp', modules: ['sales'], launchCriteria: 'Jokainen yhteydenotto kirjautuu toiminnoksi ja seuraava tehtävä on näkyvissä.' },
  { key: 'qualification-pipeline', label: 'Kvalifiointi ja myyntiputki', summary: 'ICP-arvio, vastaväitteet, myyntivaiheet, seuraavat askeleet ja putken arvo ohjaavat priorisointia.', status: 'mvp', modules: ['sales', 'reports'], launchCriteria: 'Myynti voi luokitella tilin, siirtää sitä vaiheesta toiseen ja nähdä omistajakohtaisen putken.' },
  { key: 'pilot-tracking', label: 'Pilotit ja käyttöönotto', summary: 'Pilottiehdotus, allekirjoitettu pilotti, asiakasdatan toimitus, toteutustehtävät ja siirtyminen jatkuvaan sopimukseen.', status: 'partial', modules: ['sales', 'customers'], launchCriteria: 'Pilotti voidaan seurata tarjouksesta toimitukseen ja konversioon ilman erillistä taulukkoa.' },
  { key: 'analytics-reporting', label: 'Analytiikka ja raportointi', summary: 'Kontaktit, puhelut, yhteydet, sähköpostit, tapaamiset, pilotit, konversiot, putken arvo ja liikevaihto.', status: 'mvp', modules: ['reports'], launchCriteria: 'Johto saa toistettavan tilannekuvan ja perjantairaportin samoista lähdetiedoista.' },
] as const satisfies readonly OssiFunction[];

export const OSSI_CUSTOMER_FIELDS = [
  { key: 'country', label: 'Maa', type: 'text', required: false, purpose: 'Country used for territory and reporting.' },
  { key: 'segment', label: 'Segmentti', type: 'select', required: false, purpose: 'Groups customers for targeting and reporting.', options: ['Rakentaminen', 'Kiinteistöt', 'Teollisuus', 'Talotekniikka', 'Asuminen', 'Muu'] },
  { key: 'icp_status', label: 'ICP-status', type: 'select', required: false, purpose: 'Records whether the account fits the Panmentis ideal customer profile.', options: ['Ei arvioitu', 'Kyllä', 'Ehkä', 'Ei'] },
  { key: 'revenue', label: 'Liikevaihto', type: 'text', required: false, purpose: 'Optional company revenue context for qualification.' },
  { key: 'software_used', label: 'Käytössä oleva ohjelmisto', type: 'text', required: false, purpose: 'Current software used by the account.' },
  { key: 'pain_points', label: 'Kipupisteet', type: 'text', required: false, purpose: 'Stores the customer problems Ossi should help the team understand.' },
  { key: 'notes', label: 'Muistiinpanot', type: 'text', required: false, purpose: 'Stores internal context and call notes for the team.' },
  { key: 'priority', label: 'Prioriteetti', type: 'select', required: true, purpose: 'Controls sales focus.', options: ['Matala', 'Normaali', 'Korkea', 'Strateginen'] },
  { key: 'lead_source', label: 'Lähde', type: 'select', required: false, purpose: 'Measures acquisition and prospecting sources.', options: ['Suositus', 'Verkkosivu', 'LinkedIn', 'Tapahtuma', 'Panmentis ICP', 'Muu'] },
  { key: 'pilot_status', label: 'Pilotin tila', type: 'select', required: false, purpose: 'Tracks pilot progress from proposal to recurring agreement.', options: ['Ei pilottia', 'Ehdotus', 'Hyväksytty', 'Data vastaanotettu', 'Käynnissä', 'Valmis', 'Muunnettu jatkuvaksi', 'Ei jatkoon'] },
  { key: 'pilot_start_date', label: 'Pilotin aloitus', type: 'date', required: false, purpose: 'Pilot start date for implementation planning.' },
  { key: 'pilot_end_date', label: 'Pilotin päättyminen', type: 'date', required: false, purpose: 'Pilot target end date for conversion review.' },
  { key: 'pilot_data_status', label: 'Asiakasdatan tila', type: 'select', required: false, purpose: 'Tracks delivery and readiness of customer data for a pilot.', options: ['Ei pyydetty', 'Odottaa', 'Vastaanotettu', 'Tarkistettu'] },
  { key: 'pilot_notes', label: 'Pilotin muistiinpanot', type: 'text', required: false, purpose: 'Implementation notes, risks, and conversion context.' },
  { key: 'next_action', label: 'Seuraava tehtävä', type: 'text', required: false, purpose: 'Keeps the next concrete customer action visible.' },
  { key: 'next_follow_up', label: 'Seuraava seuranta', type: 'date', required: false, purpose: 'Drives overdue follow-up reporting and routines.' },
  { key: 'account_owner', label: 'Omistaja', type: 'person', required: false, purpose: 'Assigns responsibility for the relationship.' },
  { key: 'source_url', label: 'Lähde-URL', type: 'url', required: false, purpose: 'Preserves the originating prospect or research link.' },
] as const satisfies readonly OssiCustomerField[];

export const OSSI_SALES_STAGES = [
  { key: 'unassigned', label: 'Varaamaton', followUpDays: 1 },
  { key: 'working', label: 'Työstettävä', followUpDays: 2 },
  { key: 'answered', label: 'Vastasi', followUpDays: 3 },
  { key: 'no-answer', label: 'Ei vastausta', followUpDays: 1 },
  { key: 'later', label: 'Palaa myöhemmin', followUpDays: 7 },
  { key: 'proposal', label: 'Tarjous / pilotti', followUpDays: 5 },
  { key: 'booked', label: 'Varaus tehty', followUpDays: 0, terminal: 'won' },
  { key: 'not-interested', label: 'Ei kiinnostunut', followUpDays: 0, terminal: 'lost' },
] as const satisfies readonly OssiSalesStage[];

export const OSSI_FOLLOW_UP_RULES = [
  { key: 'new-lead', when: 'A company enters Varaamaton or Työstettävä', action: 'Create a follow-up task due in one or two business days.', owner: 'record_owner' },
  { key: 'overdue', when: 'Seuraava seuranta is before today and the stage is not terminal', action: 'Show the record in the Overdue follow-ups report and notify the owner.', owner: 'record_owner' },
  { key: 'no-activity', when: 'No customer activity for 14 days in an open stage', action: 'Create a review task; never send an email automatically.', owner: 'record_owner' },
  { key: 'proposal-review', when: 'A record enters Tarjous / pilotti', action: 'Create a proposal review task due in five business days.', owner: 'record_owner' },
] as const satisfies readonly OssiFollowUpRule[];

export const OSSI_ROLES = {
  admin: ['manage CRM configuration', 'manage team access', 'approve outbound email'],
  sales: ['create and edit companies, contacts, tasks, and pipeline entries', 'draft and approve follow-up email'],
  member: ['view permitted customer records', 'add discussions and tasks'],
} as const;

export const OSSI_REPORTS = [
  { key: 'pipeline', label: 'Myyntiputki', definition: 'Open records grouped by sales stage and owner.' },
  { key: 'overdue-follow-ups', label: 'Myöhästyneet seurannat', definition: 'Non-terminal records whose next follow-up date is before today.' },
  { key: 'inactive-open', label: 'Passiiviset avoimet asiakkaat', definition: 'Open records with no activity in the last 14 days.' },
  { key: 'source-conversion', label: 'Lähteen tehokkuus', definition: 'Records grouped by source and terminal outcome.' },
] as const;

export const OSSI_NOTION_COLUMN_MAP = {
  Company: 'name',
  Domain: 'domain',
  Country: 'country',
  Contact: 'contact',
  Email: 'email',
  Phone: 'phone',
  Segment: 'segment',
  'ICP status': 'icp_status',
  Revenue: 'revenue',
  'Software used': 'software_used',
  'Pain points': 'pain_points',
  'Pilot status': 'pilot_status',
  'Pilot start': 'pilot_start_date',
  'Pilot end': 'pilot_end_date',
  'Pilot data status': 'pilot_data_status',
  'Pilot notes': 'pilot_notes',
  Owner: 'account_owner',
  Stage: 'stage',
  'Next action': 'next_action',
  'Next follow-up': 'next_follow_up',
  Source: 'lead_source',
  'Source URL': 'source_url',
} as const;

export const OSSI_AGENT_INSTRUCTIONS = [
  'Treat the Ossi CRM record as the source of truth for customer status.',
  'When asked about a customer, summarize current stage, owner, pain points, last activity, and next action.',
  'Create tasks and email drafts only when requested; never send an outbound email without explicit human approval.',
  'Do not invent customer facts. Link the source record or document for every material claim.',
  'When a follow-up is overdue, propose the smallest useful next action and identify the owner.',
] as const;

export const OSSI_EMAIL_APPROVAL_RULES = {
  draftByDefault: true,
  sendRequiresExplicitApproval: true,
  permittedApprovers: ['admin', 'sales'],
  automaticSending: false,
} as const;

export const OSSI_CRM_CONFIG = {
  name: 'Ossi Customer CRM',
  launchDefinition: OSSI_LAUNCH_DEFINITION,
  functions: OSSI_FUNCTIONS,
  fields: OSSI_CUSTOMER_FIELDS,
  stages: OSSI_SALES_STAGES,
  followUpRules: OSSI_FOLLOW_UP_RULES,
  roles: OSSI_ROLES,
  reports: OSSI_REPORTS,
  notionColumnMap: OSSI_NOTION_COLUMN_MAP,
  agentInstructions: OSSI_AGENT_INSTRUCTIONS,
  emailApproval: OSSI_EMAIL_APPROVAL_RULES,
} as const;
