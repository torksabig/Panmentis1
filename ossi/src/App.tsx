import HomeActivity from './HomeActivity';
import ContextNav from './ContextNav';
import HomeComposer from './HomeComposer';
import IconRail from './IconRail';
import Intelligence from './Intelligence';
import { askAssistant } from './api';
import LeadFilters from './LeadFilters';
import {entries, SearchDialog, WorkList, type Entry} from './Work';
import {getWork,type WorkspaceData} from './api';
import { Icp } from './Icp';
import type { Weights } from './api';
import { For, Show, createEffect, createMemo, createSignal, onCleanup, onMount } from 'solid-js';
import { reviseFollowUp, addActivity, changeOwnPassword, completeFollowUp, createContact, createCustomer, createFollowUp, createTeamMember, getAuthSession, getSummaryReport, listCustomers, listTeamMembers, loginWithPassword, logout, updateCustomer, updateTeamMember, type Customer, type SummaryReport, type TeamMember } from './api';

import { WorkspaceNav, readRoute, pathFor, type View } from './Workspace';
const pipelineStages = ['Varaamaton', 'Työstettävä', 'Vastasi', 'Ei vastausta', 'Palaa myöhemmin', 'Kvalifioitu', 'Tapaaminen sovittu', 'Tarjous', 'Pilotti', 'Tarjous / pilotti', 'Varaus tehty'];
const teamRoles = ['admin', 'manager', 'sales', 'member', 'viewer'];
const viewEnglish: Record<View, string> = {
  Home: 'Home', Tasks:'Tasks', Inbox:'Inbox', CRM: 'CRM', Prospektit: 'Prospects', Yritykset: 'Companies', Henkilöt: 'People', Soitot: 'Calls',
  Seurannat: 'Follow-ups', Myyntiputki: 'Pipeline', Pilotit: 'Pilots', Raportit: 'Reports', Tiimi: 'Team', Intelligence: 'Intelligence',
};
const statusEnglish: Record<string, string> = {
  Varaamaton: 'Unassigned', Työstettävä: 'In progress', Vastasi: 'Answered', 'Ei vastausta': 'No answer',
  'Palaa myöhemmin': 'Call back later', Kvalifioitu: 'Qualified', 'Tapaaminen sovittu': 'Meeting booked',
  Tarjous: 'Proposal', Pilotti: 'Pilot', 'Tarjous / pilotti': 'Proposal / pilot', 'Varaus tehty': 'Booked',
  Asiakas: 'Customer', 'Ei kiinnostunut': 'Not interested', Voitettu: 'Won', 'Hävitty / ei ajankohtainen': 'Lost / not now',
  'Ei pilottia': 'No pilot', Ehdotus: 'Proposed', Hyväksytty: 'Approved', 'Data vastaanotettu': 'Data received',
  Käynnissä: 'In progress', Valmis: 'Complete', 'Muunnettu jatkuvaksi': 'Converted to recurring', 'Ei jatkoon': 'Not proceeding',
  'Ei ehdotettu': 'Not proposed', Lähetetty: 'Sent', Allekirjoitettu: 'Signed', 'Ei hyväksytty': 'Declined',
  Odottaa: 'Pending', Vastaanotettu: 'Received', Tarkistettu: 'Reviewed', Avoin: 'Open', 'Muunna asiakkaaksi': 'Convert to customer',
  'Jatka pilottia': 'Extend pilot', Sulje: 'Close',
};
type Language = 'fi' | 'en';
const LANGUAGE_STORAGE_KEY = 'ossi-language';

const dayFormat = new Intl.DateTimeFormat('sv-SE', { timeZone:'Europe/Helsinki' });
const today = () => dayFormat.format(new Date());

export function App() {
  const [language, setLanguage] = createSignal<Language>(localStorage.getItem(LANGUAGE_STORAGE_KEY) === 'en' ? 'en' : 'fi');
  const tx = (finnish: string, english: string) => language() === 'fi' ? finnish : english;
  const label = (value: string) => language() === 'fi' ? value : statusEnglish[value] ?? value;
  const viewLabel = (item: View) => language() === 'fi' ? (item==='Home'?'Koti':item==='Tasks'?'Tehtävät':item==='Inbox'?'Saapuneet':item === 'Intelligence' ? 'Älykkyys' : item) : viewEnglish[item];
  const roleLabel = (role: string) => ({ admin: tx('Järjestelmänvalvoja', 'Administrator'), manager: tx('Myyntijohtaja', 'Sales manager'), sales: tx('Myyjä', 'Salesperson'), member: tx('Käyttäjä', 'Member'), viewer: tx('Katselija', 'Viewer') })[role] ?? role;
  const numberLocale = () => language() === 'fi' ? 'fi-FI' : 'en-GB';
  function switchLanguage() {
    const next = language() === 'fi' ? 'en' : 'fi';
    setLanguage(next);
    localStorage.setItem(LANGUAGE_STORAGE_KEY, next);
  }
  createEffect(() => { document.documentElement.lang = language(); });
  const [rubric,setRubric]=createSignal<{weights:Weights;defaults:Weights}>();
  let dirty=false;
  let trigger:HTMLElement|null=null;
  function closeCompany(){
    if(dirty && !confirm(tx('Hylätäänkö ICP-muutokset?', 'Discard ICP changes?'))) return;
    dirty=false;
    setSelectedId();
    if(trigger?.isConnected) trigger.focus();
  }
  const scoreText=(c:Customer)=>c.icp?.score==null?'ICP —':'ICP '+c.icp.score+'/100 · '+tx('kattavuus','coverage')+' '+c.icp.coverage+'%';
  const [customers, setCustomers] = createSignal<Customer[]>([]);
  const [summary, setSummary] = createSignal<SummaryReport>();
  const [reportFrom, setReportFrom] = createSignal(dayFormat.format(Date.now() - 29 * 86400000));
  const [reportTo, setReportTo] = createSignal(today());
  const [reportStage,setReportStage]=createSignal('');
  const [reportOwner, setReportOwner] = createSignal('');
  const [authenticated, setAuthenticated] = createSignal(true);
  const [loginEmail, setLoginEmail] = createSignal('');
  const [loginPassword, setLoginPassword] = createSignal('');
  const [currentUser, setCurrentUser] = createSignal('');
  const [currentRole, setCurrentRole] = createSignal('');
  const canUseAssistant = () => ['admin','manager','sales','member'].includes(currentRole());
  const [team, setTeam] = createSignal<TeamMember[]>([]);
  const [teamName, setTeamName] = createSignal('');
  const [teamEmail, setTeamEmail] = createSignal('');
  const [teamPassword, setTeamPassword] = createSignal('');
  const [teamRole, setTeamRole] = createSignal('sales');
  const [passwordDialog, setPasswordDialog] = createSignal(false);
  const [currentPassword, setCurrentPassword] = createSignal('');
  const [newPassword, setNewPassword] = createSignal('');
  const [confirmPassword, setConfirmPassword] = createSignal('');
  const [selectedId, setSelectedId] = createSignal<string>();
  const [view,setView]=createSignal<View>(readRoute());
  const scroll = new Map<View,number>();
  const [work,setWork]=createSignal<WorkspaceData>({people:{},tasks:[],me:''});
  const [finding,setFinding]=createSignal(false);
  const [target,setTarget]=createSignal('');
  const workPage=()=>view()==='Tasks'||view()==='Inbox';
  const rows=createMemo(()=>entries(work(),customers(),currentUser()));
  const assigned=createMemo(()=>rows().filter(e=>e.mine&&!e.done));
  function openEntry(e:Entry){
    if(e.customer) openTask(e.customer,e.id);
    else {go('Tasks');setTarget(e.id);}
  }
  onMount(()=>{
    function shortcut(event:KeyboardEvent){
      if((event.metaKey||event.ctrlKey)&&event.key.toLowerCase()==='k' && authenticated()&&!selectedId()&&!passwordDialog()){
        event.preventDefault();setFinding(true);
      }
    }
    window.addEventListener('keydown',shortcut);
    onCleanup(()=>window.removeEventListener('keydown',shortcut));
  });
  function go(next:View,historyChange=false){
    if(next==='Tiimi' && currentRole()!=='admin') next='Home';
    if(selectedId()){
      closeCompany();
      if(selectedId()){history.replaceState(null,'',pathFor(view()));return;}
    }
    scroll.set(view(),window.scrollY);
    const url=pathFor(next);
    if(location.pathname+location.hash!==url){
      if(historyChange) history.replaceState(null,'',url);
      else history.pushState(null,'',url);
    }
    setCreating(false);
    setTarget(''); setView(next);
    requestAnimationFrame(()=>window.scrollTo(0,scroll.get(next)??0));
  }
  onMount(()=>{
    const back=()=>go(readRoute(),true);
    window.addEventListener('popstate',back);
    onCleanup(()=>window.removeEventListener('popstate',back));
  });
  createEffect(()=>{document.title=viewLabel(view())+' · Ossi'});
  const [queries, setQueries] = createSignal<Partial<Record<View,string>>>({});
  const search = () => queries()[view()] ?? '';
  const setSearch = (q:string) => setQueries(old=>({...old,[view()]:q}));
  const [day,setDay] = createSignal(today());
  onMount(()=>{
    const timer = window.setInterval(()=>setDay(today()),30000);
    onCleanup(()=>clearInterval(timer));
  });
  const overdue=(due:string)=>Boolean(due && due < day());
const homeOverview = createMemo(() => {
  const allCustomers = customers();
  const filteredCustomers = allCustomers.filter(c => pipelineStages.includes(c.stage));
  const count = filteredCustomers.length;
  const total = filteredCustomers.reduce((sum, c) => sum + Number(c.opportunity_value || 0), 0);
  const recent = allCustomers
.flatMap(c => c.activities.filter(a => a.type === 'call').map(a => ({ c, a })))
    .filter(pair => (pair.a.created_at ?? 0) > 0)
    .sort((a, b) => (b.a.created_at ?? 0) - (a.a.created_at ?? 0))
    .slice(0, 3);
  return { count, total, recent };
});
const [homeFilter, setHomeFilter] = createSignal<"all" | "today" | "overdue">("all");
const homeRows = createMemo(() => {
  const filter = homeFilter();
  return filter === "all"
    ? assigned()
    : assigned().filter(e => {
        if (filter === "today") return e.due === day();
        if (filter === "overdue") return overdue(e.due);
        return true;
      });
});
  const match=(...items:(string|undefined)[])=>items.join(' ').toLocaleLowerCase(language()).includes(search().trim().toLocaleLowerCase(language()));
  const companyFields=(c:Customer)=>[c.name,c.domain,c.area,c.segment,c.owner];
  const people=createMemo(()=>customers().flatMap(c=>{
    const contacts=c.contacts?.length?c.contacts:c.contact?[{name:c.contact,role:c.role,email:c.email,phone:c.phone}]:[];
    return contacts.filter(person=>match(...companyFields(c),person.name,person.role,person.email,person.phone))
      .map(person=>({c,person}));
  }).sort((a,b)=>a.person.name.localeCompare(b.person.name,language())));
  const calls=createMemo(()=>customers().flatMap(c=>c.activities
    .filter(a=>a.type==='call' && match(...companyFields(c),c.contact,a.summary,label(a.summary)))
    .map(a=>({a,c}))).sort((a,b)=>(b.a.created_at??0)-(a.a.created_at??0)));
  const callTime=(stamp?:number)=>stamp?new Date(stamp*1000).toLocaleString(numberLocale(),{
    timeZone:'Europe/Helsinki',dateStyle:'medium',timeStyle:'short'
  }):'—';
  const [error, setError] = createSignal('');
  const [loading, setLoading] = createSignal(true);
  const [creating, setCreating] = createSignal(false);
  const [name, setName] = createSignal('');
  const [notes, setNotes] = createSignal('');
  const [buyingSignal, setBuyingSignal] = createSignal('');
  const [saving, setSaving] = createSignal(false);
  const [taskTitle, setTaskTitle] = createSignal('');
  const [pipelineStage, setPipelineStage] = createSignal('');
  const [opportunityValue, setOpportunityValue] = createSignal('');
  const [expectedClose, setExpectedClose] = createSignal('');
  const [lostReason, setLostReason] = createSignal('');
  const [pilotStatus, setPilotStatus] = createSignal('Ei pilottia');
  const [pilotAgreementStatus, setPilotAgreementStatus] = createSignal('Ei ehdotettu');
  const [pilotDataStatus, setPilotDataStatus] = createSignal('Ei pyydetty');
  const [pilotStartDate, setPilotStartDate] = createSignal('');
  const [pilotEndDate, setPilotEndDate] = createSignal('');
  const [pilotResponsibilities, setPilotResponsibilities] = createSignal('');
  const [pilotResults, setPilotResults] = createSignal('');
  const [pilotFeedback, setPilotFeedback] = createSignal('');
  const [pilotConversionDecision, setPilotConversionDecision] = createSignal('Avoin');
  const [pilotNotes, setPilotNotes] = createSignal('');
  const [contactName, setContactName] = createSignal('');
  const [contactRole, setContactRole] = createSignal('');
  const [contactEmail, setContactEmail] = createSignal('');
  const [contactPhone, setContactPhone] = createSignal('');
  const [taskDate, setTaskDate] = createSignal(today());
  const selected = createMemo(() => customers().find((customer) => customer.id === selectedId()));
  const visible = createMemo(() => customers().filter((customer) => {
    const matches=match(...companyFields(customer),customer.contact,customer.email,customer.phone,customer.buying_signal,
      ...customer.contacts.flatMap(c=>[c.name,c.role,c.phone,c.email]),
      ...customer.tasks.filter(t=>t.status==='Avoin').flatMap(t=>[t.title,t.owner]));
    if (!matches) return false;
    if (view() === 'CRM') return true;
    if (view() === 'Prospektit') return !['Asiakas', 'Ei kiinnostunut', 'Voitettu', 'Hävitty / ei ajankohtainen'].includes(customer.stage);
    if (view() === 'Yritykset') return true;
    if (view() === 'Seurannat') return (customer.tasks ?? []).some((task) => task.status === 'Avoin');
    if (view() === 'Myyntiputki') return pipelineStages.includes(customer.stage);
    if (view() === 'Pilotit') return Boolean(customer.pilot_status && customer.pilot_status !== 'Ei pilottia');
    if (view() === 'Soitot') return (customer.activities ?? []).some((activity) => activity.type === 'call');
    return true;
  }));

const [leadStage, setLeadStage] = createSignal('');
const [leadSegment, setLeadSegment] = createSignal('');
const [leadSort, setLeadSort] = createSignal<'name-asc'|'name-desc'|'stage-asc'|'value-desc'>('name-asc');

const leadStages = createMemo<string[]>(() => [...new Set(visible().map(c => c.stage).filter(s => s))].sort());
const leadSegments = createMemo<string[]>(() => [...new Set(visible().map(c => c.segment).filter(s => s))].sort());

const leadRows = createMemo<Customer[]>(() => {
  const rows = visible()
    .filter(c => leadStage() === '' || c.stage === leadStage())
    .filter(c => leadSegment() === '' || c.segment === leadSegment());

  return [...rows].sort((a, b) => {
    const aVal = typeof a.opportunity_value === 'number' ? a.opportunity_value : -Infinity;
    const bVal = typeof b.opportunity_value === 'number' ? b.opportunity_value : -Infinity;

    switch (leadSort()) {
      case 'name-asc':
        return a.name.localeCompare(b.name);
      case 'name-desc':
        return b.name.localeCompare(a.name);
      case 'stage-asc':
        return a.stage.localeCompare(b.stage) || a.name.localeCompare(b.name);
      case 'value-desc':
        return bVal === aVal
          ? a.name.localeCompare(b.name)
          : bVal - aVal;
    }
    return 0;
  });
});

  const callsDue=createMemo(()=>visible().filter(c=>c.phone && ['Varaamaton','Työstettävä','Ei vastausta','Palaa myöhemmin'].includes(c.stage)
    && (!c.due_date || c.due_date<=day())).sort((a,b)=>(a.due_date||'9999').localeCompare(b.due_date||'9999')).slice(0,5));
  const meetings=createMemo(()=>visible().filter(c=>['Tapaaminen sovittu','Varaus tehty'].includes(c.stage)));
  const tasks=createMemo(()=>visible().flatMap(customer=>customer.tasks.filter(task=>task.status==='Avoin')
    .map(task=>({customer,task}))).sort((a,b)=>(a.task.due_date||'9999').localeCompare(b.task.due_date||'9999')));
  const accounts = createMemo(()=>customers().filter(c=>c.owner===currentUser() && Boolean(currentUser())));
  function openTask(customer:Customer,id:string){
    open(customer);
    requestAnimationFrame(()=>{
      const details=document.getElementById('task-'+id) as HTMLDetailsElement|null;
      if(details){
        details.open=true;
        details.querySelector('summary')?.focus();
        details.scrollIntoView({block:'center'});
      }
    });
  }

  async function reload() {
    setLoading(true);
    try {
      const auth = await getAuthSession();
      if (!auth.authenticated) { setFinding(false); setWork({people:{},tasks:[],me:''});setCustomers([]);setAuthenticated(false); setCurrentUser(''); setCurrentRole(''); setTeam([]); setError(''); return; }
      setAuthenticated(true);
      setCurrentUser(auth.user?.display_name || auth.user?.email || auth.user?.user_id || '');
      setCurrentRole(auth.user?.role || '');
      if(view()==='Tiimi' && currentRole()!=='admin') go('Home',true);
      const [leads, reportData, roster, workData] = await Promise.all([
        listCustomers(), auth.user?.role==='member'?Promise.resolve(undefined):getSummaryReport(reportFrom(), reportTo(), reportOwner(), reportStage()),
        auth.user?.role === 'admin' ? listTeamMembers() : Promise.resolve([]), getWork(),
      ]);
      setWork(workData); setRubric(leads); setCustomers(leads.leads); setSummary(reportData); setTeam(roster); setError('');
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : tx('CRM-yhteys epäonnistui', 'CRM connection failed');
      if (message.includes('(401)')) { setFinding(false); setWork({people:{},tasks:[],me:''});setCustomers([]);setAuthenticated(false); setCurrentUser(''); setCurrentRole(''); setTeam([]); setError(''); }
      else setError(message);
    } finally { setLoading(false); }
  }
  onMount(reload);
  async function refreshReport() { try { setSummary(await getSummaryReport(reportFrom(), reportTo(), reportOwner(), reportStage())); setError(''); } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Raportin lataus epäonnistui', 'Could not load the report')); } }
  async function login(event: SubmitEvent) {
    event.preventDefault(); setSaving(true); setError('');
    try { const user = await loginWithPassword(loginEmail().trim(), loginPassword()); setCurrentUser(user.display_name || user.email); setAuthenticated(true); setLoginPassword(''); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Kirjautuminen epäonnistui', 'Sign-in failed')); }
    finally { setSaving(false); }
  }
  async function signOut() { try { await logout(); setQueries({}); setSelectedId(); scroll.clear(); setView('Home'); history.replaceState(null,'',pathFor('Home')); setFinding(false); setWork({people:{},tasks:[],me:''});setCustomers([]);setAuthenticated(false); setCurrentRole(''); setCustomers([]); setTeam([]); } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Uloskirjautuminen epäonnistui', 'Sign-out failed')); } }
  async function changePassword(event: SubmitEvent) {
    event.preventDefault();
    if (newPassword().length < 12) { setError(tx('Uudessa salasanassa pitää olla vähintään 12 merkkiä', 'The new password must be at least 12 characters')); return; }
    if (newPassword() !== confirmPassword()) { setError(tx('Salasanat eivät täsmää', 'Passwords do not match')); return; }
    setSaving(true); setError('');
    try {
      await changeOwnPassword(currentPassword(), newPassword());
      setFinding(false); setWork({people:{},tasks:[],me:''});setCustomers([]);setAuthenticated(false); setCurrentUser(''); setCurrentRole(''); setCustomers([]); setTeam([]);
      setPasswordDialog(false); setCurrentPassword(''); setNewPassword(''); setConfirmPassword('');
      setError(tx('Salasana vaihdettiin. Kirjaudu uudelleen uudella salasanalla.', 'Password changed. Sign in again with your new password.'));
    } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Salasanan vaihto epäonnistui', 'Could not change the password')); }
    finally { setSaving(false); }
  }
  async function create() {
    if (!name().trim()) return;
    setSaving(true);
    try { await createCustomer(name().trim()); setName(''); setCreating(false); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Yrityksen luonti epäonnistui', 'Could not create the company')); }
    finally { setSaving(false); }
  }
  async function saveNotes() {
    const customer = selected();
    if (!customer || notes() === customer.notes) return;
    setSaving(true);
    try { await updateCustomer(customer.id, { notes: notes() }); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Muistiinpanojen tallennus epäonnistui', 'Could not save notes')); }
    finally { setSaving(false); }
  }
  async function saveBuyingSignal() {
    const customer = selected();
    if (!customer || buyingSignal() === (customer.buying_signal ?? '')) return;
    setSaving(true);
    try { await updateCustomer(customer.id, { buying_signal: buyingSignal() }); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Ostosignaalin tallennus epäonnistui', 'Could not save the buying signal')); }
    finally { setSaving(false); }
  }
  async function addFollowUp() {
    const customer = selected();
    if (!customer || !taskTitle().trim() || !taskDate()) return;
    setSaving(true);
    try { await createFollowUp(customer.id, { title: taskTitle().trim(), due_date: taskDate(), owner: customer.owner || currentUser() }); setTaskTitle(''); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Seurantatehtävän luonti epäonnistui', 'Could not create the follow-up task')); }
    finally { setSaving(false); }
  }
  async function finishFollowUp(taskId: string) {
    const customer = selected(); if (!customer) return;
    setSaving(true);
    try { await completeFollowUp(customer.id, taskId); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Seurantatehtävän valmistuminen epäonnistui', 'Could not complete the follow-up task')); }
    finally { setSaving(false); }
  }
  async function logCall(outcome: string) {
    const customer = selected(); if (!customer) return;
    setSaving(true);
    try {
      await addActivity(customer.id, 'call', outcome, outcome);
      setPipelineStage(outcome);
      if (outcome === 'Ei kiinnostunut') setLostReason('Ei kiinnostunut puhelun perusteella');
      await reload();
    } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Puhelua ei voitu kirjata', 'Could not log the call')); }
    finally { setSaving(false); }
  }
  async function saveOpportunity() {
    const customer = selected(); if (!customer) return;
    const value = Number(opportunityValue());
    if (!Number.isFinite(value) || value < 0) { setError(tx('Arvon pitää olla nolla tai positiivinen luku', 'Value must be zero or a positive number')); return; }
    if (pipelineStage() === 'Ei kiinnostunut' && !lostReason().trim()) { setError(tx('Kirjaa häviön syy', 'Enter a reason for the loss')); return; }
    setSaving(true);
    try {
      await updateCustomer(customer.id, { stage: pipelineStage(), opportunity_value: value, expected_close_date: expectedClose(), lost_reason: pipelineStage() === 'Ei kiinnostunut' ? lostReason().trim() : '' });
      await reload();
    } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Myyntimahdollisuuden tallennus epäonnistui', 'Could not save the opportunity')); }
    finally { setSaving(false); }
  }
  async function savePilot() {
    const customer = selected(); if (!customer) return;
    setSaving(true);
    try { await updateCustomer(customer.id, { pilot_status: pilotStatus(), pilot_agreement_status: pilotAgreementStatus(), pilot_data_status: pilotDataStatus(), pilot_start_date: pilotStartDate(), pilot_end_date: pilotEndDate(), pilot_responsibilities: pilotResponsibilities(), pilot_results: pilotResults(), pilot_feedback: pilotFeedback(), pilot_conversion_decision: pilotConversionDecision(), pilot_notes: pilotNotes() }); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Pilotin tietojen tallennus epäonnistui', 'Could not save pilot details')); }
    finally { setSaving(false); }
  }
  async function addContact() {
    const customer = selected(); if (!customer || !contactName().trim()) return;
    setSaving(true);
    try { await createContact(customer.id, { name: contactName().trim(), role: contactRole().trim(), email: contactEmail().trim(), phone: contactPhone().trim() }); setContactName(''); setContactRole(''); setContactEmail(''); setContactPhone(''); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Yhteyshenkilön lisäys epäonnistui', 'Could not add the contact')); }
    finally { setSaving(false); }
  }
  async function claimLead(customer: Customer) {
    if (!currentUser().trim() || customer.owner) return;
    setSaving(true);
    try { await updateCustomer(customer.id, { owner: currentUser().trim() }); await reload(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Liidin ottaminen epäonnistui', 'Could not claim the lead')); }
    finally { setSaving(false); }
  }
  async function addTeamMember() {
    const email = teamEmail().trim().toLowerCase();
    if (!teamName().trim() || !email || teamPassword().length < 12) {
      setError(tx('Täytä nimi, sähköposti ja vähintään 12 merkin salasana', 'Enter a name, email, and password with at least 12 characters'));
      return;
    }
    setSaving(true);
    try {
      await createTeamMember({ user_id: email, display_name: teamName().trim(), email, role: teamRole(), password: teamPassword() });
      setTeamName(''); setTeamEmail(''); setTeamPassword('');
      setTeam(await listTeamMembers()); setError('');
    } catch (cause) { setError(cause instanceof Error ? cause.message : tx('Tiimin jäsenen lisääminen epäonnistui', 'Could not add the team member')); }
    finally { setSaving(false); }
  }
  async function changeTeamRole(member: TeamMember, role: string) {
    if (member.role === role) return;
    setSaving(true);
    try { await updateTeamMember(member.user_id, { role }); setTeam(await listTeamMembers()); setError(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Tiimiroolin muuttaminen epäonnistui', 'Could not change the team role')); }
    finally { setSaving(false); }
  }
  async function toggleTeamMember(member: TeamMember) {
    setSaving(true);
    try { await updateTeamMember(member.user_id, { active: !Boolean(member.active) }); setTeam(await listTeamMembers()); setError(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : tx('Tiimin jäsenen tilan muuttaminen epäonnistui', 'Could not change the team member status')); }
    finally { setSaving(false); }
  }
  function open(customer: Customer) { trigger=document.activeElement as HTMLElement; dirty=false; setSelectedId(customer.id); setNotes(customer.notes ?? ''); setBuyingSignal(customer.buying_signal ?? ''); setPipelineStage(customer.stage ?? 'Varaamaton'); setOpportunityValue(String(customer.opportunity_value ?? 0)); setExpectedClose(customer.expected_close_date ?? ''); setLostReason(customer.lost_reason ?? ''); setPilotStatus(customer.pilot_status || 'Ei pilottia'); setPilotAgreementStatus(customer.pilot_agreement_status || 'Ei ehdotettu'); setPilotDataStatus(customer.pilot_data_status || 'Ei pyydetty'); setPilotStartDate(customer.pilot_start_date || ''); setPilotEndDate(customer.pilot_end_date || ''); setPilotResponsibilities(customer.pilot_responsibilities || ''); setPilotResults(customer.pilot_results || ''); setPilotFeedback(customer.pilot_feedback || ''); setPilotConversionDecision(customer.pilot_conversion_decision || 'Avoin'); setPilotNotes(customer.pilot_notes || ''); }

  return <Show when={authenticated()} fallback={<main class="login-page"><button class="language-switch" aria-label={tx('Vaihda kieli englanniksi', 'Switch language to Finnish')} onClick={switchLanguage}>{language() === 'fi' ? 'EN' : 'FI'}</button><form class="login-card" onSubmit={(event) => void login(event)}><div class="brand-icon">O</div><div class="breadcrumb">PANMENTIS · OSSI</div><h1>{tx('Kirjaudu CRM:ään', 'Sign in to CRM')}</h1><p>{tx('Käytä Ossi-tiliäsi jatkaaksesi.', 'Sign in with your Ossi account to continue.')}</p><Show when={error()}><div class="error" role="alert">{error()}</div></Show><label>{tx('Sähköposti', 'Email')}<input type="email" autocomplete="username" required value={loginEmail()} onInput={(event) => setLoginEmail(event.currentTarget.value)} /></label><label>{tx('Salasana', 'Password')}<input type="password" autocomplete="current-password" required value={loginPassword()} onInput={(event) => setLoginPassword(event.currentTarget.value)} /></label><button class="primary" disabled={saving()}>{tx('Kirjaudu', 'Sign in')}</button></form></main>}><div class="shell">
<IconRail
  label={tx('Pikavalikko', 'Quick navigation')}
  items={[
    {
      id: "home",
      label: tx('Avaa koti', 'Open Home'),
      icon: 'home' as const,
      active: view() === 'Home',
      onSelect: () => go('Home')
    },
    {
      id: "search",
      label: tx('Avaa haku', 'Open Search'),
      icon: 'search' as const,
      onSelect: () => setFinding(true)
    },
    {
      id: "inbox",
      label: tx('Avaa saapuneet', 'Open Inbox'),
      icon: 'inbox' as const,
      active: view() === 'Inbox',
      onSelect: () => go('Inbox')
    },
    {
      id: "crm",
      label: tx('Avaa CRM', 'Open CRM'),
      icon: 'crm' as const,
      active: ['CRM', 'Prospektit', 'Yritykset', 'Henkilöt', 'Soitot', 'Seurannat', 'Myyntiputki', 'Pilotit', 'Raportit'].includes(view()),
      onSelect: () => go('CRM')
    },
    {
      id: "tasks",
      label: tx('Avaa tehtävät', 'Open Tasks'),
      icon: 'tasks' as const,
      active: view() === 'Tasks',
      onSelect: () => go('Tasks')
    },
    ...(canUseAssistant() ? [{
      id: "ai",
      label: tx('Avaa älykkyys', 'Open Intelligence'),
      icon: 'ai' as const,
      active: view() === 'Intelligence',
      onSelect: () => go('Intelligence')
    }] : []),
    ...(currentRole() === 'admin' ? [{
      id: "team",
      label: tx('Avaa tiimi', 'Open Team'),
      icon: 'settings' as const,
      active: view() === 'Tiimi',
      onSelect: () => go('Tiimi')
    }] : [])
  ]}
/>
    <aside class="sidebar"><div class="brand"><span class="brand-icon">O</span><div><strong>Ossi</strong><small>Panmentis</small></div></div>
      <div class="desktop-context"><ContextNav view={view()} admin={currentRole()==='admin'} assistant={canUseAssistant()} go={go} label={viewLabel} tx={tx} search={()=>setFinding(true)}/><Show when={view()==='Home'}><HomeActivity items={assigned()} today={day()} tx={tx} open={openEntry}/></Show></div>
      <div class="mobile-context"><WorkspaceNav count={assigned().length} search={()=>setFinding(true)} view={view()} admin={currentRole()==='admin'} assistant={canUseAssistant()} go={go} label={viewLabel} tx={tx}/></div>
      <div class="side-bottom"><Show when={currentUser()}><div class="account-footer"><button onClick={() => { setError(''); setPasswordDialog(true); }}>{tx('Vaihda salasana', 'Change password')}</button><button onClick={() => void signOut()}>{tx('Kirjaudu ulos', 'Sign out')}</button></div></Show></div></aside>
    <main class="main"><header class="top"><div><h1>{viewLabel(view())}</h1></div><div class="header-actions"><button class="language-switch" aria-label={tx('Vaihda kieli englanniksi', 'Switch language to Finnish')} onClick={switchLanguage}>{language() === 'fi' ? 'EN' : 'FI'}</button><Show when={!workPage() && view() !== 'Home' && view() !== 'Tiimi' && currentRole()!=='viewer' && view() !== 'Intelligence'}><button class="primary" onClick={() => setCreating(true)}>＋ {tx('Uusi yritys', 'New company')}</button></Show></div></header>
      <Show when={error()}><div class="error" role="alert">{error()} <button onClick={reload}>{tx('Yritä uudelleen', 'Try again')}</button></div></Show>
      <Show when={!workPage() && view() !== 'Home' && view() !== 'Tiimi' && view() !== 'Raportit' && view() !== 'Intelligence'}><div class="toolbar" ><input aria-label={tx('Hae asiakkaita', 'Search customers')} placeholder={tx('Hae yritystä, henkilöä tai segmenttiä', 'Search companies, people, or segments')} value={search()} onInput={(event) => setSearch(event.currentTarget.value)} /><Show when={view() !== 'Henkilöt' && view() !== 'Soitot'} fallback={<span>{view()==='Henkilöt'?people().length:calls().length}</span>}><span>{(view() === 'Prospektit' || view() === 'Yritykset' ? leadRows().length : visible().length)} {(view() === 'Prospektit' || view() === 'Yritykset' ? leadRows().length : visible().length) === 1 ? tx('yritys', 'company') : tx('yritystä', 'companies')}</span></Show></div></Show>
      <Show when={creating() && view() !== 'Tiimi' && view() !== 'Intelligence'}><form class="create" onSubmit={(event) => { event.preventDefault(); void create(); }}><input aria-label={tx('Uuden yrityksen nimi', 'New company name')} placeholder={tx('Yrityksen nimi', 'Company name')} value={name()} onInput={(event) => setName(event.currentTarget.value)} /><button class="primary" disabled={saving()}>{tx('Luo', 'Create')}</button><button type="button" onClick={() => setCreating(false)}>{tx('Peruuta', 'Cancel')}</button></form></Show>
      <Show when={finding()}><SearchDialog tx={tx} label={viewLabel} admin={currentRole()==='admin'} assistant={canUseAssistant()} customers={customers()} rows={rows()} go={go} open={openEntry} company={open} close={()=>setFinding(false)}/></Show>
      <Show keyed when={!loading() && workPage() && view()}>{page=>
        <WorkList data={work()} rows={rows()} customers={customers()} day={day()} tx={tx} inbox={page==='Inbox'}
          editable={currentRole()!=='viewer'} reload={reload} open={openEntry} selected={target()} clear={()=>setTarget('')}/>
      }</Show>
      <Show when={!loading() && view()==='Home'}>
        <Show when={canUseAssistant()}><HomeComposer language={language()} ask={askAssistant} openSource={(id) => {const customer = customers().find(c => c.id === id); if (customer) open(customer);}} /></Show>
        <div class="daily-dashboard workspace-home">
          <header><h2>{currentUser()}</h2><button class="primary" onClick={()=>go('CRM')}>{tx('Avaa CRM','Open CRM')} →</button></header>
          <section class="daily-work">
            <h2>{tx('Omat tehtävät','My tasks')} · {assigned().length}</h2>
<div class="due-options">
  <button aria-pressed={homeFilter() === "all"} onClick={() => setHomeFilter("all")}>
    {tx('Kaikki', 'All')} ({assigned().length})
  </button>
  <button aria-pressed={homeFilter() === "today"} onClick={() => setHomeFilter("today")}>
    {tx('Tänään', 'Today')} ({assigned().filter(e => e.due === day()).length})
  </button>
  <button aria-pressed={homeFilter() === "overdue"} onClick={() => setHomeFilter("overdue")}>
    {tx('Myöhässä', 'Overdue')} ({assigned().filter(e => overdue(e.due)).length})
  </button>
</div>
              <Show when={homeRows().length} fallback={<p>{assigned().length ? tx('Ei osumia.','No matching tasks.') : tx('Ei avoimia tehtäviä.','No open tasks assigned to you.')}</p>}>
                <For each={homeRows()}>{e=><button class="daily-task" onClick={()=>openEntry(e)}>
                <span><strong>{e.title}</strong><small>{e.customer?.name||tx('Työtila','Workspace')}</small></span>
                <time classList={{overdue:overdue(e.due)}}>{e.due||'—'}</time>
              </button>}</For>
            </Show>
          </section>
<section class="daily-work">
  <button class="daily-task" onClick={() => go('Myyntiputki')}>
    {tx('Avoin myyntiputki', 'Open pipeline')} {homeOverview().count} - {homeOverview().total.toLocaleString(numberLocale())} €
  </button>
<h3>{tx('Viimeisimmät puhelut', 'Recent calls')}</h3>
  <Show when={homeOverview().recent.length === 0}>
<div>{tx('Ei viimeaikaisia puheluita.', 'No recent calls.')}</div>
  </Show>
  <For each={homeOverview().recent}>
    {({ c, a }) => (
      <button class="daily-task" onClick={() => open(c)}>
        {c.name} - {label(a.summary)} - {callTime(a.created_at)}
      </button>
    )}
  </For>
</section>
          <section class="daily-work">
            <h2>{tx('Omat yritykset','My companies')} · {accounts().length}</h2>
            <Show when={accounts().length} fallback={<p>{tx('Sinulle ei ole osoitettu yrityksiä.','No companies assigned to you.')}</p>}>
              <For each={accounts()}>{c=><button class="daily-task" onClick={()=>open(c)}>
                <span><strong>{c.name}</strong><small>{c.contact}</small></span>{label(c.stage)}
              </button>}</For>
            </Show>
          </section>
        </div>
      </Show>
      <Show when={!loading() && view() === 'CRM'}><div class="daily-dashboard"><div class="daily-metrics"><article><small>{tx('Avoimet yritykset', 'Open companies')}</small><strong>{visible().filter((customer) => !['Asiakas', 'Ei kiinnostunut', 'Voitettu', 'Hävitty / ei ajankohtainen'].includes(customer.stage)).length}</strong></article><article><small>{tx('Seurannat tänään', 'Follow-ups today')}</small><strong>{tasks().filter(({task})=>task.due_date===day()).length}</strong></article><article><small>{tx('Myöhässä', 'Overdue')}</small><strong>{tasks().filter(({task})=>overdue(task.due_date)).length}</strong></article><article><small>{tx('Aktiiviset pilotit', 'Active pilots')}</small><strong>{visible().filter((customer) => ['Hyväksytty', 'Data vastaanotettu', 'Käynnissä'].includes(customer.pilot_status)).length}</strong></article></div><div class="daily-work"><h2>{tx('Seuraavat toimenpiteet', 'Next actions')}</h2><Show when={tasks().length} fallback={<p class="empty">{tx('Ei avoimia seurantoja.','No open follow-ups.')}</p>}>
        <For each={tasks()}>{({customer,task})=><button class="daily-task" onClick={()=>openTask(customer,task.id)}>
          <span><strong>{task.title}</strong><small>{customer.name} · {task.owner || customer.owner || tx('Ei omistajaa','No owner')}</small></span>
          <time classList={{overdue:overdue(task.due_date)}}>{task.due_date || tx('Ei määräpäivää','No due date')}</time>
        </button>}</For>
      </Show></div>
      <div class="daily-work"><h2>{tx('Seuraavat puhelut','Next calls')}</h2>
        <Show when={callsDue().length} fallback={<p class="empty">{tx('Ei soitettavia yrityksiä.','No companies to call.')}</p>}>
          <For each={callsDue()}>{c=>
            <button class="daily-task" onClick={()=>open(c)}><span><strong>{c.name}</strong><small>{c.contact} · {c.phone}</small></span>{label(c.stage)}</button>
          }</For>
        </Show>
      </div>
      <Show when={meetings().length}><div class="daily-work">
        <h2>{tx('Sovitut tapaamiset','Booked meetings')}</h2>
        <For each={meetings()}>{c=><button class="daily-task" onClick={()=>open(c)}>
          <span><strong>{c.name}</strong><small>{c.contact}</small></span>{label(c.stage)}
        </button>}</For>
      </div></Show></div></Show>
      <Show when={!loading() && view() === 'Raportit'}><div class="report-view"><div class="report-filters"><label>{tx('Alkaen', 'From')}<input type="date" value={reportFrom()} onInput={(event) => { setReportFrom(event.currentTarget.value); }} onChange={() => void refreshReport()} /></label><label>{tx('Päättyen', 'To')}<input type="date" value={reportTo()} onInput={(event) => { setReportTo(event.currentTarget.value); }} onChange={() => void refreshReport()} /></label><label>{tx('Omistaja', 'Owner')}<select value={reportOwner()} onChange={(event) => { setReportOwner(event.currentTarget.value); void refreshReport(); }}><option value="">{tx('Kaikki omistajat', 'All owners')}</option><For each={[...new Set(customers().map((customer) => customer.owner).filter(Boolean))].sort()}>{(owner) => <option value={owner}>{owner}</option>}</For></select></label><label>{tx('Vaihe','Stage')}<select value={reportStage()} onChange={event=>{setReportStage(event.currentTarget.value);void refreshReport()}}>
        <option value="">{tx('Kaikki vaiheet','All stages')}</option>
        <For each={[...new Set(customers().map(c=>c.stage).filter(Boolean))].sort()}>{stage=><option value={stage}>{label(stage)}</option>}</For>
      </select></label></div><Show when={summary()}>{(data) => <><p class="report-period">{tx('Aktiviteetit', 'Activity')} {data().period.from} – {data().period.to} · {tx('Putki ja asiakasmäärät nykytilanteen mukaan', 'Pipeline and company totals reflect the current state')}</p><div class="report-metrics"><article><small>{tx('Puhelut', 'Calls')}</small><strong>{data().totals.calls}</strong></article><article><small>{tx('Yhteydet', 'Connections')}</small><strong>{data().totals.connections}</strong></article><article><small>{tx('Tapaamiset', 'Meetings')}</small><strong>{data().totals.meetings}</strong></article><article><small>{tx('Sähköpostiaktiviteetit', 'Email activities')}</small><strong>{data().totals.emails}</strong></article><article><small>{tx('Kvalifioidut', 'Qualified')}</small><strong>{data().totals.qualified}</strong></article><article><small>{tx('Avoimet mahdollisuudet', 'Open opportunities')}</small><strong>{data().totals.open_opportunities}</strong></article><article><small>{tx('Avoimen putken arvo', 'Open pipeline value')}</small><strong>{data().totals.pipeline_value.toLocaleString(numberLocale())} €</strong></article><article><small>{tx('Aktiiviset pilotit', 'Active pilots')}</small><strong>{data().totals.active_pilots}</strong></article><article><small>{tx('Voitetut / hävityt', 'Won / lost')}</small><strong>{data().totals.won} / {data().totals.lost}</strong></article><article><small>{tx('Voittoprosentti', 'Win rate')}</small><strong>{(data().totals.win_rate * 100).toLocaleString(numberLocale(), { maximumFractionDigits: 1 })} %</strong></article><article><small>{tx('Tapaamiset / puhelu', 'Meetings / call')}</small><strong>{(data().totals.meeting_per_call_rate * 100).toLocaleString(numberLocale(), { maximumFractionDigits: 1 })} %</strong></article><article><small>{tx('Yritykset', 'Companies')}</small><strong>{data().totals.companies}</strong></article></div><Show when={Object.keys(data().by_owner).length}><div class="daily-work"><h2>{tx('Aktiviteetit omistajittain', 'Activity by owner')}</h2><For each={Object.entries(data().by_owner).sort(([a],[b]) => a.localeCompare(b, language()))}>{([owner, counts]) => <div class="daily-task"><span><strong>{owner}</strong></span><span>{counts.calls} {tx('puhelua', 'calls')} · {counts.meetings} {tx('tapaamista', 'meetings')}</span></div>}</For></div></Show></>}</Show></div></Show>
      <Show when={!loading() && view() === 'Myyntiputki'}><div class="pipeline-wrap"><div class="pipeline-total"><span>{tx('Avoin myyntiputki', 'Open pipeline')}</span><strong>{visible().reduce((sum, customer) => sum + Number(customer.opportunity_value || 0), 0).toLocaleString(numberLocale())} €</strong><small>{visible().length} {tx('mahdollisuutta', 'opportunities')}</small></div><div class="pipeline-board"><For each={pipelineStages}>{(stage) => { const records = () => visible().filter((customer) => customer.stage === stage); return <section class="pipeline-column"><header><strong>{label(stage)}</strong><span>{records().length}</span><small>{records().reduce((sum, customer) => sum + Number(customer.opportunity_value || 0), 0).toLocaleString(numberLocale())} €</small></header><For each={records()}>{(customer) => <button class="pipeline-card" onClick={() => open(customer)}><strong>{customer.name}</strong><small>{customer.domain || customer.area}</small><span>{Number(customer.opportunity_value || 0).toLocaleString(numberLocale())} €</span><small>{tx('Sulkeutuu', 'Closes')} {customer.expected_close_date || tx('ei asetettu', 'not set')}</small><small>{customer.owner || tx('Ei omistajaa', 'No owner')}</small></button>}</For><Show when={!records().length}><p class="pipeline-empty">{tx('Ei mahdollisuuksia', 'No opportunities')}</p></Show></section>}}</For></div></div></Show>
      <Show when={!loading() && view() === 'Tiimi' && currentRole() === 'admin'}><section class="team-page"><div class="team-intro"><div><div class="breadcrumb">{tx('Käyttöoikeudet', 'Access')}</div><h2>{tx('Tiimin jäsenet', 'Team members')}</h2><p>{tx('Järjestelmänvalvoja ylläpitää käyttäjiä ja rooleja. Ossi ei lähetä sähköpostikutsuja.', 'Administrators manage users and roles. Ossi does not send email invitations.')}</p></div><span class="team-count">{team().filter((member) => Boolean(member.active)).length} {tx('aktiivista', 'active')}</span></div><form class="team-create" onSubmit={(event) => { event.preventDefault(); void addTeamMember(); }}><label>{tx('Nimi', 'Name')}<input required value={teamName()} onInput={(event) => setTeamName(event.currentTarget.value)} /></label><label>{tx('Työsähköposti', 'Work email')}<input required type="email" value={teamEmail()} onInput={(event) => setTeamEmail(event.currentTarget.value)} /></label><label>{tx('Rooli', 'Role')}<select value={teamRole()} onChange={(event) => setTeamRole(event.currentTarget.value)}><For each={teamRoles}>{(role) => <option value={role}>{roleLabel(role)}</option>}</For></select></label><label>{tx('Alkusalasana', 'Temporary password')}<input required type="password" minlength="12" autocomplete="new-password" value={teamPassword()} onInput={(event) => setTeamPassword(event.currentTarget.value)} /></label><button class="primary" disabled={saving()}>{tx('Lisää jäsen', 'Add member')}</button><small>{tx('Vähintään 12 merkkiä. Toimita alkusalasana käyttäjälle suojatusti.', 'At least 12 characters. Share the temporary password securely.')}</small></form><div class="team-list"><For each={team()}>{(member) => <article class="team-member"><div class="team-person"><strong>{member.display_name}</strong><small>{member.email || member.user_id}</small><small>{member.password_configured ? tx('Salasana määritetty', 'Password configured') : tx('Kirjautuminen odottaa salasanaa', 'Password setup pending')}</small></div><label>{tx('Rooli', 'Role')}<select disabled={saving()} value={member.role} onChange={(event) => void changeTeamRole(member, event.currentTarget.value)}><For each={teamRoles}>{(role) => <option value={role}>{roleLabel(role)}</option>}</For></select></label><button disabled={saving()} onClick={() => void toggleTeamMember(member)}>{member.active ? tx('Poista käytöstä', 'Deactivate') : tx('Aktivoi', 'Activate')}</button></article>}</For><Show when={!team().length}><p class="empty">{tx('Tiimiä ei ole vielä lisätty.', 'No team members have been added yet.')}</p></Show></div></section></Show>
<Show when={!loading() && (view() === "Prospektit" || view() === "Yritykset")}>
  <LeadFilters
    language={language()}
    stages={leadStages()}
    segments={leadSegments()}
    stage={leadStage()}
    segment={leadSegment()}
    sort={leadSort()}
    count={leadRows().length}
    onStage={(value) => setLeadStage(value)}
    onSegment={(value) => setLeadSegment(value)}
    onSort={(value) => setLeadSort(value)}
    stageLabel={label}
    onClear={() => {
      setLeadStage("");
      setLeadSegment("");
      setLeadSort("name-asc");
    }}
  />
</Show>
      <Show when={!loading() && view() === 'Intelligence'}>
  <Show when={canUseAssistant()} fallback={
    <p>{language() === 'fi' ? 'Ei käyttöoikeutta' : 'Access denied'}</p>
  }>
    <Intelligence
      language={language()}
      ask={askAssistant}
      openSource={(id) => {
        const customer = customers().find(c => c.id === id);
        customer && open(customer);
      }}
    />
  </Show>
</Show>
      <Show when={!loading() && !workPage() && view() !== 'Home' && view() !== 'Myyntiputki' && view() !== 'CRM' && view() !== 'Raportit' && view() !== 'Tiimi' && view() !== 'Intelligence'} fallback={<Show when={loading()}><p class="empty">{tx('Ladataan asiakkaita…', 'Loading customers…')}</p></Show>}>
        {view()==='Henkilöt' ? <div class="daily-work">
          <Show when={people().length} fallback={<p class="empty">{tx('Ei yhteyshenkilöitä.','No contacts found.')}</p>}>
            <For each={people()}>{({c,person})=><button class="daily-task" onClick={()=>open(c)}>
              <span><strong>{person.name}</strong><small>{[c.name,person.role].filter(Boolean).join(' · ')}</small></span>
              <span>{person.phone}<small>{person.email}</small></span>
            </button>}</For>
          </Show>
        </div> : view()==='Soitot' ? <div class="daily-work">
          <Show when={calls().length} fallback={<p class="empty">{tx('Ei kirjattuja puheluita.','No calls logged.')}</p>}>
            <For each={calls()}>{({c,a})=><button class="daily-task" onClick={()=>open(c)}>
              <span><strong>{c.name}</strong><small>{label(a.summary)}</small></span><time>{callTime(a.created_at)}</time>
            </button>}</For>
          </Show>
        </div> : view() === 'Prospektit' || view() === 'Yritykset' ? (
          leadRows().length ? <div class="lead-table" role="table" aria-label={tx('Prospektit ja yritykset', 'Prospects and companies')}>
            <div class="lead-head" role="row"><span role="columnheader">{tx('Yritys', 'Company')}</span><span role="columnheader">{tx('Alue', 'Region')}</span><span role="columnheader">{tx('Segmentti', 'Segment')}</span><span role="columnheader">{tx('Yhteyshenkilö', 'Contact')}</span><span role="columnheader">{tx('Omistaja', 'Owner')}</span><span role="columnheader">{tx('Vaihe', 'Stage')}</span><span role="columnheader">{tx('Seuraava tehtävä', 'Next task')}</span><span role="columnheader">{tx('Lähde', 'Source')}</span></div>
            <For each={leadRows()}>{(customer) => <div class="lead-row" role="row" onClick={(e) => { if (!(e.target instanceof Element && ['button', 'a', 'input', 'select', 'textarea', '[role="button"]', '[contenteditable]'].some(t => e.target.closest(t)))) { open(customer); } }}>
              <div class="lead-cell lead-company-cell" role="cell" data-label={tx('Yritys', 'Company')}><button class="lead-company" onClick={() => open(customer)}><strong>{customer.name}</strong><small>{customer.domain || tx('Verkkotunnus puuttuu', 'No website')}</small><small>{scoreText(customer)}</small></button></div>
              <div class="lead-cell" role="cell" data-label={tx('Alue', 'Region')}>{customer.area || '—'}</div>
              <div class="lead-cell" role="cell" data-label={tx('Segmentti', 'Segment')}><span class="segment-badge">{customer.segment || '—'}</span></div>
              <div class="lead-cell" role="cell" data-label={tx('Yhteyshenkilö', 'Contact')}><strong>{customer.contact || '—'}</strong><small>{customer.role || ''}</small></div>
              <div class="lead-cell" role="cell" data-label={tx('Omistaja', 'Owner')}>{customer.owner || <button class="claim-button" disabled={saving() || !currentUser()} onClick={() => void claimLead(customer)}>＋ {tx('Ota liidi', 'Claim lead')}</button>}</div>
              <div class="lead-cell" role="cell" data-label={tx('Vaihe', 'Stage')}><span class="stage-badge">{label(customer.stage || 'Varaamaton')}</span></div>
              <div class="lead-cell" role="cell" data-label={tx('Seuraava tehtävä', 'Next task')}><strong>{customer.task || '—'}</strong><small>{customer.due_date || tx('Ei määräpäivää', 'No due date')}</small></div>
              <div class="lead-cell" role="cell" data-label={tx('Lähde', 'Source')}>{customer.source || '—'}</div>
            </div>}</For>
          </div> : <p class="empty">{tx('Ei yrityksiä tässä näkymässä.', 'No companies in this view.')}</p>
        ) : visible().length ? (
          <div class="list">
            <Show when={view() === 'Seurannat'} fallback={<>
              <div class="head-row"><span>{tx('Yritys', 'Company')}</span><span>{view() === 'Pilotit' ? tx('Pilotin tila', 'Pilot status') : tx('Yhteyshenkilö', 'Contact')}</span><span>{view() === 'Pilotit' ? tx('Asiakasdata', 'Customer data') : tx('Ostosignaali', 'Buying signal')}</span><span>{tx('Vaihe', 'Stage')}</span><span>{view() === 'Pilotit' ? tx('Pilotin aikataulu', 'Pilot timeline') : tx('Seuraava tehtävä', 'Next task')}</span></div>
              <For each={visible()}>{(customer) => <button class="row" onClick={() => open(customer)}><span><strong>{customer.name}</strong><small>{customer.domain || customer.area || tx('Ei verkkotunnusta', 'No website')}</small><small>{scoreText(customer)}</small></span><span>{view() === 'Pilotit' ? label(customer.pilot_status || 'Ei pilottia') : (customer.contact || '—')}<small>{view() === 'Pilotit' ? label(customer.pilot_data_status) : customer.role}</small></span><span>{view() === 'Pilotit' ? label(customer.pilot_data_status || 'Ei pyydetty') : (customer.buying_signal || '—')}</span><span><em>{label(customer.stage || 'Varaamaton')}</em></span><span>{view() === 'Pilotit' ? (customer.pilot_start_date || tx('Aloitus avoin', 'Start date open')) : (customer.task || '—')}<small>{view() === 'Pilotit' ? (customer.pilot_end_date || customer.pilot_notes || tx('Päättyminen avoin', 'End date open')) : customer.due_date}</small></span></button>}</For>
            </>}>
              <div class="head-row"><span>{tx('Yritys', 'Company')}</span><span>{tx('Seurantatehtävä', 'Follow-up task')}</span><span>{tx('Määräpäivä', 'Due date')}</span><span>{tx('Omistaja', 'Owner')}</span></div>
              <For each={tasks()}>{({customer,task})=><button class="row task-row" onClick={()=>openTask(customer,task.id)}><span><strong>{customer.name}</strong><small>{customer.domain}</small></span><span>{task.title}</span><span>{task.due_date}{overdue(task.due_date) && <small class="overdue">{tx('Myöhässä', 'Overdue')}</small>}</span><span>{task.owner || customer.owner || '—'}</span></button>}</For>
            </Show>
          </div>
        ) : <p class="empty">{tx('Ei yrityksiä tässä näkymässä.', 'No companies in this view.')}</p>}
      </Show>

    </main>
    <Show when={selected()}>{(customer) => <div class="overlay"><button class="scrim" aria-label={tx('Sulje asiakastiedot', 'Close company details')} onClick={closeCompany}></button><aside class="drawer" tabIndex={-1} ref={el=>queueMicrotask(()=>el.focus())} onKeyDown={e=>{if(e.key==='Escape')closeCompany()}} aria-label={tx('Asiakastiedot', 'Company details')}><div class="drawer-head"><div><div class="breadcrumb">{tx('YRITYS', 'COMPANY')}</div><h2>{customer().name}</h2><small>{customer().domain}</small></div><button class="close" aria-label={tx('Sulje', 'Close')} onClick={closeCompany}>×</button></div>
      <section><h3>{tx('Yhteyshenkilöt', 'Contacts')}</h3><For each={customer().contacts ?? []}>{(contact) => <div class="followup"><span><strong>{contact.name}{contact.is_primary ? ` · ${tx('Pääyhteyshenkilö', 'Primary contact')}` : ''}</strong><small>{contact.role || tx('Rooli puuttuu', 'No role listed')}</small><small>{contact.email} {contact.phone}</small></span></div>}</For><Show when={!customer().contacts?.length}><strong>{customer().contact || tx('Ei yhteyshenkilöä', 'No contact')}</strong><p>{customer().role}</p><a href={`tel:${customer().phone}`}>{customer().phone}</a><a href={`mailto:${customer().email}`}>{customer().email}</a></Show><div class="followup-form"><input aria-label={tx('Yhteyshenkilön nimi', 'Contact name')} placeholder={tx('Nimi', 'Name')} value={contactName()} onInput={(event) => setContactName(event.currentTarget.value)} /><input aria-label={tx('Yhteyshenkilön rooli', 'Contact role')} placeholder={tx('Rooli', 'Role')} value={contactRole()} onInput={(event) => setContactRole(event.currentTarget.value)} /><input aria-label={tx('Yhteyshenkilön sähköposti', 'Contact email')} type="email" placeholder={tx('Sähköposti', 'Email')} value={contactEmail()} onInput={(event) => setContactEmail(event.currentTarget.value)} /><input aria-label={tx('Yhteyshenkilön puhelin', 'Contact phone')} type="tel" placeholder={tx('Puhelin', 'Phone')} value={contactPhone()} onInput={(event) => setContactPhone(event.currentTarget.value)} /><button class="primary" disabled={saving() || !contactName().trim()} onClick={() => void addContact()}>{tx('Lisää yhteyshenkilö', 'Add contact')}</button></div></section>
      <section><h3>{tx('Asiakkuuden tilanne', 'Account overview')}</h3><div class="facts"><div>{tx('Omistaja', 'Owner')}<strong>{customer().owner || tx('Ei omistajaa', 'No owner')}</strong></div><div>ICP · {tx('Luokitus','Classification')}<strong>{customer().icp_status || tx('Ei arvioitu', 'Not assessed')}</strong></div><div>{tx('Vaihe', 'Stage')}<strong>{label(customer().stage)}</strong></div><div>{tx('Pilotti', 'Pilot')}<strong>{label(customer().pilot_status || 'Ei pilottia')}</strong></div><div>{tx('Segmentti', 'Segment')}<strong>{customer().segment || '—'}</strong></div><div>{tx('Liikevaihto', 'Revenue')}<strong>{customer().revenue || '—'}</strong></div></div><p>{tx('Käytössä oleva ohjelmisto', 'Software in use')} · {customer().software_used || tx('Ei kirjattu', 'Not recorded')}</p><p>{tx('Kipupisteet', 'Pain points')} · {customer().pain_points || tx('Ei kirjattu', 'Not recorded')}</p><Show when={customer().call_prompt}><div class="call-prompt"><h4>{tx('Soittosyy', 'Call preparation')}</h4><p>{customer().call_prompt}</p></div></Show></section>
      <Show keyed when={customer()}>{c=><Icp company={c} tx={tx} role={currentRole()} weights={rubric()!.weights} defaults={rubric()!.defaults} reload={reload} dirty={v=>dirty=v}/>}</Show>
      <section><h3>{tx('Myyntimahdollisuus', 'Opportunity')}</h3><div class="followup-form"><label>{tx('Vaihe', 'Stage')}<select value={pipelineStage()} onChange={(event) => setPipelineStage(event.currentTarget.value)}><For each={[...pipelineStages, 'Asiakas', 'Ei kiinnostunut']}>{(stage) => <option value={stage}>{label(stage)}</option>}</For></select></label><label>{tx('Arvo (€)', 'Value (€)')}<input type="number" min="0" step="0.01" value={opportunityValue()} onInput={(event) => setOpportunityValue(event.currentTarget.value)} /></label><label>{tx('Odotettu sulkeutumispäivä', 'Expected close date')}<input type="date" value={expectedClose()} onInput={(event) => setExpectedClose(event.currentTarget.value)} /></label><Show when={pipelineStage() === 'Ei kiinnostunut'}><label>{tx('Häviön syy', 'Lost reason')}<input value={lostReason()} onInput={(event) => setLostReason(event.currentTarget.value)} /></label></Show><button class="primary" disabled={saving()} onClick={() => void saveOpportunity()}>{tx('Tallenna myyntimahdollisuus', 'Save opportunity')}</button></div></section>
      <section><h3>{tx('Pilotin seuranta', 'Pilot tracking')}</h3><div class="followup-form"><label>{tx('Pilotin eteneminen', 'Pilot progress')}<select value={pilotStatus()} onChange={(event) => setPilotStatus(event.currentTarget.value)}><For each={['Ei pilottia', 'Ehdotus', 'Hyväksytty', 'Data vastaanotettu', 'Käynnissä', 'Valmis', 'Muunnettu jatkuvaksi', 'Ei jatkoon']}>{(status) => <option value={status}>{label(status)}</option>}</For></select></label><label>{tx('Pilotin sopimus', 'Pilot agreement')}<select value={pilotAgreementStatus()} onChange={(event) => setPilotAgreementStatus(event.currentTarget.value)}><For each={['Ei ehdotettu', 'Ehdotus', 'Lähetetty', 'Allekirjoitettu', 'Ei hyväksytty']}>{(status) => <option value={status}>{label(status)}</option>}</For></select></label><label>{tx('Asiakasdatan tila', 'Customer data status')}<select value={pilotDataStatus()} onChange={(event) => setPilotDataStatus(event.currentTarget.value)}><For each={['Ei pyydetty', 'Odottaa', 'Vastaanotettu', 'Tarkistettu']}>{(status) => <option value={status}>{label(status)}</option>}</For></select></label><label>{tx('Aloituspäivä', 'Start date')}<input type="date" value={pilotStartDate()} onInput={(event) => setPilotStartDate(event.currentTarget.value)} /></label><label>{tx('Päättymispäivä', 'End date')}<input type="date" value={pilotEndDate()} onInput={(event) => setPilotEndDate(event.currentTarget.value)} /></label><label>{tx('Vastuut', 'Responsibilities')}<textarea aria-label={tx('Pilotin vastuut', 'Pilot responsibilities')} placeholder={tx('Asiakas ja Panmentis', 'Customer and Panmentis')} value={pilotResponsibilities()} onInput={(event) => setPilotResponsibilities(event.currentTarget.value)} /></label><label>{tx('Tulokset', 'Results')}<textarea aria-label={tx('Pilotin tulokset', 'Pilot results')} placeholder={tx('Mitatut tulokset ja näyttö', 'Measured outcomes and evidence')} value={pilotResults()} onInput={(event) => setPilotResults(event.currentTarget.value)} /></label><label>{tx('Asiakaspalaute', 'Customer feedback')}<textarea aria-label={tx('Pilotin asiakaspalaute', 'Pilot feedback')} placeholder={tx('Palaute ja avoimet huolenaiheet', 'Feedback and open concerns')} value={pilotFeedback()} onInput={(event) => setPilotFeedback(event.currentTarget.value)} /></label><label>{tx('Päätös', 'Decision')}<select value={pilotConversionDecision()} onChange={(event) => setPilotConversionDecision(event.currentTarget.value)}><For each={['Avoin', 'Muunna asiakkaaksi', 'Jatka pilottia', 'Sulje']}>{(decision) => <option value={decision}>{label(decision)}</option>}</For></select></label><textarea aria-label={tx('Pilotin lisämuistiinpanot', 'Additional pilot notes')} placeholder={tx('Muut riskit ja taustatiedot', 'Other risks and context')} value={pilotNotes()} onInput={(event) => setPilotNotes(event.currentTarget.value)} /><button class="primary" disabled={saving()} onClick={() => void savePilot()}>{tx('Tallenna pilotin tiedot', 'Save pilot details')}</button></div></section>
      <section><h3>{tx('Ostosignaali', 'Buying signal')}</h3><textarea aria-label={tx('Ostosignaali', 'Buying signal')} placeholder={tx('Kirjaa havaittu ostosignaali', 'Record an observed buying signal')} value={buyingSignal()} onInput={(event) => setBuyingSignal(event.currentTarget.value)} /><button class="primary" disabled={saving() || buyingSignal() === (customer().buying_signal ?? '')} onClick={() => void saveBuyingSignal()}>{tx('Tallenna ostosignaali', 'Save buying signal')}</button></section>
      <section><h3>{tx('Kirjaa puhelu', 'Log a call')}</h3><div class="outcomes"><For each={['Vastasi', 'Ei vastausta', 'Palaa myöhemmin', 'Ei kiinnostunut']}>{(outcome) => <button disabled={saving()} onClick={() => void logCall(outcome)}>{label(outcome)}</button>}</For></div></section>
      <section><h3>{tx('Muistiinpanot', 'Notes')}</h3><textarea aria-label={tx('Asiakasmuistiinpanot', 'Company notes')} value={notes()} onInput={(event) => setNotes(event.currentTarget.value)} /><button class="primary" disabled={saving()} onClick={() => void saveNotes()}>{tx('Tallenna', 'Save')}</button></section>
      <section><h3>{tx('Seurannat', 'Follow-ups')}</h3><div class="followup-form"><input aria-label={tx('Seurantatehtävän kuvaus', 'Follow-up task description')} placeholder={tx('Seuraava toimenpide', 'Next action')} value={taskTitle()} onInput={(event) => setTaskTitle(event.currentTarget.value)} /><input aria-label={tx('Seurantatehtävän määräpäivä', 'Follow-up due date')} type="date" value={taskDate()} onInput={(event) => setTaskDate(event.currentTarget.value)} /><button class="primary" disabled={saving() || !taskTitle().trim()} onClick={() => void addFollowUp()}>{tx('Lisää seuranta', 'Add follow-up')}</button></div><For each={(customer().tasks ?? []).filter(task=>task.status==='Avoin')}>{(task) => <details class="icp" id={'task-'+task.id}>
        <summary>{task.title} · {task.due_date} · {task.owner || tx('Ei omistajaa','No owner')}</summary>
        <form class="followup-form" onSubmit={async e=>{
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          setSaving(true);
          try {
            await reviseFollowUp(customer().id,task.id,String(form.get('due')),String(form.get('owner')));
            await reload();
          } catch {setError(tx('Seurannan päivitys epäonnistui','Could not update follow-up'));}
          finally {setSaving(false);}
        }}>
          <label>{tx('Omistaja','Owner')}<input required name="owner" value={task.owner||currentUser()} /></label>
          <label>{tx('Määräpäivä','Due date')}<input required type="date" name="due" value={task.due_date}/></label>
          <button disabled={saving()}>{tx('Tallenna seuranta','Save follow-up')}</button>
          <button type="button" disabled={saving()} onClick={()=>void finishFollowUp(task.id)}>{tx('Valmis','Complete')}</button>
        </form></details>}</For></section>
      <section><h3>{tx('Historia', 'History')}</h3><For each={customer().activities ?? []}>{(activity) => <p class="activity">{label(activity.summary)} <small>{activity.type==='call'?tx('Puhelu','Call'):activity.type} · {callTime(activity.created_at)}</small></p>}</For></section></aside></div>}</Show>
    <Show when={passwordDialog()}><div class="overlay"><button class="scrim" aria-label={tx('Sulje salasanan vaihto', 'Close password change')} onClick={() => setPasswordDialog(false)}></button><section class="drawer password-drawer" role="dialog" aria-modal="true" aria-labelledby="password-title"><div class="drawer-head"><div><div class="breadcrumb">{tx('KÄYTTÄJÄTILI', 'ACCOUNT')}</div><h2 id="password-title">{tx('Vaihda salasana', 'Change password')}</h2></div><button class="close" aria-label={tx('Sulje', 'Close')} onClick={() => setPasswordDialog(false)}>×</button></div><form class="followup-form" onSubmit={(event) => void changePassword(event)}><label>{tx('Nykyinen salasana', 'Current password')}<input type="password" autocomplete="current-password" required value={currentPassword()} onInput={(event) => setCurrentPassword(event.currentTarget.value)} /></label><label>{tx('Uusi salasana', 'New password')}<input type="password" autocomplete="new-password" minlength="12" required value={newPassword()} onInput={(event) => setNewPassword(event.currentTarget.value)} /></label><label>{tx('Vahvista uusi salasana', 'Confirm new password')}<input type="password" autocomplete="new-password" minlength="12" required value={confirmPassword()} onInput={(event) => setConfirmPassword(event.currentTarget.value)} /></label><p>{tx('Salasanan pitää sisältää vähintään 12 merkkiä. Vaihdon jälkeen kirjaudut ulos tästä näkymästä.', 'Use at least 12 characters. You will be signed out after changing your password.')}</p><Show when={error()}><div class="error" role="alert">{error()}</div></Show><button class="primary" disabled={saving()}>{tx('Vaihda salasana', 'Change password')}</button></form></section></div></Show>
  </div></Show>;
}
