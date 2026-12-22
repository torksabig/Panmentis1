import { ViewShell } from '@app/components/view-shell';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { useNavigate } from '@app/lib/split-router';
import { ossiSalesRoute } from '@app/routes/routes';
import { For, Show, createSignal, onMount } from 'solid-js';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { configureOssiIdentity, ossiCrmAdapter, type AssistantResponse } from '../ossi-sales/adapter';
import { ossiSalesSearchFor } from '../ossi-sales/route-search';

type Message = { role: 'user' | 'assistant'; text: string; response?: AssistantResponse };

const quickQuestions = [
  'Miten myyntiputki jakautuu?',
  'Mitä seurantoja on myöhässä?',
  'Kenen vastuulla yritykset ovat?',
];

export const OssiAssistantRouteView = withAuth(() => {
  usePageViewTracking('ossi-assistant');
  const navigate = useNavigate();
  const openCustomerInSales = (customerId: string) =>
    navigate({ route: ossiSalesRoute }, { search: ossiSalesSearchFor(customerId) });
  const userId = useUserId();
  const team = useCurrentTeamQuery();
  const [question, setQuestion] = createSignal('');
  const [messages, setMessages] = createSignal<Message[]>([]);
  const [loading, setLoading] = createSignal(false);
  const [error, setError] = createSignal('');

  onMount(() => {
    const currentTeam = team.isSuccess ? team.data : undefined;
    const member = currentTeam?.members.find((candidate) => candidate.user_id === userId());
    const teamRole = String(member?.role ?? '').toLowerCase();
    configureOssiIdentity({
      userId: userId() ?? 'ossi-demo-user',
      ...(currentTeam?.team.id ? { organizationId: currentTeam.team.id } : {}),
      role: teamRole === 'admin' || teamRole === 'owner' ? 'admin' : 'sales',
    });
  });

  const ask = async (value = question()) => {
    const prompt = value.trim();
    if (!prompt || loading()) return;
    setQuestion('');
    setError('');
    setMessages((items) => [...items, { role: 'user', text: prompt }]);
    setLoading(true);
    try {
      const response = await ossiCrmAdapter.askAssistant(prompt);
      setMessages((items) => [...items, { role: 'assistant', text: response.answer, response }]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Assistant ei vastannut');
    } finally {
      setLoading(false);
    }
  };

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div><p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Panmentis / Ossi</p><h1 class="text-lg font-semibold tracking-tight">Ossi Assistant</h1></div>
          <div class="ml-auto flex gap-2"><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi/reports')}>Reports</button><button class="rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover" onClick={() => navigate('/ossi/sales')}>Avaa Sales</button></div>
        </ViewShell.TopBar>
        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6"><div class="mx-auto flex w-full max-w-3xl flex-col gap-5">
          <div class="rounded-lg border border-edge-muted bg-panel p-5"><h2 class="text-base font-semibold">Kysy Ossi:lta yrityksistä ja myynnistä</h2><p class="mt-1 text-sm text-ink-muted">Assistant lukee Ossi CRM:n nykyisen tilan. Se ei tee muutoksia eikä lähetä viestejä.</p><div class="mt-4 flex flex-wrap gap-2">{quickQuestions.map((prompt) => <button class="rounded-full border border-edge-muted px-3 py-1.5 text-xs text-ink-muted hover:bg-hover" onClick={() => ask(prompt)}>{prompt}</button>)}</div></div>
          <Show when={error()}><div class="rounded-lg border border-failure/20 bg-failure-bg px-4 py-3 text-sm text-failure-ink">{error()}</div></Show>
          <div class="space-y-3"><For each={messages()}>{(message) => <div class={`rounded-lg border border-edge-muted p-4 ${message.role === 'user' ? 'ml-8 bg-panel' : 'mr-8 bg-page'}`}><div class="mb-1 text-[11px] font-medium uppercase tracking-wide text-ink-muted">{message.role === 'user' ? 'Sinä' : 'Ossi'}</div><p class="whitespace-pre-wrap text-sm">{message.text}</p><Show when={message.response && message.response.sources.length > 0}><div class="mt-3 space-y-1 border-edge-muted border-t pt-3"><div class="text-[11px] uppercase tracking-wide text-ink-muted">Lähteet</div><For each={message.response!.sources}>{(source) => <button class="block text-left text-xs text-accent hover:underline" onClick={() => openCustomerInSales(source.id)}>{source.name} · {source.stage}</button>}</For></div></Show><Show when={message.response && message.response.suggestions.length > 0}><div class="mt-3 flex flex-wrap gap-2"><For each={message.response!.suggestions.slice(0, 3)}>{(suggestion) => <button class="rounded-full border border-edge-muted px-2.5 py-1 text-[11px] text-ink-muted hover:bg-hover" onClick={() => ask(suggestion)}>{suggestion}</button>}</For></div></Show></div>}</For><Show when={messages().length === 0}><div class="rounded-lg border border-dashed border-edge-muted p-10 text-center text-sm text-ink-muted">Aloita kysymällä esimerkiksi: “Miten myyntiputki jakautuu?”</div></Show><Show when={loading()}><div class="rounded-lg border border-edge-muted bg-page p-4 text-sm text-ink-muted">Ossi muodostaa vastausta…</div></Show></div>
          <form class="flex gap-2" onSubmit={(event) => { event.preventDefault(); void ask(); }}><input aria-label="Kysy Ossi Assistantilta" value={question()} onInput={(event) => setQuestion(event.currentTarget.value)} placeholder="Kysy yrityksistä, myyntiputkesta tai seurannoista" class="h-11 min-w-0 flex-1 rounded-md border border-edge-muted bg-panel px-3 text-sm outline-none focus:border-edge-focus" /><button type="submit" disabled={loading() || !question().trim()} class="rounded-md bg-button-primary-bg px-4 text-sm font-medium text-button-primary-ink disabled:opacity-50">Kysy</button></form>
        </div></ViewShell.Content>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});
