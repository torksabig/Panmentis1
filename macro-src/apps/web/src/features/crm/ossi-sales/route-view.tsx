import { For, Show, createEffect, createMemo, createSignal, onMount } from 'solid-js';
import { ViewShell } from '@app/components/view-shell';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { createSearchParams } from '@app/lib/split-router';
import { getDisplayName, tryMacroId } from '@core/user';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { OSSI_SALES_STAGES } from '../ossi-config';
import { configureOssiIdentity, type EmailDraft, type ImportIssue, type ImportPreview, type IntegrationStatus, type Lead, type OssiConfiguration, type Stage, ossiCrmAdapter } from './adapter';
import { ossiSalesSearch } from './route-search';

const demoLeads: Lead[] = [
  { id: 'ossi-1', name: 'Rakennusliike Kallio Oy', domain: 'kalliorakennus.fi', area: 'Helsinki', country: 'Suomi', segment: 'Rakentaminen', contact: 'Mikko Kallio', role: 'Toimitusjohtaja', phone: '+358 40 123 4567', email: 'mikko@kalliorakennus.fi', source: 'Suositus', stage: 'Työstettävä', owner: 'Teodor', task: 'Soita ja kartoita nykyinen raportointi', due_date: '2026-12-22', notes: 'Kasvu kolmella uudella työmaalla.', activities: [{ type: 'call', summary: 'Ensimmäinen yhteydenotto sovittu', created_at: Date.now() - 86400000 }] },
  { id: 'ossi-2', name: 'Nordic Facility Partners', domain: 'nordicfacility.fi', area: 'Espoo', country: 'Suomi', segment: 'Kiinteistöt', contact: 'Laura Niemi', role: 'Kehitysjohtaja', phone: '+358 50 765 4321', email: 'laura@nordicfacility.fi', source: 'LinkedIn', stage: 'Vastasi', owner: '', task: 'Lähetä jatkokysymykset', due_date: '2026-12-23', notes: '', activities: [] },
  { id: 'ossi-3', name: 'Tampereen Talotekniikka Oy', domain: 'tampereentalotekniikka.fi', area: 'Tampere', country: 'Suomi', segment: 'Talotekniikka', contact: 'Antti Laakso', role: 'Myyntijohtaja', phone: '+358 44 222 8899', email: 'antti@ttt.fi', source: 'Panmentis ICP', stage: 'Palaa myöhemmin', owner: 'Teodor', task: 'Palaa asiaan tammikuussa', due_date: '2027-01-08', notes: '', activities: [] },
];

function stageClass(stage: Stage) {
  if (stage === 'Vastasi' || stage === 'Varaus tehty') return 'border-success/20 bg-success-bg text-success-ink';
  if (stage === 'Ei kiinnostunut') return 'border-failure/20 bg-failure-bg text-failure-ink';
  if (stage === 'Ei vastausta' || stage === 'Palaa myöhemmin') return 'border-warning/20 bg-warning-bg text-warning-ink';
  return 'border-edge-muted bg-page text-ink-muted';
}

function parseCsvLine(line: string): string[] {
  const cells: string[] = [];
  let cell = '';
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const character = line[index];
    if (character === '"' && line[index + 1] === '"' && quoted) {
      cell += '"';
      index += 1;
    } else if (character === '"') {
      quoted = !quoted;
    } else if (character === ',' && !quoted) {
      cells.push(cell.trim());
      cell = '';
    } else {
      cell += character;
    }
  }
  cells.push(cell.trim());
  return cells;
}

function parseCsv(text: string): Record<string, string>[] {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.length === 0) return [];
  const headers = parseCsvLine(lines[0]);
  return lines.slice(1).map((line) => {
    const values = parseCsvLine(line);
    return headers.reduce<Record<string, string>>((row, header, index) => {
      if (header) row[header] = values[index] ?? '';
      return row;
    }, {});
  });
}

function parseImportFile(fileName: string, text: string): unknown[] {
  if (!fileName.toLowerCase().endsWith('.json')) return parseCsv(text);
  const parsed: unknown = JSON.parse(text);
  if (Array.isArray(parsed)) return parsed;
  if (parsed && typeof parsed === 'object') {
    const value = parsed as { leads?: unknown; results?: unknown; pages?: unknown };
    for (const candidate of [value.leads, value.results, value.pages]) {
      if (Array.isArray(candidate)) return candidate;
    }
    return [parsed];
  }
  throw new Error('JSON-tuonnin pitää sisältää lista yrityksiä');
}

function importIssueText(issue: ImportIssue): string {
  const message = issue.errors?.join(', ') || issue.reason || 'Rivi ohitetaan';
  const row = typeof issue.row === 'string' ? issue.row : JSON.stringify(issue.row);
  return `Rivi ${issue.index}: ${message}${row ? ` · ${row.slice(0, 140)}` : ''}`;
}

function activityDate(value?: number) {
  if (!value) return 'Nyt';
  const timestamp = value > 10_000_000_000 ? value : value * 1000;
  return new Date(timestamp).toLocaleString('fi-FI');
}

function InfoCard(props: { label: string; value: string }) {
  return <div class="rounded-md border border-edge-muted bg-page px-3 py-2"><div class="text-[11px] uppercase tracking-wide text-ink-muted">{props.label}</div><div class="mt-1 truncate text-sm font-medium" title={props.value}>{props.value || '—'}</div></div>;
}

export const OssiSalesRouteView = withAuth(() => {
  usePageViewTracking('ossi-sales');
  const macroUserId = useUserId();
  const macroTeam = useCurrentTeamQuery();
  const currentOwner = createMemo(() => {
    const userId = macroUserId() ?? 'ossi-demo-user';
    if (userId === 'ossi-demo-user') return 'Teodor';
    return getDisplayName(tryMacroId(userId)) || userId;
  });
  const [searchParams] = createSearchParams(ossiSalesSearch);
  createEffect(() => {
    const userId = macroUserId();
    const team = macroTeam.isSuccess ? macroTeam.data : undefined;
    const member = team?.members.find((candidate) => candidate.user_id === userId);
    const teamRole = String(member?.role ?? '').toLowerCase();
    if (userId) configureOssiIdentity({ userId, ...(team?.team.id ? { organizationId: team.team.id } : {}), role: teamRole === 'admin' || teamRole === 'owner' ? 'admin' : 'sales' });
  });

  const [leads, setLeads] = createSignal<Lead[]>([]);
  const [configuration, setConfiguration] = createSignal<OssiConfiguration>();
  const [selectedId, setSelectedId] = createSignal<string>();
  const [search, setSearch] = createSignal('');
  const [filter, setFilter] = createSignal('Kaikki');
  const [loading, setLoading] = createSignal(true);
  const [error, setError] = createSignal('');
  const [notes, setNotes] = createSignal('');
  const [painPoints, setPainPoints] = createSignal('');
  const [emailDraft, setEmailDraft] = createSignal<EmailDraft>();
  const [emailSubject, setEmailSubject] = createSignal('');
  const [emailBody, setEmailBody] = createSignal('');
  const [emailLoading, setEmailLoading] = createSignal(false);
  const [integrations, setIntegrations] = createSignal<IntegrationStatus[]>([]);
  const [bookingMessage, setBookingMessage] = createSignal('');
  const [importPreview, setImportPreview] = createSignal<ImportPreview>();
  const [importRows, setImportRows] = createSignal<unknown[]>([]);
  const [importSource, setImportSource] = createSignal('CSV-tuonti');
  const [importBusy, setImportBusy] = createSignal(false);
  const selected = createMemo(() => leads().find((lead) => lead.id === selectedId()));
  const stageFor = (key: string, fallback: Stage) => configuration()?.stages.find((stage) => stage.key === key)?.label ?? fallback;
  const bookedStage = () => stageFor('booked', 'Varaus tehty');
  const filtered = createMemo(() => leads().filter((lead) => {
    const needle = search().toLowerCase();
    const matchesText = !needle || [lead.name, lead.domain, lead.contact, lead.segment, lead.area].some((value) => value.toLowerCase().includes(needle));
    const matchesFilter = filter() === 'Kaikki'
      || (filter() === 'Soittojono' && [stageFor('unassigned', 'Varaamaton'), stageFor('working', 'Työstettävä'), stageFor('later', 'Palaa myöhemmin')].includes(lead.stage) && !lead.done)
      || (filter() === 'Seuraava' && Boolean(lead.due_date))
      || (filter() === 'Ei vastannut' && lead.stage === stageFor('no-answer', 'Ei vastausta'))
      || (filter() === 'Tuotetut/Arkistoitu' && (Boolean(lead.done) || [bookedStage(), stageFor('not-interested', 'Ei kiinnostunut')].includes(lead.stage)));
    return matchesText && matchesFilter;
  }));

  const load = async () => {
    setLoading(true);
    try {
      const result = (await ossiCrmAdapter.listLeads()).leads;
      setLeads(result.length > 0 || import.meta.env.VITE_OSSI_DEMO_MODE !== 'true' ? result : demoLeads);
      setError('');
    } catch (cause) {
      if (import.meta.env.VITE_OSSI_DEMO_MODE === 'true') setLeads(demoLeads);
      else setError(cause instanceof Error ? cause.message : 'CRM-yhteys epäonnistui');
    } finally {
      setLoading(false);
    }
  };

  onMount(async () => {
    await load();
    try { setConfiguration(await ossiCrmAdapter.getConfiguration()); } catch { setConfiguration(undefined); }
    try { setIntegrations((await ossiCrmAdapter.listIntegrations()).integrations); } catch { setIntegrations([]); }
    if (searchParams.customer) setSelectedId(searchParams.customer);
  });

  const openLead = (lead: Lead) => {
    setSelectedId(lead.id);
    setNotes(lead.notes ?? '');
    setPainPoints(lead.pain_points ?? '');
    setBookingMessage('');
  };
  const loadEmailDraft = async (lead: Lead) => {
    setEmailLoading(true);
    try {
      const latest = (await ossiCrmAdapter.listEmailDrafts(lead.id)).drafts[0];
      setEmailDraft(latest);
      setEmailSubject(latest?.subject ?? '');
      setEmailBody(latest?.body ?? '');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Sähköpostiluonnoksia ei voitu ladata');
    } finally {
      setEmailLoading(false);
    }
  };
  createEffect(() => {
    const lead = selected();
    if (!lead) {
      setEmailDraft(undefined);
      setEmailSubject('');
      setEmailBody('');
      return;
    }
    setNotes(lead.notes ?? '');
    setPainPoints(lead.pain_points ?? '');
    void loadEmailDraft(lead);
  });
  const refreshSelected = async () => { await load(); };
  const claim = async (lead: Lead) => {
    try {
      await ossiCrmAdapter.updateLead(lead.id, { owner: currentOwner() });
      setLeads((items) => items.map((item) => item.id === lead.id ? { ...item, owner: currentOwner() } : item));
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Liidin omistajaa ei voitu vaihtaa'); }
  };
  const archiveLead = async () => {
    const lead = selected();
    if (!lead) return;
    try { await ossiCrmAdapter.updateLead(lead.id, { done: lead.done ? 0 : 1 }); await refreshSelected(); setError(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Yrityksen arkistotilaa ei voitu päivittää'); }
  };
  const outcome = async (stage: Stage) => {
    const lead = selected();
    if (!lead) return;
    const configuredStage = ({
      Vastasi: stageFor('answered', 'Vastasi'),
      'Ei vastausta': stageFor('no-answer', 'Ei vastausta'),
      'Palaa myöhemmin': stageFor('later', 'Palaa myöhemmin'),
      'Ei kiinnostunut': stageFor('not-interested', 'Ei kiinnostunut'),
    } as Record<string, Stage>)[stage] ?? stage;
    try { await ossiCrmAdapter.updateLead(lead.id, { stage: configuredStage }); await ossiCrmAdapter.addActivity(lead.id, { type: 'call', summary: `Puhelun tulos: ${configuredStage}`, stage: configuredStage }); await refreshSelected(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Puhelun tulosta ei voitu tallentaa'); }
  };
  const saveNotes = async () => { const lead = selected(); if (!lead) return; try { await ossiCrmAdapter.updateLead(lead.id, { notes: notes() }); setLeads((items) => items.map((item) => item.id === lead.id ? { ...item, notes: notes() } : item)); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Muistiinpanoa ei voitu tallentaa'); } };
  const savePainPoints = async () => { const lead = selected(); if (!lead) return; try { await ossiCrmAdapter.updateLead(lead.id, { pain_points: painPoints() }); setLeads((items) => items.map((item) => item.id === lead.id ? { ...item, pain_points: painPoints() } : item)); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Kipupisteitä ei voitu tallentaa'); } };
  const book = async (slot: string) => { const lead = selected(); if (!lead) return; try { const result = await ossiCrmAdapter.bookMeeting(lead.id, slot); setBookingMessage(result.meeting_url ? `Teams-linkki luotu: ${result.meeting_url}` : 'Varaus tallennettiin Ossi CRM:ään.'); await refreshSelected(); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Varausta ei voitu tallentaa'); } };
  const createEmailDraft = async () => { const lead = selected(); if (!lead) return; try { const result = await ossiCrmAdapter.createEmailDraft(lead.id); setEmailDraft(result.draft); setEmailSubject(result.draft.subject); setEmailBody(result.draft.body); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Sähköpostiluonnosta ei voitu luoda'); } };
  const saveEmailDraft = async () => { const lead = selected(); const draft = emailDraft(); if (!lead || !draft || draft.status !== 'draft') return; try { const result = await ossiCrmAdapter.updateEmailDraft(lead.id, draft.id, { subject: emailSubject(), body: emailBody() }); setEmailDraft(result.draft); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Sähköpostiluonnosta ei voitu tallentaa'); } };
  const approveEmailDraft = async () => { const lead = selected(); const draft = emailDraft(); if (!lead || !draft) return; try { const result = await ossiCrmAdapter.approveEmailDraft(lead.id, draft.id); setEmailDraft(result.draft); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Sähköpostiluonnosta ei voitu hyväksyä'); } };
  const sendEmailDraft = async () => { const lead = selected(); const draft = emailDraft(); if (!lead || !draft || draft.status !== 'approved') return; try { const result = await ossiCrmAdapter.sendEmailDraft(lead.id, draft.id); setEmailDraft(result.draft); } catch (cause) { setError(cause instanceof Error ? cause.message : 'Sähköpostia ei voitu lähettää'); } };
  const previewImport = async (event: Event & { currentTarget: HTMLInputElement }) => {
    const file = event.currentTarget.files?.[0];
    if (!file) return;
    setImportBusy(true);
    setError('');
    try {
      const rows = parseImportFile(file.name, await file.text());
      const source = file.name.toLowerCase().endsWith('.json') ? 'Notion/JSON-tuonti' : 'CSV-tuonti';
      const result = await ossiCrmAdapter.previewImport(rows, source);
      setImportRows(result.valid);
      setImportSource(source);
      setImportPreview(result);
    } catch (cause) {
      setImportPreview(undefined);
      setError(cause instanceof Error ? cause.message : 'Tuontitiedostoa ei voitu lukea');
    } finally {
      event.currentTarget.value = '';
      setImportBusy(false);
    }
  };
  const commitImport = async () => {
    const preview = importPreview();
    if (!preview || importRows().length === 0) return;
    setImportBusy(true);
    try {
      const result = await ossiCrmAdapter.importLeads(importRows(), importSource());
      setImportPreview(undefined);
      setImportRows([]);
      setError(result.created ? '' : 'Yhtään uutta yritystä ei tuotu');
      await load();
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Yrityksiä ei voitu tuoda'); }
    finally { setImportBusy(false); }
  };

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div><p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Ossi / Sales</p><h1 class="text-lg font-semibold tracking-tight">Myyntijono</h1></div>
          <div class="flex items-center gap-1.5 text-xs text-ink-muted"><span class="rounded-full border border-success/20 bg-success-bg px-2.5 py-1 text-success-ink">CRM yhdistetty</span><span class="rounded-full border border-edge-muted px-2.5 py-1">{leads().length} yritystä</span><span class="rounded-full border border-edge-muted px-2.5 py-1">{leads().filter((lead) => lead.stage === bookedStage()).length} varattu</span></div>
        </ViewShell.TopBar>

        <div class="flex shrink-0 flex-col gap-3 border-edge-muted border-b px-4 py-3 md:flex-row md:items-center md:px-6">
          <input aria-label="Hae yrityksiä" value={search()} onInput={(event) => setSearch(event.currentTarget.value)} placeholder="Hae yrityksiä, henkilöitä tai segmenttejä" class="h-8 min-w-0 flex-1 rounded-md border border-edge-muted bg-panel px-3 text-sm text-ink outline-none focus:border-edge-focus md:max-w-md" />
          <div class="flex gap-0.5 overflow-x-auto pb-1">{['Kaikki', 'Soittojono', 'Seuraava', 'Ei vastannut', 'Tuotetut/Arkistoitu'].map((item) => <button type="button" class={`whitespace-nowrap rounded-full px-3 py-1.5 text-sm ${filter() === item ? 'bg-button-secondary-bg text-ink shadow-button' : 'text-ink-muted hover:bg-hover'}`} onClick={() => setFilter(item)}>{item}</button>)}</div>
          <label class="cursor-pointer whitespace-nowrap rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover"><input type="file" accept=".json,.csv" class="hidden" onChange={previewImport} disabled={importBusy()} />+ Tuo yrityksiä</label>
        </div>

        <Show when={selected()}>{(lead) => <div class="mx-4 mt-3 flex justify-end md:mx-6"><button type="button" class="rounded-md border border-edge-muted px-3 py-2 text-xs text-ink-muted hover:bg-hover" onClick={archiveLead}>{lead().done ? 'Palauta aktiiviseksi' : 'Arkistoi valittu yritys'}</button></div>}</Show>
        <Show when={importPreview()}>{(preview) => <div class="mx-4 mt-3 rounded-lg border border-edge-muted bg-panel px-4 py-3 md:mx-6"><div class="flex flex-wrap items-center justify-between gap-3"><div><div class="text-sm font-medium">Tuonnin esikatselu</div><div class="mt-1 text-xs text-ink-muted">{preview().source} · {preview().valid_count} hyväksyttävää · {preview().duplicate_count} duplikaattia · {preview().invalid_count} virheellistä</div></div><div class="flex gap-2"><button type="button" class="rounded-md bg-ink px-3 py-2 text-xs text-page disabled:cursor-not-allowed disabled:opacity-50" disabled={importBusy() || preview().valid_count === 0} onClick={commitImport}>Tuo hyväksytyt</button><button type="button" class="rounded-md border border-edge-muted px-3 py-2 text-xs text-ink-muted hover:bg-hover" onClick={() => setImportPreview(undefined)}>Peruuta</button></div></div><Show when={preview().invalid.length || preview().duplicates.length}><div class="mt-3 space-y-1 text-xs text-ink-muted"><For each={[...preview().invalid, ...preview().duplicates].slice(0, 4)}>{(issue) => <div class="truncate">{importIssueText(issue)}</div>}</For><Show when={preview().invalid.length + preview().duplicates.length > 4}><div>… ja lisää rivejä</div></Show></div></Show></div>}</Show>
        <Show when={error()}><div class="mx-4 mt-3 rounded-md border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">{error()}</div></Show>

        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6">
          <Show when={!loading()} fallback={<div class="p-8 text-center text-sm text-ink-muted">Ladataan myyntijonoa…</div>}>
            <div class="overflow-hidden rounded-lg border border-edge-muted bg-panel">
              <div class="hidden min-w-[1100px] grid-cols-[1.4fr_.8fr_1fr_1.2fr_1fr_1fr_1.4fr_.8fr] border-edge-muted border-b px-4 py-2 text-[11px] font-medium uppercase tracking-wide text-ink-muted md:grid"><span>Yritys</span><span>Alue</span><span>Segmentti</span><span>Yhteyshenkilö</span><span>Omistaja</span><span>Vaihe</span><span>Seuraava tehtävä</span><span>Lähde</span></div>
              <div class="divide-y divide-edge-muted">
                <For each={filtered()}>{(lead) => <div class="cursor-pointer p-4 transition-colors hover:bg-hover md:grid md:min-w-[1100px] md:grid-cols-[1.4fr_.8fr_1fr_1.2fr_1fr_1fr_1.4fr_.8fr] md:items-center md:px-4 md:py-3" onClick={() => openLead(lead)}>
                  <div><button type="button" aria-label={`Avaa prospekti ${lead.name}`} class="group text-left" onClick={(event) => { event.stopPropagation(); openLead(lead); }}><div class="text-sm font-medium group-hover:underline">{lead.name}</div><div class="text-xs text-ink-muted">{lead.domain || '—'}</div><div class="mt-1 text-[11px] text-ink-muted md:hidden">Avaa tiedot ja analytiikka →</div></button></div>
                  <div class="mt-2 text-sm text-ink-muted md:mt-0">{lead.area}</div>
                  <div class="mt-2 md:mt-0"><span class="rounded-full border border-edge-muted px-2 py-1 text-xs text-ink-muted">{lead.segment}</span></div>
                  <div class="mt-3 md:mt-0"><div class="text-sm">{lead.contact}</div><div class="text-xs text-ink-muted">{lead.role}</div></div>
                  <div class="mt-3 md:mt-0">{lead.owner || <button type="button" class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink hover:bg-hover" onClick={(event) => { event.stopPropagation(); claim(lead); }}>＋ Ota liidi</button>}</div>
                  <div class="mt-3 md:mt-0"><span class={`rounded-full border px-2 py-1 text-xs ${stageClass(lead.stage)}`}>{lead.stage}</span></div>
                  <div class="mt-3 md:mt-0"><div class="text-sm">{lead.task || '—'}</div><div class="text-xs text-ink-muted">{lead.due_date || 'Ei päivää'}</div></div>
                  <div class="mt-3 text-xs text-ink-muted md:mt-0">{lead.source || '—'}</div>
                </div>}</For>
              </div>
            </div>
          </Show>
        </ViewShell.Content>

        <Show when={selected()}>{(lead) => <>
          <button type="button" aria-label="Sulje liidi" class="fixed inset-0 z-30 bg-black/40" onClick={() => setSelectedId(undefined)} />
          <aside class="fixed inset-y-0 right-0 z-40 flex w-full max-w-xl flex-col overflow-y-auto border-edge-muted border-l bg-panel shadow-2xl">
            <div class="flex items-start justify-between border-edge-muted border-b p-5"><div><div class="text-xs uppercase tracking-wider text-ink-muted">{lead().segment || 'Prospekti'}</div><h2 class="mt-1 text-xl font-semibold">{lead().name}</h2><p class="text-sm text-ink-muted">{lead().domain}</p></div><button type="button" class="rounded-md px-2 py-1 text-2xl text-ink-muted hover:bg-hover" onClick={() => setSelectedId(undefined)}>×</button></div>
            <div class="space-y-5 p-5">
              <section aria-label="Prospektin analytiikka" class="rounded-lg border border-edge-muted bg-page p-4">
                <div class="mb-3 flex items-center justify-between gap-3"><h3 class="font-semibold">Prospektin tilanne</h3><span class={`rounded-full border px-2 py-1 text-[11px] ${stageClass(lead().stage)}`}>{lead().stage}</span></div>
                <div class="grid grid-cols-2 gap-2"><InfoCard label="Omistaja" value={lead().owner || 'Varaamaton'} /><InfoCard label="Prioriteetti" value={lead().priority || 'Normaali'} /><InfoCard label="Aktiviteetit" value={String(lead().activities?.length ?? 0)} /><InfoCard label="ICP-status" value={lead().icp_status || 'Ei arvioitu'} /><InfoCard label="Pilotin tila" value={lead().pilot_status || 'Ei pilottia'} /><InfoCard label="Lähde" value={lead().source || '—'} /></div>
                <div class="mt-3 border-edge-muted border-t pt-3"><div class="text-[11px] uppercase tracking-wide text-ink-muted">Seuraava tehtävä</div><div class="mt-1 text-sm font-medium">{lead().task || 'Ei tehtävää'}</div><div class="mt-1 text-xs text-ink-muted">{lead().due_date || 'Ei määräpäivää'}</div></div>
              </section>

              <section><div class="text-lg font-medium">{lead().contact || 'Yhteyshenkilö puuttuu'}</div><div class="text-sm text-ink-muted">{lead().role} · {lead().area}{lead().country ? ` · ${lead().country}` : ''}</div><div class="mt-2 space-y-1 text-sm"><a class="block text-blue-300 hover:underline" href={`mailto:${lead().email}`}>{lead().email || 'Ei sähköpostia'}</a><a class="block text-blue-300 hover:underline" href={`tel:${lead().phone}`}>{lead().phone || 'Ei puhelinnumeroa'}</a><Show when={lead().source_url}><a class="block truncate text-blue-300 hover:underline" href={lead().source_url} target="_blank" rel="noreferrer">{lead().source_url}</a></Show></div><a href={`tel:${lead().phone}`} class="mt-4 flex h-11 items-center justify-center rounded-md bg-green-500 font-semibold text-black hover:bg-green-400">Soita</a></section>

              <section><h3 class="mb-2 text-xs uppercase tracking-wider text-ink-muted">Puhelun tulos</h3><div class="grid grid-cols-2 gap-2">{(['Vastasi', 'Ei vastausta', 'Palaa myöhemmin', 'Ei kiinnostunut'] as Stage[]).map((item) => <button type="button" class="rounded-md border border-edge-muted px-3 py-2 text-sm hover:bg-hover" onClick={() => outcome(item)}>{item}</button>)}</div></section>
              <section><h3 class="mb-2 text-xs uppercase tracking-wider text-ink-muted">Muistiinpanot</h3><textarea value={notes()} onInput={(event) => setNotes(event.currentTarget.value)} onBlur={saveNotes} placeholder="Kirjaa puhelun muistiinpanot ja seuraava askel…" class="min-h-28 w-full resize-y rounded-md border border-edge-muted bg-page p-3 text-sm outline-none focus:border-edge-focus" /><p class="mt-1 text-xs text-ink-muted">Tallentuu automaattisesti, kun poistut kentästä.</p></section>
              <section><h3 class="mb-2 text-xs uppercase tracking-wider text-ink-muted">Kipupisteet</h3><textarea value={painPoints()} onInput={(event) => setPainPoints(event.currentTarget.value)} onBlur={savePainPoints} placeholder="Mikä asiakkaan arjessa tai liiketoiminnassa vaatii ratkaisua?" class="min-h-24 w-full resize-y rounded-md border border-edge-muted bg-page p-3 text-sm outline-none focus:border-edge-focus" /><p class="mt-1 text-xs text-ink-muted">Tallentuu Ossi CRM:n asiakaskenttään, kun poistut kentästä.</p></section>

              <details class="rounded-lg border border-edge-muted bg-page p-4"><summary class="cursor-pointer list-none text-sm font-medium">Email-seuranta <Show when={emailDraft()}>{(draft) => <span class="ml-2 text-xs text-ink-muted">· {draft().status === 'sent' ? 'Lähetetty' : draft().status === 'approved' ? 'Hyväksytty' : 'Luonnos'}</span>}</Show></summary><div class="mt-4"><Show when={!emailLoading()} fallback={<p class="text-sm text-ink-muted">Ladataan luonnosta…</p>}><Show when={emailDraft()} fallback={<button type="button" class="rounded-md border border-edge-muted px-3 py-2 text-sm hover:bg-hover" onClick={createEmailDraft}>Luo follow-up-luonnos</button>}>{(draft) => <div class="space-y-2"><div class="text-xs text-ink-muted">Vastaanottaja: {draft().to_email}</div><input aria-label="Sähköpostin aihe" value={emailSubject()} readOnly={draft().status !== 'draft'} onInput={(event) => setEmailSubject(event.currentTarget.value)} class="h-9 w-full rounded-md border border-edge-muted bg-panel px-2 text-sm outline-none focus:border-edge-focus" /><textarea aria-label="Sähköpostin sisältö" value={emailBody()} readOnly={draft().status !== 'draft'} onInput={(event) => setEmailBody(event.currentTarget.value)} class="min-h-36 w-full rounded-md border border-edge-muted bg-panel p-2 text-sm outline-none focus:border-edge-focus" /><Show when={draft().status === 'draft'}><div class="flex flex-wrap gap-2"><button type="button" class="rounded-md border border-edge-muted px-3 py-2 text-sm hover:bg-hover" onClick={saveEmailDraft}>Tallenna luonnos</button><button type="button" class="rounded-md bg-ink px-3 py-2 text-sm text-page hover:opacity-90" onClick={approveEmailDraft}>Hyväksy luonnos</button></div><p class="text-xs text-ink-muted">Ossi ei lähetä viestiä automaattisesti.</p></Show><Show when={draft().status === 'approved'}><Show when={integrations().some((integration) => integration.key === 'email' && integration.status === 'configured')} fallback={<p class="text-xs text-ink-muted">Graph Email ei ole konfiguroitu. Luonnos on hyväksytty, mutta sitä ei lähetetä.</p>}><button type="button" class="rounded-md bg-ink px-3 py-2 text-sm text-page hover:opacity-90" onClick={sendEmailDraft}>Lähetä hyväksytty viesti</button></Show></Show><Show when={draft().status === 'sent'}><p class="text-xs text-success-ink">Viesti lähetettiin Microsoft Graphin kautta.</p></Show></div>}</Show></Show></div></details>

              <details class="rounded-lg border border-edge-muted bg-page p-4"><summary class="cursor-pointer list-none text-sm font-medium">Teams-kutsu</summary><div class="mt-4"><div class="flex gap-2"><input type="datetime-local" class="min-w-0 flex-1 rounded-md border border-edge-muted bg-panel px-2 text-sm" id="ossi-slot" /><button type="button" class="rounded-md bg-ink px-3 py-2 text-xs text-page" onClick={() => book((document.getElementById('ossi-slot') as HTMLInputElement)?.value)}>Vahvista Teams-kutsu</button></div><Show when={bookingMessage()}><p class="mt-2 text-xs text-success-ink">{bookingMessage()}</p></Show></div></details>

              <details class="rounded-lg border border-edge-muted bg-page p-4"><summary class="cursor-pointer list-none text-sm font-medium">Historia ja integraatiot <span class="ml-2 text-xs text-ink-muted">· {lead().activities?.length ?? 0} tapahtumaa</span></summary><div class="mt-4 space-y-2">{(lead().activities ?? []).slice().reverse().map((activity) => <div class="rounded-md border border-edge-muted bg-panel p-3 text-sm"><div>{activity.summary}</div><div class="mt-1 text-xs text-ink-muted">{activityDate(activity.created_at)}</div></div>)}<Show when={(lead().activities?.length ?? 0) === 0}><p class="text-sm text-ink-muted">Ei vielä kirjattuja tapahtumia.</p></Show><div class="grid grid-cols-1 gap-2 text-xs text-ink-muted sm:grid-cols-3"><For each={integrations()}>{(integration) => <span title={integration.message} class={`rounded border p-2 ${integration.status === 'configured' ? 'border-green-500/30 text-success-ink' : integration.status === 'demo' ? 'border-warning/30 text-warning-ink' : 'border-edge-muted'}`}>{integration.label} · {integration.status === 'configured' ? 'OK' : integration.status === 'demo' ? 'demo' : 'ei konfiguroitu'}</span>}</For><Show when={integrations().length === 0}><span class="rounded border border-edge-muted p-2">Integraatioiden tila ei saatavilla</span></Show></div></div></details>

              <div class="text-xs text-ink-muted">Vaiheet: {(configuration()?.stages ?? OSSI_SALES_STAGES).map((stage) => stage.label).join(' → ')}</div>
            </div>
          </aside>
        </>}</Show>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});
