import { ViewShell } from '@app/components/view-shell';
import { useNavigate } from '@app/lib/split-router';
import { withAuth, usePageViewTracking } from '@components/app/split-layout/split-router/app-route-shell';
import { useUserId } from '@core/context/user';
import { useCurrentTeamQuery } from '@queries/team/teams';
import { For, Show, createEffect, createSignal, onMount, type JSXElement } from 'solid-js';
import { configureOssiIdentity, ossiCrmAdapter, type OssiConfiguration, type OssiTeamMember } from '../ossi-sales/adapter';

export const OssiSettingsRouteView = withAuth(() => {
  usePageViewTracking('ossi-settings');
  const navigate = useNavigate();
  const userId = useUserId();
  const team = useCurrentTeamQuery();
  const [configuration, setConfiguration] = createSignal<OssiConfiguration>();
  const [error, setError] = createSignal('');
  const [isAdmin, setIsAdmin] = createSignal(import.meta.env.VITE_OSSI_ROLE === 'admin');
  const [editing, setEditing] = createSignal(false);
  const [draftText, setDraftText] = createSignal('');
  const [saving, setSaving] = createSignal(false);
  const [saveMessage, setSaveMessage] = createSignal('');
  const [members, setMembers] = createSignal<OssiTeamMember[]>([]);
  const [newMember, setNewMember] = createSignal(false);
  const [memberSaving, setMemberSaving] = createSignal(false);
  const [memberDraft, setMemberDraft] = createSignal<{ user_id: string; display_name: string; email: string; role: OssiTeamMember['role'] }>({ user_id: '', display_name: '', email: '', role: 'sales' });

  const configureIdentity = () => {
    const currentTeam = team.isSuccess ? team.data : undefined;
    const member = currentTeam?.members.find((candidate) => candidate.user_id === userId());
    const teamRole = String(member?.role ?? '').toLowerCase();
    const admin = teamRole === 'admin' || teamRole === 'owner' || import.meta.env.VITE_OSSI_ROLE === 'admin';
    setIsAdmin(admin);
    configureOssiIdentity({
      userId: userId() ?? 'ossi-demo-user',
      ...(currentTeam?.team.id ? { organizationId: currentTeam.team.id } : {}),
      role: admin ? 'admin' : 'sales',
    });
  };

  createEffect(configureIdentity);

  onMount(async () => {
    try {
      const [model, roster] = await Promise.all([ossiCrmAdapter.getConfiguration(), ossiCrmAdapter.listTeamMembers()]);
      setConfiguration(model);
      setMembers(roster.members);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Ossi-asetuksia ei voitu ladata');
    }
  });

  const beginEdit = () => {
    const model = configuration();
    if (!model || !isAdmin()) return;
    setDraftText(JSON.stringify(model, null, 2));
    setSaveMessage('');
    setError('');
    setEditing(true);
  };

  const setMemberDraftField = (field: keyof ReturnType<typeof memberDraft>, value: string) => {
    setMemberDraft((current) => ({ ...current, [field]: value }));
  };

  const addTeamMember = async () => {
    if (!isAdmin() || memberSaving()) return;
    const draft = memberDraft();
    if (!draft.user_id.trim() || !draft.display_name.trim()) return;
    setMemberSaving(true);
    setError('');
    try {
      const result = await ossiCrmAdapter.createTeamMember({ ...draft, user_id: draft.user_id.trim(), display_name: draft.display_name.trim(), email: draft.email.trim() });
      setMembers((current) => [...current, result.member].sort((a, b) => a.display_name.localeCompare(b.display_name)));
      setMemberDraft({ user_id: '', display_name: '', email: '', role: 'sales' });
      setNewMember(false);
      setSaveMessage('Tiimin jäsen lisättiin.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Tiimin jäsentä ei voitu lisätä');
    } finally {
      setMemberSaving(false);
    }
  };

  const updateTeamMember = async (member: OssiTeamMember, patch: Partial<Pick<OssiTeamMember, 'role' | 'active'>>) => {
    if (!isAdmin() || memberSaving()) return;
    setMemberSaving(true);
    setError('');
    try {
      const result = await ossiCrmAdapter.updateTeamMember(member.user_id, patch);
      setMembers((current) => current.map((item) => item.user_id === member.user_id ? result.member : item));
      setSaveMessage('Tiimin jäsenen Ossi-rooli päivitettiin.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Tiimin jäsentä ei voitu päivittää');
    } finally {
      setMemberSaving(false);
    }
  };

  const saveConfiguration = async () => {
    if (!isAdmin() || saving()) return;
    setSaving(true);
    setSaveMessage('');
    setError('');
    try {
      const parsed = JSON.parse(draftText()) as Partial<OssiConfiguration>;
      setConfiguration(await ossiCrmAdapter.updateConfiguration(parsed));
      setEditing(false);
      setSaveMessage('Ossi-konfiguraatio tallennettiin tälle organisaatiolle.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Ossi-konfiguraatiota ei voitu tallentaa');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ViewShell.Root aside={false}>
      <ViewShell.Main class="relative bg-page text-ink">
        <ViewShell.TopBar class="h-auto min-h-12 flex-wrap gap-3 px-4 py-3 md:px-6">
          <div>
            <p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Panmentis / Ossi</p>
            <h1 class="text-lg font-semibold tracking-tight">Ossi-asetukset</h1>
          </div>
          <div class="ml-auto flex flex-wrap gap-2">
            <button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi')}>
              Command centre
            </button>
            <button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => navigate('/ossi/reports')}>
              Reports
            </button>
            <button class="rounded-full bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink shadow-button hover:bg-button-primary-hover" onClick={() => navigate('/ossi/sales')}>
              Avaa Sales
            </button>
          </div>
        </ViewShell.TopBar>
        <ViewShell.Content class="min-h-0 flex-1 overflow-auto p-4 md:p-6">
          <div class="mx-auto flex w-full max-w-6xl flex-col gap-5">
            <Show when={error()}>
              <div class="rounded-lg border border-failure/20 bg-failure-bg px-4 py-3 text-sm text-failure-ink">{error()}</div>
            </Show>
            <Show when={saveMessage()}>
              <div class="rounded-lg border border-success/20 bg-success-bg px-4 py-3 text-sm text-success-ink">{saveMessage()}</div>
            </Show>
            <Show when={configuration()} fallback={<div class="rounded-lg border border-edge-muted bg-panel p-8 text-center text-sm text-ink-muted">Ladataan Ossi-konfiguraatiota…</div>}>
              {(model) => (
                <>
                  <section class="rounded-lg border border-edge-muted bg-panel p-5">
                    <div class="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 class="font-semibold">Ossi-funktiot</h2><p class="mt-1 text-sm text-ink-muted">Viisi nimettyä toimintoa ja niiden julkaisukriteerit. {model().launch_definition}</p></div><span class="text-xs text-ink-muted">{model().functions.length} toimintoa</span></div>
                    <div class="grid gap-3 md:grid-cols-2"><For each={model().functions}>{(ossiFunction) => <div class="rounded-md border border-edge-muted bg-page p-3"><div class="flex items-start justify-between gap-3"><div class="font-medium">{ossiFunction.label}<div class="mt-0.5 text-xs text-ink-muted">{ossiFunction.key}</div></div><span class={`whitespace-nowrap rounded-full px-2 py-1 text-[11px] ${ossiFunction.status === 'mvp' ? 'bg-success-bg text-success-ink' : ossiFunction.status === 'partial' ? 'bg-warning-bg text-warning-ink' : 'bg-panel text-ink-muted'}`}>{ossiFunction.status === 'mvp' ? 'Käytössä' : ossiFunction.status === 'partial' ? 'Osittain käytössä' : 'Suunnitteilla'}</span></div><p class="mt-2 text-sm text-ink-muted">{ossiFunction.summary}</p><p class="mt-2 text-xs text-ink-muted">Valmius: {ossiFunction.launch_criteria}</p></div>}</For></div>
                  </section>
                  <section class="rounded-lg border border-edge-muted bg-panel p-5">
                    <div class="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <p class="text-xs font-medium uppercase tracking-wide text-ink-muted">Active business contract</p>
                        <h2 class="mt-1 text-xl font-semibold">{model().name}</h2>
                        <p class="mt-1 max-w-2xl text-sm text-ink-muted">Tämä näkymä näyttää, millä säännöillä Ossi toimii Panmentiksen sisäisenä CRM:nä. Muutokset tehdään ensin versionoituun konfiguraatioon, jotta koko myyntitiimi käyttää samaa mallia.</p>
                      </div>
                      <div class="flex flex-wrap items-center gap-2"><Show when={isAdmin()} fallback={<span class="rounded-full border border-edge-muted px-3 py-1.5 text-xs text-ink-muted">Vain admin voi muokata</span>}><button class="rounded-full border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={beginEdit}>Muokkaa JSON-konfiguraatiota</button></Show><span class="rounded-full border border-edge-muted px-3 py-1.5 text-xs text-ink-muted">Kontrakti {model().version}</span></div>
                    </div>
                  </section>

                  <Show when={editing()}>
                    <section class="rounded-lg border border-edge-muted bg-panel p-5">
                      <div class="mb-3"><h2 class="font-semibold">Muokkaa Ossi-konfiguraatiota</h2><p class="mt-1 text-sm text-ink-muted">Muokkaa vain liiketoimintasääntöjä. Palvelin validoi kentät, vaiheet, roolit ja sähköpostin turvarajat ennen tallennusta. Salaisuuksia ei voi tallentaa tähän.</p></div>
                      <textarea aria-label="Ossi JSON-konfiguraatio" value={draftText()} onInput={(event) => setDraftText(event.currentTarget.value)} class="min-h-[28rem] w-full rounded-md border border-edge-muted bg-page p-3 font-mono text-xs text-ink outline-none focus:border-edge-focus" spellcheck={false} />
                      <div class="mt-3 flex justify-end gap-2"><button class="rounded-md px-3 py-2 text-sm text-ink-muted hover:bg-hover" onClick={() => setEditing(false)}>Peruuta</button><button class="rounded-md bg-button-primary-bg px-4 py-2 text-sm font-medium text-button-primary-ink disabled:opacity-50" disabled={saving()} onClick={saveConfiguration}>{saving() ? 'Tallennetaan…' : 'Tallenna konfiguraatio'}</button></div>
                    </section>
                  </Show>

                  <section class="rounded-lg border border-edge-muted bg-panel p-5">
                    <div class="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 class="font-semibold">Tiimin jäsenet</h2><p class="mt-1 text-sm text-ink-muted">Ossi-rooli ohjaa CRM:n ja automaatioiden käyttöoikeuksia. Macro-identiteetti pysyy erillisenä kirjautumisen lähteenä.</p></div><Show when={isAdmin()}><button class="rounded-md border border-edge-muted px-3 py-1.5 text-sm text-ink-muted hover:bg-hover" onClick={() => setNewMember((value) => !value)}>{newMember() ? 'Peruuta' : '＋ Uusi jäsen'}</button></Show></div>
                    <Show when={newMember()}>
                      <form class="mb-4 grid gap-3 rounded-md border border-edge-muted bg-page p-4 md:grid-cols-4" onSubmit={(event) => { event.preventDefault(); void addTeamMember(); }}>
                        <input required aria-label="User ID" value={memberDraft().user_id} onInput={(event) => setMemberDraftField('user_id', event.currentTarget.value)} placeholder="User ID" class="h-9 rounded-md border border-edge-muted bg-panel px-2 text-sm outline-none focus:border-edge-focus" />
                        <input required aria-label="Nimi" value={memberDraft().display_name} onInput={(event) => setMemberDraftField('display_name', event.currentTarget.value)} placeholder="Nimi" class="h-9 rounded-md border border-edge-muted bg-panel px-2 text-sm outline-none focus:border-edge-focus" />
                        <input type="email" aria-label="Sähköposti" value={memberDraft().email} onInput={(event) => setMemberDraftField('email', event.currentTarget.value)} placeholder="Sähköposti" class="h-9 rounded-md border border-edge-muted bg-panel px-2 text-sm outline-none focus:border-edge-focus" />
                        <div class="flex gap-2"><select aria-label="Ossi-rooli" value={memberDraft().role} onChange={(event) => setMemberDraftField('role', event.currentTarget.value)} class="h-9 min-w-0 flex-1 rounded-md border border-edge-muted bg-panel px-2 text-sm outline-none focus:border-edge-focus"><option value="admin">Admin</option><option value="sales">Sales</option><option value="member">Member</option><option value="viewer">Viewer</option></select><button type="submit" disabled={memberSaving()} class="rounded-md bg-button-primary-bg px-3 text-sm text-button-primary-ink disabled:opacity-50">Lisää</button></div>
                      </form>
                    </Show>
                    <Show when={members().length > 0} fallback={<div class="rounded-md border border-dashed border-edge-muted p-5 text-sm text-ink-muted">Ossi-tiimiä ei ole vielä määritelty tässä organisaatiossa.</div>}>
                      <div class="divide-y divide-edge-muted"><For each={members()}>{(member) => <div class="flex flex-wrap items-center justify-between gap-3 py-3"><div><div class="text-sm font-medium">{member.display_name}</div><div class="mt-0.5 text-xs text-ink-muted">{member.email || member.user_id} · {member.active ? 'Aktiivinen' : 'Poistettu käytöstä'}</div></div><div class="flex items-center gap-2"><select aria-label={`${member.display_name} Ossi-rooli`} disabled={!isAdmin() || memberSaving()} value={member.role} onChange={(event) => void updateTeamMember(member, { role: event.currentTarget.value as OssiTeamMember['role'] })} class="h-9 rounded-md border border-edge-muted bg-page px-2 text-sm outline-none focus:border-edge-focus"><option value="admin">Admin</option><option value="sales">Sales</option><option value="member">Member</option><option value="viewer">Viewer</option></select><Show when={isAdmin()}><button disabled={memberSaving()} class="rounded-md border border-edge-muted px-2.5 py-1.5 text-xs text-ink-muted hover:bg-hover disabled:opacity-50" onClick={() => void updateTeamMember(member, { active: !Boolean(member.active) })}>{member.active ? 'Poista käytöstä' : 'Aktivoi'}</button></Show></div></div>}</For></div>
                    </Show>
                  </section>

                  <section class="rounded-lg border border-edge-muted bg-panel p-5">
                    <div class="mb-4 flex items-end justify-between gap-3">
                      <div><h2 class="font-semibold">Asiakaskentät</h2><p class="mt-1 text-sm text-ink-muted">Kentät, jotka näkyvät yrityksen tietueessa ja tuonnissa.</p></div>
                      <span class="text-xs text-ink-muted">{model().fields.length} kenttää</span>
                    </div>
                    <div class="overflow-x-auto">
                      <table class="w-full min-w-[720px] text-left text-sm">
                        <thead class="border-edge-muted border-b text-[11px] uppercase tracking-wide text-ink-muted"><tr><th class="pb-2 pr-4 font-medium">Kenttä</th><th class="pb-2 pr-4 font-medium">Tyyppi</th><th class="pb-2 pr-4 font-medium">Pakollinen</th><th class="pb-2 font-medium">Tarkoitus</th></tr></thead>
                        <tbody class="divide-y divide-edge-muted"><For each={model().fields}>{(field) => <tr><td class="py-3 pr-4 font-medium">{field.label}<div class="mt-0.5 text-xs text-ink-muted">{field.key}</div></td><td class="py-3 pr-4 text-ink-muted">{field.type}{field.options ? ` · ${field.options.length} vaihtoehtoa` : ''}</td><td class="py-3 pr-4 text-ink-muted">{field.required ? 'Kyllä' : 'Ei'}</td><td class="py-3 text-ink-muted">{field.purpose}</td></tr>}</For></tbody>
                      </table>
                    </div>
                  </section>

                  <section class="grid gap-5 lg:grid-cols-2">
                    <ConfigCard title="Myyntivaiheet" caption="Pipeline ja seurannan oletusrytmi.">
                      <div class="space-y-2"><For each={model().stages}>{(stage) => <div class="flex items-center justify-between gap-3 rounded-md border border-edge-muted bg-page px-3 py-2 text-sm"><span>{stage.label}</span><span class="text-xs text-ink-muted">{stage.terminal ? `${stage.terminal} · ` : ''}{stage.follow_up_days === 0 ? 'ei seurantaa' : `${stage.follow_up_days} pv`}</span></div>}</For></div>
                    </ConfigCard>
                    <ConfigCard title="Follow-up-säännöt" caption="Automaation ehdot ja vastuuhenkilö.">
                      <div class="space-y-3"><For each={model().follow_up_rules}>{(rule) => <div class="border-edge-muted border-b pb-3 last:border-0 last:pb-0"><div class="flex items-center justify-between gap-3 text-sm font-medium"><span>{rule.key}</span><span class="text-xs font-normal text-ink-muted">{rule.owner}</span></div><p class="mt-1 text-xs text-ink-muted">{rule.when}</p><p class="mt-1 text-sm">{rule.action}</p></div>}</For></div>
                    </ConfigCard>
                    <ConfigCard title="Roolit ja oikeudet" caption="Ossi API:n käyttöoikeusmalli.">
                      <div class="space-y-3"><For each={Object.entries(model().roles)}>{([role, definition]) => <div class="rounded-md border border-edge-muted bg-page p-3"><div class="flex items-center justify-between gap-3"><span class="font-medium">{definition.label}</span><span class="text-xs text-ink-muted">{role}</span></div><div class="mt-2 flex flex-wrap gap-1.5"><For each={definition.permissions}>{(permission) => <span class="rounded-full border border-edge-muted px-2 py-1 text-[11px] text-ink-muted">{permission}</span>}</For></div></div>}</For></div>
                    </ConfigCard>
                    <ConfigCard title="Raportit" caption="Mitä Ossi raportoi myynnille.">
                      <div class="space-y-2"><For each={model().reports}>{(report) => <div class="rounded-md border border-edge-muted bg-page p-3"><div class="font-medium text-sm">{report.label}</div><div class="mt-1 text-xs text-ink-muted">{report.definition}</div></div>}</For></div>
                    </ConfigCard>
                  </section>

                  <section class="grid gap-5 lg:grid-cols-2">
                    <ConfigCard title="Notion-tuonti" caption="Tuonnin sarakekartta ennen Notion-tilauksen päättymistä.">
                      <div class="grid gap-2 sm:grid-cols-2"><For each={Object.entries(model().notion_column_map)}>{([source, target]) => <div class="flex items-center justify-between gap-3 rounded-md border border-edge-muted bg-page px-3 py-2 text-sm"><span class="text-ink-muted">{source}</span><span class="font-medium">→ {target}</span></div>}</For></div>
                    </ConfigCard>
                    <ConfigCard title="Assistant ja sähköpostit" caption="Turvarajat automaatiolle.">
                      <div class="mb-4 space-y-2"><For each={model().agent_instructions}>{(instruction) => <div class="flex gap-2 text-sm"><span class="text-accent">•</span><span>{instruction}</span></div>}</For></div>
                      <div class="border-edge-muted border-t pt-4"><div class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-muted">Email approval</div><div class="grid gap-2 text-sm"><KeyValue label="Luonnos oletuksena" value={model().email_approval.draft_by_default ? 'Kyllä' : 'Ei'} /><KeyValue label="Hyväksyntä ennen lähetystä" value={model().email_approval.send_requires_explicit_approval ? 'Pakollinen' : 'Ei'} /><KeyValue label="Sallittuja hyväksyjiä" value={model().email_approval.permitted_approvers.join(', ')} /><KeyValue label="Automaattinen lähetys" value={model().email_approval.automatic_sending ? 'Sallittu' : 'Pois käytöstä'} /></div></div>
                    </ConfigCard>
                  </section>
                </>
              )}
            </Show>
          </div>
        </ViewShell.Content>
      </ViewShell.Main>
    </ViewShell.Root>
  );
});

function ConfigCard(props: { title: string; caption: string; children: JSXElement }) {
  return <section class="rounded-lg border border-edge-muted bg-panel p-5"><div class="mb-4"><h2 class="font-semibold">{props.title}</h2><p class="mt-1 text-sm text-ink-muted">{props.caption}</p></div>{props.children}</section>;
}

function KeyValue(props: { label: string; value: string }) {
  return <div class="flex items-center justify-between gap-3"><span class="text-ink-muted">{props.label}</span><span class="text-right font-medium">{props.value}</span></div>;
}
