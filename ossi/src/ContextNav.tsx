import { For, createMemo, Show } from 'solid-js';

type View = 'Home' | 'Inbox' | 'Tasks' | 'CRM' | 'Prospektit' | 'Yritykset' | 'Henkilöt' | 'Soitot' | 'Seurannat' | 'Myyntiputki' | 'Pilotit' | 'Raportit' | 'Tiimi' | 'Intelligence';

interface ContextNavProps {
  view: View;
  admin: boolean;
  assistant: boolean;
  go: (v: View) => void;
  label: (v: View) => string;
  tx: (fi: string, en: string) => string;
  search: () => void;
}

export default function ContextNav(props: ContextNavProps) {
  const crm: View[] = ['CRM', 'Prospektit', 'Yritykset', 'Henkilöt', 'Soitot', 'Seurannat', 'Myyntiputki', 'Pilotit', 'Raportit'];
  const routes = createMemo<View[]>(() =>
    crm.includes(props.view)
      ? crm
      : props.view === 'Tasks' || props.view === 'Inbox'
        ? ['Inbox', 'Tasks']
        : props.view === 'Tiimi'
          ? (props.admin ? ['Tiimi'] : [])
          : props.view === 'Intelligence'
            ? (props.assistant ? ['Intelligence'] : [])
            : ['Home', 'Inbox', 'Tasks']
  );

  const section = () => crm.includes(props.view) ? 'CRM' : props.view === 'Tasks' || props.view === 'Inbox' ? props.tx('Tehtävät','Tasks') : props.view === 'Tiimi' ? props.tx('Asetukset','Settings') : props.view === 'Intelligence' ? props.tx('Älykkyys','Intelligence') : props.tx('Työtila','Workspace');

  return (
    <nav class="os-context-nav" aria-label={props.tx('Osion valikko', 'Section navigation')}>
      <div class="os-context-header">
        {section()}
      </div>
      <For each={routes()}>
        {(route) => (
          <button
            type="button"
            class="os-context-link"
            classList={{ active: route === props.view }}
            aria-current={route === props.view ? 'page' : undefined}
            onClick={() => props.go(route)}
          >
            {props.label(route)}
          </button>
        )}
      </For>
      <button type="button" class="os-context-search" onClick={props.search}>
        {props.tx('Hae osiosta', 'Search workspace')}
      </button>
    <Show when={props.view === 'Intelligence' && props.assistant}><div id="ossi-intel-history-target" /></Show>
    </nav>
  );
}
