import { ViewShell } from '@app/components/view-shell';
import { useNavigate } from '@app/lib/split-router';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { For, Show, createEffect, createMemo, createSignal, onMount } from 'solid-js';
import { configureOssiIdentity, ossiCrmAdapter, type Lead, type OssiConfiguration } from '../ossi-sales/adapter';

type WorkspaceTab = 'Yritykset' | 'Henkilöt' | 'Tehtävät' | 'Muistiinpanot' | 'Puhelut';

const demoLeads: Lead[] = [
  { id: 'ossi-1', name: 'Rakennusliike Kallio Oy', domain: 'kalliorakennus.fi', area: 'Helsinki', segment: 'Rakentaminen', contact: 'Mikko Kallio', role: 'Toimitusjohtaja', phone: '+358 40 123 4567', email: 'mikko@kalliorakennus.fi', source: 'Suositus', stage: 'Työstettävä', owner: 'Teodor', task: 'Soita ja kartoita nykyinen raportointi', due_date: '2026-12-22', notes: 'Kasvu kolmella uudella työmaalla.', activities: [{ type: 'call', summary: 'Ensimmäinen yhteydenotto sovittu', created_at: Date.now() / 1000 - 86400 }] },
  { id: 'ossi-2', name: 'Nordic Facility Partners', domain: 'nordicfacility.fi', area: 'Espoo', segment: 'Kiinteistöt', contact: 'Laura Niemi', role: 'Kehitysjohtaja', phone: '+358 50 765 4321', email: 'laura@nordicfacility.fi', source: 'LinkedIn', stage: 'Vastasi', owner: '', task: 'Lähetä jatkokysymykset', due_date: '2026-12-23', notes: '', activities: [] },
  { id: 'ossi-3', name: 'Tampereen Talotekniikka Oy', domain: 'tampereentalotekniikka.fi', area: 'Tampere', segment: 'Talotekniikka', contact: 'Antti Laakso', role: 'Myyntijohtaja', phone: '+358 44 222 8899', email: 'antti@ttt.fi', source: 'Panmentis ICP', stage: 'Palaa myöhemmin', owner: 'Teodor', task: 'Palaa asiaan tammikuussa', due_date: '2027-01-08', notes: '', activities: [] },
];

export const OssiCustomersRouteView = withAuth(() => {
  usePageViewTracking('ossi-customers');
  const navigate = useNavigate();
  const macroUserId = useUserId();
  const macroTeam = useCurrentTeamQuery();
  const [leads, setLeads] = createSignal<Lead[]>([]);
  const [configuration, setConfiguration] = createSignal<OssiConfiguration>();
  const [tab, setTab] = createSignal<WorkspaceTab>('Yritykset');
  const [search, setSearch] = createSignal('');
  const [selectedId, setSelectedId] = createSignal<string>();
  const [loading, setLoading] = createSignal(true);
  const [error, setError] = createSignal('');
  const [newCompany, setNewCompany] = createSignal(false);
  const [companyName, setCompanyName] = createSignal('');
  const [editing, setEditing] = createSignal(false);
  const [draft, setDraft] = createSignal<Partial<Lead>>({});
  const selected = createMemo(() => leads().find((lead) => lead.id === selectedId()));
  const filtered = createMemo(() => {
    const needle = search().toLowerCase();
    return leads().filter((lead) => !needle || [lead.name, lead.domain, lead.contact, lead.segment, lead.area].some((value) => value.toLowerCase().includes(needle)));
  });

  createEffect(() => {
    const userId = macroUserId();
    const team = macroTeam.isSuccess ? macroTeam.data : undefined;
    const member = team?.members.find((candidate) => candidate.user_id === userId);
    const teamRole = String(member?.role ?? '').toLowerCase();
    if (userId) configureOssiIdentity({ userId, ...(team?.team.id ? { organizationId: team.team.id } : {}), role: teamRole === 'admin' || teamRole === 'owner' ? 'admin' : 'sales' });
  });

  const load = async () => {
    setLoading(true);
    try {
      const result = (await ossiCrmAdapter.listLeads()).leads;
      setLeads(result.length > 0 || import.meta.env.VITE_OSSI_DEMO_MODE !== 'true' ? result : demoLeads);
      setError('');
    } catch (cause) {
      if (import.meta.env.VITE_OSSI_DEMO_MODE === 'true') setLeads(demoLeads);
      else setError(cause instanceof Error ? cause.message : 'Asiakkaita ei voitu ladata');
    } finally { setLoading(false); }
  };

  onMount(async () => {
    await load();
    try { setConfiguration(await ossiCrmAdapter.getConfiguration()); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Ossi-kenttiä ei voitu ladata'); }
  });

  const addCompany = async () => {
    const name = companyName().trim();
    if (!name) return;
    try { await ossiCrmAdapter.createLead({ name }); setCompanyName(''); setNewCompany(false); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Yritystä ei voitu luoda'); }
  };
  const openLead = (lead: Lead) => { setSelectedId(lead.id); setEditing(false); };
  const beginEdit = () => { const lead = selected(); if (!lead || !configuration()) return; setDraft({ ...lead }); setEditing(true); };
  const setDraftField = (field: keyof Lead, value: string) => setDraft((current) => ({ ...current, [field]: value }));
  const saveEdit = async () => {
    const lead = selected();
    if (!lead) return;
    try {
      await ossiCrmAdapter.updateLead(lead.id, draft());
      setLeads((items) => items.map((item) => item.id === lead.id ? { ...item, ...draft() } : item));
      setEditing(false);
      setError('');
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Asiakasta ei voitu päivittää'); }
  };

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div><p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Panmentis / Ossi</p><h1 class="text-lg font-semibold tracking-tight">CRM / Asiakkaat</h1></div>
          <div class="ml-auto flex flex-wrap items-center justify-end gap-2"><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi')}>Ossi</button><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi/sales')}>Myyntijono</button><span class="rounded-full border border-edge-muted px-3 py-1 text-xs text-ink-muted">{leads().length} yritystä</span><button class="rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover" onClick={() => setNewCompany(true)}>＋ Uusi yritys</button></div>
        </ViewShell.TopBar>
        <div class="flex flex-col gap-3 border-edge-muted border-b px-4 py-3 md:flex-row md:items-center md:px-6"><input aria-label="Hae asiakkaita" value={search()} onInput={(event) => setSearch(event.currentTarget.value)} placeholder="Hae yrityksiä, henkilöitä tai segmenttejä" class="h-9 min-w-0 flex-1 rounded-md border border-edge-muted bg-panel px-3 text-sm text-ink outline-none focus:border-edge-focus md:max-w-md" /><div class="flex gap-1 overflow-x-auto">{(['Yritykset', 'Henkilöt', 'Tehtävät', 'Muistiinpanot', 'Puhelut'] as WorkspaceTab[]).map((item) => <button class={`whitespace-nowrap rounded-full px-3 py-1.5 text-sm ${tab() === item ? 'bg-button-secondary-bg text-ink shadow-button' : 'text-ink-muted hover:bg-hover'}`} onClick={() => setTab(item)}>{item}</button>)}</div></div>
        <Show when={newCompany()}><div class="border-edge-muted border-b bg-panel px-4 py-3 md:px-6"><div class="mx-auto flex max-w-6xl gap-2"><input autofocus aria-label="Yrityksen nimi" value={companyName()} onInput={(event) => setCompanyName(event.currentTarget.value)} onKeyDown={(event) => event.key === 'Enter' && void addCompany()} placeholder="Yrityksen nimi" class="h-9 min-w-0 flex-1 rounded-md border border-edge-muted bg-page px-3 text-sm outline-none focus:border-edge-focus" /><button class="rounded-md bg-button-primary-bg px-4 text-sm text-button-primary-ink" onClick={addCompany}>Luo</button><button class="rounded-md px-3 text-sm text-ink-muted hover:bg-hover" onClick={() => setNewCompany(false)}>Peruuta</button></div></div></Show>
        <Show when={error()}><div class="mx-4 mt-3 rounded-md border border-failure/20 bg-failure-bg px-3 py-2 text-sm text-failure-ink">{error()}</div></Show>
        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6"><Show when={!loading()} fallback={<div class="p-8 text-center text-sm text-ink-muted">Ladataan asiakkaita…</div>}><div class="mx-auto w-full max-w-6xl overflow-hidden rounded-lg border border-edge-muted bg-panel"><Show when={tab() === 'Yritykset'} fallback={<WorkspaceList tab={tab()} leads={filtered()} onSelect={setSelectedId} />}><div class="hidden min-w-[900px] grid-cols-[1.5fr_1fr_1.2fr_1fr_1fr_1.4fr] border-edge-muted border-b px-4 py-2 text-[11px] font-medium uppercase tracking-wide text-ink-muted md:grid"><span>Yritys</span><span>Alue</span><span>Segmentti</span><span>Yhteyshenkilö</span><span>Vaihe</span><span>Seuraava tehtävä</span></div><div class="divide-y divide-edge-muted"><For each={filtered()}>{(lead) => <button class="block w-full p-4 text-left transition-colors hover:bg-hover md:grid md:min-w-[900px] md:grid-cols-[1.5fr_1fr_1.2fr_1fr_1fr_1.4fr] md:items-center md:px-4 md:py-3" onClick={() => openLead(lead)}><div><div class="text-sm font-medium">{lead.name}</div><div class="text-xs text-ink-muted">{lead.domain || 'Ei verkkotunnusta'}</div></div><div class="mt-2 text-sm text-ink-muted md:mt-0">{lead.area || '—'}</div><div class="mt-2 text-sm text-ink-muted md:mt-0">{lead.segment || '—'}</div><div class="mt-3 md:mt-0"><div class="text-sm">{lead.contact || '—'}</div><div class="text-xs text-ink-muted">{lead.role}</div></div><div class="mt-3 text-xs md:mt-0"><span class="rounded-full border border-edge-muted px-2 py-1 text-ink-muted">{lead.stage}</span></div><div class="mt-3 text-sm md:mt-0"><div>{lead.task || '—'}</div><div class="text-xs text-ink-muted">{lead.due_date || 'Ei päivää'}</div></div></button>}</For></div></Show><Show when={!loading() && filtered().length === 0}><div class="p-10 text-center text-sm text-ink-muted">Ei asiakkaita tällä haulla.</div></Show></div></Show></ViewShell.Content>
        <Show when={selected()}>{(lead) => <><button aria-label="Sulje asiakas" class="fixed inset-0 z-30 bg-black/40" onClick={() => { setSelectedId(undefined); setEditing(false); }} /><aside class="fixed inset-y-0 right-0 z-40 w-full max-w-lg overflow-y-auto border-edge-muted border-l bg-panel shadow-2xl"><div class="flex items-start justify-between border-edge-muted border-b p-5"><div><div class="text-xs uppercase tracking-wider text-ink-muted">{lead().segment || 'Asiakas'}</div><h2 class="mt-1 text-xl font-semibold">{lead().name}</h2><p class="text-sm text-ink-muted">{lead().domain}</p></div><div class="flex items-center gap-2"><Show when={!editing() && configuration()}><button class="rounded-md border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={beginEdit}>Muokkaa</button></Show><button aria-label="Sulje" class="rounded-md px-2 py-1 text-2xl text-ink-muted hover:bg-hover" onClick={() => { setSelectedId(undefined); setEditing(false); }}>×</button></div></div><Show when={editing() && configuration()}>{(model) => <CustomerEditor configuration={model()} draft={draft()} onChange={setDraftField} onCancel={() => setEditing(false)} onSave={saveEdit} />}</Show><div class="space-y-5 p-5"><div><div class="text-lg font-medium">{lead().contact || 'Yhteyshenkilö puuttuu'}</div><div class="text-sm text-ink-muted">{lead().role} · {lead().area}</div><div class="mt-2 space-y-1 text-sm"><a class="block text-blue-300 hover:underline" href={`mailto:${lead().email}`}>{lead().email || 'Ei sähköpostia'}</a><a class="block text-blue-300 hover:underline" href={`tel:${lead().phone}`}>{lead().phone || 'Ei puhelinnumeroa'}</a><Show when={lead().source_url}><a class="block truncate text-blue-300 hover:underline" href={lead().source_url} target="_blank" rel="noreferrer">{lead().source_url}</a></Show></div><div class="mt-3 flex flex-wrap gap-2 text-xs text-ink-muted"><span class="rounded-full border border-edge-muted px-2 py-1">Prioriteetti: {lead().priority || 'Normaali'}</span><span class="rounded-full border border-edge-muted px-2 py-1">Lähde: {lead().source || '—'}</span></div></div><div class="rounded-md border border-edge-muted bg-page p-3 text-sm"><div class="text-xs uppercase tracking-wide text-ink-muted">Seuraava tehtävä</div><div class="mt-1">{lead().task || 'Ei tehtävää'}</div><div class="mt-1 text-xs text-ink-muted">{lead().due_date || 'Ei määräpäivää'}</div></div><div><div class="mb-2 text-xs uppercase tracking-wide text-ink-muted">Kipupisteet</div><p class="whitespace-pre-wrap text-sm text-ink-muted">{lead().pain_points || 'Ei kirjattuja kipupisteitä'}</p></div><div><div class="mb-2 text-xs uppercase tracking-wide text-ink-muted">Muistiinpanot</div><p class="whitespace-pre-wrap text-sm text-ink-muted">{lead().notes || 'Ei muistiinpanoja'}</p></div><div><div class="mb-2 text-xs uppercase tracking-wide text-ink-muted">Historia</div><For each={lead().activities ?? []}>{(activity) => <div class="border-edge-muted border-b py-2 text-sm"><div>{activity.summary}</div><div class="text-xs text-ink-muted">{activity.type}</div></div>}</For></div></div></aside></>}</Show>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});

function CustomerEditor(props: { configuration: OssiConfiguration; draft: Partial<Lead>; onChange: (field: keyof Lead, value: string) => void; onCancel: () => void; onSave: () => void }) {
  return <div class="space-y-3 border-edge-muted border-b bg-page p-5"><div class="text-xs font-medium uppercase tracking-wide text-ink-muted">Aktiivisen Ossi-kontraktin kentät</div><div class="grid gap-3 sm:grid-cols-2"><For each={props.configuration.fields}>{(field) => { const key = field.key as keyof Lead; const value = String(props.draft[key] ?? ''); const multiline = field.key === 'pain_points' || field.key === 'notes'; return <label class={`text-xs text-ink-muted ${multiline ? 'sm:col-span-2' : ''}`}>{field.label}{field.type === 'select' && field.options ? <select required={field.required} value={value} onChange={(event) => props.onChange(key, event.currentTarget.value)} class="mt-1 h-9 w-full rounded-md border border-edge-muted bg-panel px-2 text-sm text-ink outline-none focus:border-edge-focus"><option value="">Valitse…</option><For each={field.options}>{(option) => <option value={option}>{option}</option>}</For></select> : multiline ? <textarea required={field.required} value={value} onInput={(event) => props.onChange(key, event.currentTarget.value)} class="mt-1 min-h-20 w-full rounded-md border border-edge-muted bg-panel p-2 text-sm text-ink outline-none focus:border-edge-focus" /> : <input required={field.required} type={field.type === 'date' ? 'date' : field.type === 'url' ? 'url' : field.key === 'email' ? 'email' : field.key === 'phone' ? 'tel' : 'text'} value={value} onInput={(event) => props.onChange(key, event.currentTarget.value)} class="mt-1 h-9 w-full rounded-md border border-edge-muted bg-panel px-2 text-sm text-ink outline-none focus:border-edge-focus" />}</label>; }}</For></div><div class="flex justify-end gap-2"><button class="rounded-md px-3 py-2 text-sm text-ink-muted hover:bg-hover" onClick={props.onCancel}>Peruuta</button><button class="rounded-md bg-button-primary-bg px-4 py-2 text-sm text-button-primary-ink" onClick={props.onSave}>Tallenna</button></div></div>;
}

function WorkspaceList(props: { tab: WorkspaceTab; leads: Lead[]; onSelect: (id: string) => void }) {
  const rows = () => props.leads.flatMap((lead) => {
    if (props.tab === 'Henkilöt') return lead.contact ? [{ id: lead.id, title: lead.contact, subtitle: `${lead.role || 'Yhteyshenkilö'} · ${lead.name}` }] : [];
    if (props.tab === 'Tehtävät') return lead.task ? [{ id: lead.id, title: lead.task, subtitle: `${lead.name} · ${lead.due_date || 'Ei päivää'}` }] : [];
    if (props.tab === 'Muistiinpanot') return lead.notes ? [{ id: lead.id, title: lead.name, subtitle: lead.notes }] : [];
    return (lead.activities ?? []).filter((activity) => activity.type === 'call').map((activity) => ({ id: lead.id, title: lead.name, subtitle: activity.summary }));
  });
  return <div class="divide-y divide-edge-muted"><For each={rows()}>{(row) => <button class="block w-full p-4 text-left hover:bg-hover" onClick={() => props.onSelect(row.id)}><div class="text-sm font-medium">{row.title}</div><div class="mt-1 text-sm text-ink-muted">{row.subtitle}</div></button>}</For><Show when={rows().length === 0}><div class="p-10 text-center text-sm text-ink-muted">Ei sisältöä tässä näkymässä.</div></Show></div>;
}
