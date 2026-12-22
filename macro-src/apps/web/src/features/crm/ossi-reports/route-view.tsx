import { ViewShell } from '@app/components/view-shell';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { useNavigate } from '@app/lib/split-router';
import { ossiSalesRoute } from '@app/routes/routes';
import { For, Show, createSignal, onMount } from 'solid-js';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { configureOssiIdentity, type InactiveReport, type OverdueReport, type PipelineReport, type SourceConversionReport, ossiCrmAdapter } from '../ossi-sales/adapter';
import { ossiSalesSearchFor } from '../ossi-sales/route-search';

const demoPipeline: PipelineReport = {
  report: 'pipeline',
  generated_at: new Date().toISOString().slice(0, 10),
  total: 3,
  by_stage: { Työstettävä: 1, Vastasi: 1, 'Palaa myöhemmin': 1 },
  by_owner: { Teodor: 2, Unassigned: 1 },
};

export const OssiReportsRouteView = withAuth(() => {
  usePageViewTracking('ossi-reports');
  const navigate = useNavigate();
  const openCustomerInSales = (customerId: string) =>
    navigate({ route: ossiSalesRoute }, { search: ossiSalesSearchFor(customerId) });
  const userId = useUserId();
  const team = useCurrentTeamQuery();
  const [pipeline, setPipeline] = createSignal<PipelineReport>();
  const [overdue, setOverdue] = createSignal<OverdueReport>();
  const [inactive, setInactive] = createSignal<InactiveReport>();
  const [sourceConversion, setSourceConversion] = createSignal<SourceConversionReport>();
  const [error, setError] = createSignal('');
  const [runMessage, setRunMessage] = createSignal('');
  const [running, setRunning] = createSignal(false);

  const loadReports = async () => {
    const [pipelineReport, overdueReport, inactiveReport, sourceReport] = await Promise.all([
      ossiCrmAdapter.pipelineReport(),
      ossiCrmAdapter.overdueFollowUpsReport(),
      ossiCrmAdapter.inactiveOpenReport(),
      ossiCrmAdapter.sourceConversionReport(),
    ]);
    setPipeline(import.meta.env.VITE_OSSI_DEMO_MODE === 'true' && pipelineReport.total === 0 ? demoPipeline : pipelineReport);
    setOverdue(overdueReport);
    setInactive(inactiveReport);
    setSourceConversion(sourceReport);
  };

  onMount(async () => {
    const currentTeam = team.isSuccess ? team.data : undefined;
    const member = currentTeam?.members.find((candidate) => candidate.user_id === userId());
    const teamRole = String(member?.role ?? '').toLowerCase();
    configureOssiIdentity({
      userId: userId() ?? 'ossi-demo-user',
      ...(currentTeam?.team.id ? { organizationId: currentTeam.team.id } : {}),
      role: teamRole === 'admin' || teamRole === 'owner' ? 'admin' : 'sales',
    });
    try {
      await loadReports();
    } catch (cause) {
      if (import.meta.env.VITE_OSSI_DEMO_MODE === 'true') setPipeline(demoPipeline);
      else setError(cause instanceof Error ? cause.message : 'Raportteja ei voitu ladata');
    }
  });

  const runRules = async () => {
    setRunning(true);
    setRunMessage('');
    try {
      const result = await ossiCrmAdapter.runFollowUpRules();
      setRunMessage(result.created ? `${result.created} seuranta${result.created === 1 ? '' : 'a'} luotu.` : 'Uusia seurantoja ei tarvittu.');
      await loadReports();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Seurantoja ei voitu päivittää');
    } finally {
      setRunning(false);
    }
  };

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div><p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Panmentis / Ossi</p><h1 class="text-lg font-semibold tracking-tight">Reports</h1></div>
          <div class="ml-auto flex flex-wrap gap-2"><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi/crm')}>Asiakkaat</button><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover disabled:opacity-50" disabled={running()} onClick={runRules}>{running() ? 'Päivitetään…' : 'Päivitä seurannat'}</button><button class="rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover" onClick={() => navigate('/ossi/sales')}>Avaa Sales</button></div>
        </ViewShell.TopBar>
        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6"><div class="mx-auto flex w-full max-w-6xl flex-col gap-6">
          <Show when={error()}><div class="rounded-lg border border-failure/20 bg-failure-bg px-4 py-3 text-sm text-failure-ink">{error()}</div></Show>
          <Show when={runMessage()}><div class="rounded-lg border border-success/20 bg-success-bg px-4 py-3 text-sm text-success-ink">{runMessage()}</div></Show>
          <section class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Metric label="Asiakkaat" value={pipeline()?.total} hint="Ossi CRM" /><Metric label="Aktiiviset vaiheet" value={pipeline() ? Object.keys(pipeline()!.by_stage).length : undefined} hint="Myyntiputki" /><Metric label="Myöhässä" value={overdue()?.total} hint="Seurannat" /><Metric label="Passiiviset" value={inactive()?.total} hint="Ei aktiviteettia 14 päivään" /></section>
          <section class="grid gap-4 lg:grid-cols-2"><ReportCard title="Myyntivaiheet" caption="Yritysten jakautuminen" entries={pipeline()?.by_stage} total={pipeline()?.total} /><ReportCard title="Omistajat" caption="Vastuut tällä hetkellä" entries={pipeline()?.by_owner} total={pipeline()?.total} /></section>
          <section class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4 flex items-center justify-between"><div><h2 class="font-semibold">Myöhästyneet seurannat</h2><p class="mt-1 text-xs text-ink-muted">Raportti päivittyy Ossi API:sta.</p></div><span class="rounded-full border border-edge-muted px-2.5 py-1 text-xs text-ink-muted">{overdue()?.generated_at ?? '—'}</span></div><div class="divide-y divide-edge-muted"><For each={overdue()?.customers ?? []}>{(customer) => <button class="block w-full py-3 text-left hover:bg-hover" onClick={() => openCustomerInSales(customer.id)}><div class="flex items-center justify-between gap-3"><span class="text-sm font-medium">{customer.name}</span><span class="text-xs text-ink-muted">{customer.stage}</span></div><div class="mt-1 text-xs text-ink-muted">{customer.task || 'Seuranta'} · {customer.due_date || 'Ei päivää'}</div></button>}</For><Show when={overdue() && overdue()!.customers.length === 0}><p class="py-5 text-sm text-ink-muted">Ei myöhästyneitä seurantoja.</p></Show></div></section>
          <section class="grid gap-4 lg:grid-cols-2"><div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4 flex items-center justify-between"><div><h2 class="font-semibold">Passiiviset avoimet</h2><p class="mt-1 text-xs text-ink-muted">Ei asiakasaktiviteettia {inactive()?.threshold_days ?? 14} päivään.</p></div></div><div class="divide-y divide-edge-muted"><For each={inactive()?.customers.slice(0, 8) ?? []}>{(customer) => <button class="block w-full py-3 text-left hover:bg-hover" onClick={() => openCustomerInSales(customer.id)}><div class="flex items-center justify-between gap-3"><span class="text-sm font-medium">{customer.name}</span><span class="text-xs text-ink-muted">{customer.stage}</span></div><div class="mt-1 text-xs text-ink-muted">{customer.owner || 'Ei omistajaa'} · {customer.task || 'Ei seuraavaa tehtävää'}</div></button>}</For><Show when={inactive() && inactive()!.customers.length === 0}><p class="py-5 text-sm text-ink-muted">Ei passiivisia avoimia asiakkaita.</p></Show></div></div><div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4"><h2 class="font-semibold">Lähteen tehokkuus</h2><p class="mt-1 text-xs text-ink-muted">Voitetut, hävityt ja avoimet lähteittäin.</p></div><div class="space-y-3"><For each={Object.entries(sourceConversion()?.by_source ?? {})}>{([source, bucket]) => <div><div class="flex items-center justify-between text-sm"><span>{source}</span><span class="text-xs text-ink-muted">{bucket.total} · {bucket.won} voitettu</span></div><div class="mt-1 h-1.5 overflow-hidden rounded-full bg-page"><div class="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (bucket.won / Math.max(1, bucket.total)) * 100)}%` }} /></div></div>}</For><Show when={sourceConversion() && Object.keys(sourceConversion()!.by_source).length === 0}><p class="text-sm text-ink-muted">Ei lähdedataa.</p></Show></div></div></section>
        </div></ViewShell.Content>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});

function Metric(props: { label: string; value?: number; hint: string }) {
  return <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="text-xs uppercase tracking-wide text-ink-muted">{props.label}</div><div class="mt-2 text-2xl font-semibold">{props.value ?? '—'}</div><div class="mt-1 text-xs text-ink-muted">{props.hint}</div></div>;
}

function ReportCard(props: { title: string; caption: string; entries?: Record<string, number>; total?: number }) {
  return <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4 flex items-center justify-between"><div><h2 class="font-semibold">{props.title}</h2><p class="mt-1 text-xs text-ink-muted">{props.caption}</p></div><span class="text-xs text-ink-muted">{props.total ?? '—'} yhteensä</span></div><div class="space-y-3"><For each={Object.entries(props.entries ?? {})}>{([label, count]) => <div><div class="mb-1 flex justify-between text-sm"><span>{label}</span><span class="text-ink-muted">{count}</span></div><div class="h-1.5 overflow-hidden rounded-full bg-page"><div class="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (count / Math.max(1, props.total ?? 1)) * 100)}%` }} /></div></div>}</For><Show when={!props.entries}><p class="text-sm text-ink-muted">Ladataan raporttia…</p></Show></div></div>;
}
