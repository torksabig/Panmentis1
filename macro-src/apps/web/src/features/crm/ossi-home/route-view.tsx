import { ViewShell } from '@app/components/view-shell';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { useNavigate } from '@app/lib/split-router';
import { ossiSalesRoute } from '@app/routes/routes';
import { For, Show, createSignal, onMount } from 'solid-js';
import { OSSI_FUNCTIONS, OSSI_LAUNCH_DEFINITION } from '../ossi-config';
import { OSSI_MODULES } from '../ossi-operating-system';
import { configureOssiIdentity, type OssiConfiguration, type OverdueReport, type PipelineReport, ossiCrmAdapter } from '../ossi-sales/adapter';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { ossiSalesSearchFor } from '../ossi-sales/route-search';

const functionRoutes: Record<string, string> = {
  'account-contact-crm': '/ossi/crm',
  'outreach-activity': '/ossi/sales',
  'qualification-pipeline': '/ossi/sales',
  'pilot-tracking': '/ossi/sales',
  'analytics-reporting': '/ossi/reports',
};

const functionStatusLabel = (status: 'mvp' | 'partial' | 'planned') =>
  status === 'mvp' ? 'Käytössä' : status === 'partial' ? 'Osittain käytössä' : 'Suunnitteilla';

export const OssiHomeRouteView = withAuth(() => {
  usePageViewTracking('ossi-home');
  const navigate = useNavigate();
  const openCustomerInSales = (customerId: string) =>
    navigate({ route: ossiSalesRoute }, { search: ossiSalesSearchFor(customerId) });
  const openFunction = (key: string) => navigate(functionRoutes[key] ?? '/ossi');
  const userId = useUserId();
  const team = useCurrentTeamQuery();
  const [pipeline, setPipeline] = createSignal<PipelineReport>();
  const [overdue, setOverdue] = createSignal<OverdueReport>();
  const [configuration, setConfiguration] = createSignal<OssiConfiguration>();
  const [error, setError] = createSignal('');
  const activeFunctions = () => configuration()?.functions ?? OSSI_FUNCTIONS;
  const demoPipeline: PipelineReport = {
    report: 'pipeline',
    generated_at: new Date().toISOString().slice(0, 10),
    total: 3,
    by_stage: { Työstettävä: 1, Vastasi: 1, 'Palaa myöhemmin': 1 },
    by_owner: { Teodor: 2, Unassigned: 1 },
  };

  onMount(async () => {
    const currentTeam = team.isSuccess ? team.data : undefined;
    const member = currentTeam?.members.find((candidate) => candidate.user_id === userId());
    const role = String(member?.role ?? '').toLowerCase() === 'admin' || String(member?.role ?? '').toLowerCase() === 'owner' ? 'admin' : 'sales';
    configureOssiIdentity({
      userId: userId() ?? 'ossi-demo-user',
      ...(currentTeam?.team.id ? { organizationId: currentTeam.team.id } : {}),
      role,
    });
    try {
      const [pipelineReport, overdueReport, model] = await Promise.all([
        ossiCrmAdapter.pipelineReport(),
        ossiCrmAdapter.overdueFollowUpsReport(),
        ossiCrmAdapter.getConfiguration(),
      ]);
      setPipeline(import.meta.env.VITE_OSSI_DEMO_MODE === 'true' && pipelineReport.total === 0 ? demoPipeline : pipelineReport);
      setOverdue(overdueReport);
      setConfiguration(model);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Ossi-raportteja ei voitu ladata');
    }
  });

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div><p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Panmentis / Ossi</p><h1 class="text-lg font-semibold tracking-tight">Command centre</h1></div>
          <div class="ml-auto flex flex-wrap gap-2"><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi/settings')}>Asetukset</button><button class="rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover" onClick={() => navigate('/ossi/sales')}>Avaa Sales</button></div>
        </ViewShell.TopBar>
        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6">
          <div class="mx-auto flex w-full max-w-6xl flex-col gap-6">
            <Show when={error()}><div class="rounded-lg border border-failure/20 bg-failure-bg px-4 py-3 text-sm text-failure-ink">{error()}</div></Show>
            <section class="grid gap-3 sm:grid-cols-3">
              <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="text-xs uppercase tracking-wide text-ink-muted">Asiakkaat</div><div class="mt-2 text-2xl font-semibold">{pipeline()?.total ?? '—'}</div><div class="mt-1 text-xs text-ink-muted">Ossi CRM</div></div>
              <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="text-xs uppercase tracking-wide text-ink-muted">Avoimet seurannat</div><div class="mt-2 text-2xl font-semibold">{overdue()?.total ?? '—'}</div><div class="mt-1 text-xs text-ink-muted">Vaatii huomiota</div></div>
              <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="text-xs uppercase tracking-wide text-ink-muted">Myyntivaiheet</div><div class="mt-2 text-2xl font-semibold">{pipeline() ? Object.keys(pipeline()!.by_stage).length : '—'}</div><div class="mt-1 text-xs text-ink-muted">Aktiivinen pipeline</div></div>
            </section>
            <section class="grid gap-4 lg:grid-cols-[1.2fr_.8fr]">
              <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4 flex items-center justify-between"><h2 class="font-semibold">Myyntiputki</h2><span class="text-xs text-ink-muted">Tilanne nyt</span></div><div class="space-y-3"><For each={Object.entries(pipeline()?.by_stage ?? {})}>{([stage, count]) => <div><div class="mb-1 flex justify-between text-sm"><span>{stage}</span><span class="text-ink-muted">{count}</span></div><div class="h-1.5 overflow-hidden rounded-full bg-page"><div class="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (count / Math.max(1, pipeline()?.total ?? 1)) * 100)}%` }} /></div></div>}</For><Show when={!pipeline()}><p class="text-sm text-ink-muted">Ladataan raporttia…</p></Show></div></div>
              <div class="rounded-lg border border-edge-muted bg-panel p-4"><div class="mb-4 flex items-center justify-between"><h2 class="font-semibold">Seuraavaksi</h2><span class="text-xs text-ink-muted">Myöhässä</span></div><div class="space-y-3"><For each={overdue()?.customers.slice(0, 5) ?? []}>{(customer) => <button class="block w-full rounded-md border border-edge-muted bg-page p-3 text-left hover:bg-hover" onClick={() => openCustomerInSales(customer.id)}><div class="text-sm font-medium">{customer.name}</div><div class="mt-1 text-xs text-ink-muted">{customer.task || 'Seuranta'} · {customer.due_date || 'Ei päivää'}</div></button>}</For><Show when={overdue() && overdue()!.customers.length === 0}><p class="text-sm text-ink-muted">Ei myöhästyneitä seurantoja.</p></Show></div></div>
            </section>
            <section>
              <div class="mb-3 flex flex-wrap items-end justify-between gap-3"><div><h2 class="font-semibold">Ossi-funktiot</h2><p class="mt-1 max-w-3xl text-sm text-ink-muted">Ossilla on viisi nimettyä liiketoimintafunktiota. {configuration()?.launch_definition ?? OSSI_LAUNCH_DEFINITION}</p></div><span class="rounded-full border border-edge-muted px-3 py-1 text-xs text-ink-muted">5 toimintoa</span></div>
              <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3"><For each={activeFunctions()}>{(ossiFunction) => <button class="rounded-lg border border-edge-muted bg-panel p-4 text-left transition-colors hover:bg-hover" onClick={() => openFunction(ossiFunction.key)}><div class="flex items-start justify-between gap-3"><span class="font-medium">{ossiFunction.label}</span><span class={`whitespace-nowrap rounded-full px-2 py-1 text-[11px] ${ossiFunction.status === 'mvp' ? 'bg-success-bg text-success-ink' : ossiFunction.status === 'partial' ? 'bg-warning-bg text-warning-ink' : 'bg-page text-ink-muted'}`}>{functionStatusLabel(ossiFunction.status)}</span></div><p class="mt-2 text-xs leading-5 text-ink-muted">{ossiFunction.summary}</p><p class="mt-3 border-edge-muted border-t pt-3 text-[11px] leading-4 text-ink-muted">Valmius: {'launch_criteria' in ossiFunction ? ossiFunction.launch_criteria : ossiFunction.launchCriteria}</p></button>}</For></div>
            </section>
            <section><div class="mb-3 flex items-center justify-between"><h2 class="font-semibold">Ossi-moduulit</h2><span class="text-xs text-ink-muted">Macro shell · Ossi domain</span></div><div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3"><For each={OSSI_MODULES}>{(module) => <button class="rounded-lg border border-edge-muted bg-panel p-4 text-left transition-colors hover:bg-hover" onClick={() => module.id === 'sales' ? navigate('/ossi/sales') : module.id === 'customers' ? navigate('/ossi/crm') : module.id === 'reports' ? navigate('/ossi/reports') : module.id === 'assistant' ? navigate('/ossi/assistant') : undefined}><div class="flex items-center justify-between"><span class="font-medium">{module.label}</span><span class={`rounded-full px-2 py-1 text-[11px] ${module.status === 'mvp' ? 'bg-success-bg text-success-ink' : 'bg-page text-ink-muted'}`}>{module.status === 'mvp' ? 'Käytössä' : 'Suunnitteilla'}</span></div><p class="mt-2 text-xs text-ink-muted">{module.id === 'sales' ? 'Liidit, puhelut, seurannat ja tapaamiset.' : module.id === 'customers' ? 'Yritykset, henkilöt, tehtävät, muistiinpanot ja puhelut.' : module.id === 'reports' ? 'Pipeline, omistajat ja myöhästyneet seurannat.' : module.id === 'assistant' ? 'Read-only-kysymykset yrityksistä ja myynnistä.' : 'Ossi-operointijärjestelmän seuraava työtila.'}</p></button>}</For></div></section>
          </div>
        </ViewShell.Content>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});
