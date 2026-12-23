import { For, Show, createSignal } from 'solid-js';

export const routes = {
  Home:'home', CRM:'crm', Prospektit:'prospects', Yritykset:'companies',
  Henkilöt:'people', Soitot:'calls', Seurannat:'follow-ups', Myyntiputki:'pipeline',
  Pilotit:'pilots', Raportit:'reports', Tiimi:'team',
} as const;
export type View = keyof typeof routes;
const views = Object.keys(routes) as View[];
const children = views.filter(v=>!['Home','CRM','Tiimi'].includes(v));

export function readRoute():View {
  if (location.pathname.replace(/\/$/,'').endsWith('/crm')) {
    return views.find(v=>routes[v]===location.hash.slice(1)) ?? 'CRM';
  }
  return 'Home';
}
export function pathFor(v:View) {
  return v==='Home'?'/app/ossi/home':'/app/ossi/crm'+(v==='CRM'?'':'#'+routes[v]);
}

type Props = {
  view: View; admin:boolean; go:(v:View)=>void; label:(v:View)=>string;
  tx:(fi:string,en:string)=>string;
};
export function WorkspaceNav(p:Props){
  const key='ossi-nav-closed';
  const [expanded,setExpanded]=createSignal(localStorage.getItem(key)!=='1');
  function expand(next:boolean){
    if(next===expanded()) return;
    setExpanded(next);
    try { if(next) localStorage.removeItem(key); else localStorage.setItem(key,'1'); }
    catch { /* Navigation still works without persistent storage. */ }
  }
  function link(v:View,icon?:string){
    return <button class="home-link" aria-current={p.view===v?'page':undefined}
      classList={{active:p.view===v}} onClick={()=>{if(v==='CRM')expand(true);p.go(v)}}>
      <Show when={icon}><svg aria-hidden="true" viewBox="0 0 24 24"><path d={icon}/></svg></Show>
      {p.label(v)}
    </button>
  }
  return <nav aria-label={p.tx('Työtila','Workspace')}>
    {link('Home','M3 10 12 3l9 7v10H15v-7H9v7H3Z')}
    <div class="home-row">
      {link('CRM','M3 21V5l12-2v18M15 10h6v11H2M7 9h1m3 0h1m-5 5h1m3 0h1')}
      <button class="page-toggle" aria-controls="home-pages" aria-expanded={expanded()}
        aria-label={expanded()?p.tx('Piilota CRM-sivut','Collapse CRM pages'):p.tx('Näytä CRM-sivut','Expand CRM pages')}
        onClick={()=>expand(!expanded())}>
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg>
      </button>
    </div>
    <div id="home-pages" hidden={!expanded()}><For each={children}>{v=>link(v)}</For></div>
    <Show when={p.admin}><div class="workspace-settings">
      <small>{p.tx('Asetukset','Settings')}</small>
      {link('Tiimi','M3 21v-2a6 6 0 0 1 12 0v2M9 10a4 4 0 1 0 0-8 4 4 0 1 0 0 8M16 4a4 4 0 0 1 0 7m1 3q5 1 5 7')}
    </div></Show>
  </nav>;
}
