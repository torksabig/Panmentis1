import { createTaskReplay } from './TaskReplay';
import { For, Show, createMemo, createSignal } from 'solid-js';
import { createFollowUp, completeFollowUp, saveWork, getWork, archiveTask, restoreTask, type Customer, type WorkspaceData, type Work, type Priority } from './api';
import { routes, type View } from './Workspace';

type Translate=(fi:string,en:string)=>string;
export type Entry={id:string;title:string;owner:string;due:string;mine:boolean;done:boolean;customer?:Customer;work?:Work};

export function entries(data:WorkspaceData,customers:Customer[],name:string):Entry[]{
  const rows:Entry[]=data.tasks.filter(t=>!t.archived).map(w=>({
    id:w.id,title:w.title,work:w,owner:data.people[w.owner_id]||w.owner_id,
    due:w.due_date,mine:w.owner_id===data.me,done:!!w.completed
  }));
  for(const customer of customers){
    for(const task of customer.tasks){
      if(task.status!=='Avoin') continue;
      const ownerId = task.owner || customer.owner;
      const candidates = Object.prototype.hasOwnProperty.call(data.people, ownerId)
        ? [ownerId]
        : Object.keys(data.people).filter(id => data.people[id] === ownerId);
      rows.push({id: task.id, title: task.title, customer, owner: ownerId, due: task.due_date, mine: !!ownerId && candidates.length === 1 && candidates[0] === data.me, done: false});
    }
  }
  return rows.sort((a,b)=>(a.due||'9999').localeCompare(b.due||'9999'));
}


export function WorkList(p:{
  data:WorkspaceData;rows:Entry[];customers:Customer[];day:string;tx:Translate;
  inbox:boolean;editable:boolean;reload:()=>Promise<void>;open:(e:Entry)=>void;
  selected:string;clear:()=>void;
}){
  const t=p.tx;
  const [filter,setFilter]=createSignal('open');
  const [query,setQuery]=createSignal('');
  const [busy,setBusy]=createSignal(false);
  const [failed,setFailed]=createSignal(false);
  const [creating,setCreating]=createSignal(false);
  const [showArchived,setShowArchived]=createSignal(false);
  const [archivedRows,setArchivedRows]=createSignal<Work[]>([]);
  async function loadArchived(){
    const data=await getWork(true);
    setArchivedRows(data.tasks.filter(w=>w.archived));
  }
  async function toggleArchived(){
    if(showArchived()){
      setShowArchived(false);
      return;
    }
    try{
      await loadArchived();
      setShowArchived(true);
    }catch{
      setFailed(true);
    }
  }
  const [linked,setLinked]=createSignal(false);
  const taskReplay = createTaskReplay();
  const levels:Priority[]=['low','normal','high','urgent'];
  const priorityName=(level:Priority)=>({
    low:t('Matala','Low'),normal:t('Normaali','Normal'),high:t('Korkea','High'),urgent:t('Kiireellinen','Urgent')
  })[level];
  const prioritySelect=(level:Priority)=><label>{t('Prioriteetti','Priority')}
    <select name="priority"><For each={levels}>{v=><option value={v} selected={level===v}>{priorityName(v)}</option>}</For></select>
  </label>;
  const badge=(level:Priority)=><span class="priority-tag" data-level={level}>{priorityName(level)}</span>;
  const [inboxPeriod,setInboxPeriod]=createSignal('all');
  const inboxPeriods=['all','late','today','upcoming'] as const;

  const periodLabel=(period:typeof inboxPeriods[number])=>({
    all:t('Kaikki','All assigned'),
    late:t('Myöhässä','Overdue'),
    today:t('Tänään','Today'),
    upcoming:t('Tulevat','Upcoming')
  })[period];

  const matchesPeriod=(e:Entry,period:string)=>{
    if(period==='late') return !!e.due && e.due<p.day;
    if(period==='today') return e.due===p.day;
    if(period==='upcoming') return !!e.due && e.due>p.day;
    return true;
  };

  const inboxCount=(period:string)=>p.rows.filter(e=>
    e.mine && !e.done && matchesPeriod(e,period) &&
    [e.title,e.owner,e.customer?.name].join(' ')
      .toLowerCase().includes(query().trim().toLowerCase())
  ).length;

  const shown=createMemo(()=>p.rows.filter(e=>{
    if(p.inbox && (!e.mine || e.done)) return false;
    if(p.selected) return e.id===p.selected;
    if(p.inbox && !matchesPeriod(e,inboxPeriod())) return false;
    if(filter()==='mine' && !e.mine) return false;
    if(filter()==='late' && !(e.due && e.due<p.day)) return false;
    if(e.done!==(filter()==='done')) return false;
    const searchText=[e.title,e.owner,e.customer?.name].join(' ').toLowerCase();
    return searchText.includes(query().trim().toLowerCase());
  }));
  const archivedTasks=archivedRows;
  const shownArchived=createMemo(()=>archivedTasks().filter(e=>{
    const searchText=[e.title,p.data.people[e.owner_id]||e.owner_id].join(' ').toLowerCase();
    return searchText.includes(query().trim().toLowerCase());
  }));
  async function submit(action:()=>Promise<unknown>){
    if(busy()) return;
    setBusy(true);setFailed(false);
    try {await action();setCreating(false);p.clear();await p.reload();}
    catch {setFailed(true);}
    finally {setBusy(false);}
  }
  function create(event:SubmitEvent){
    event.preventDefault();
    const form=new FormData(event.currentTarget as HTMLFormElement);
    const title=String(form.get('title')).trim(), due_date=String(form.get('due'));
    const owner_id=String(form.get('owner')),company=String(form.get('company'));
    const priority=String(form.get('priority')||'normal') as Priority;
    if(!title){setFailed(true);return;}
    void submit(() => company ? createFollowUp(company, {title, due_date, owner: owner_id}) : saveWork({ title, due_date, owner_id, priority, request_id: taskReplay.keyFor({ title, due_date, owner_id, priority }) }).then(result => { taskReplay.clear(); return result; }));
  }
  const ownerSelect=(id:string)=><label>{t('Vastuuhenkilö','Assignee')}
    <select required name="owner"><For each={Object.entries(p.data.people)}>{([key,name])=>
      <option selected={id===key} value={key}>{name}</option>}</For></select>
  </label>;
  return <section class="work-page">
    <Show when={p.inbox}>
      <div class="work-controls" role="group"
        aria-label={t('Saapuneiden suodatus','Inbox filters')}>
        <For each={inboxPeriods}>{period=>
          <button aria-pressed={inboxPeriod()===period}
            classList={{primary:inboxPeriod()===period}}
            onClick={()=>setInboxPeriod(period)}>
            {periodLabel(period)} · {inboxCount(period)}
          </button>
        }</For>
      </div>
    </Show>
    <Show when={p.inbox}><p>{t('Sinulle osoitetut avoimet tehtävät ja seurannat.','Open tasks and follow-ups assigned to you.')}</p></Show>
    <div class="work-controls">
      <Show when={!p.selected} fallback={<button onClick={p.clear}>{t('Kaikki tehtävät','All tasks')}</button>}>
        <input type="search" aria-label={t('Hae tehtäviä','Search tasks')} placeholder={t('Hae tehtäviä','Search tasks')} value={query()} onInput={e=>setQuery(e.currentTarget.value)}/>
        <select aria-label={t('Suodatin','Filter')} value={filter()} onChange={e=>setFilter(e.currentTarget.value)}>
          <option value="open">{t('Avoimet','Open')}</option>
          <Show when={!p.inbox}><option value="mine">{t('Omat','Mine')}</option></Show>
          <option value="late">{t('Myöhässä','Overdue')}</option>
          <Show when={!p.inbox}><option value="done">{t('Valmiit työtilan tehtävät','Completed workspace tasks')}</option></Show>
        </select>
      </Show>
      <button disabled={busy()} onClick={()=>void p.reload()}>{t('Päivitä','Refresh')}</button>
      <Show when={!p.inbox && p.editable}><button class="primary" onClick={()=>{if (busy()) return; taskReplay.clear();setLinked(false);setCreating(!creating())}}>{creating()?t('Peruuta','Cancel'):t('＋ Uusi tehtävä','＋ New task')}</button></Show>
      <Show when={!p.inbox}><button disabled={busy()} onClick={()=>void toggleArchived()}>
        {showArchived()?t('Piilota arkistoidut','Hide archived'):t('Näytä arkistoidut','Show archived')}
      </button></Show>
    </div>
    <Show when={creating() && !p.inbox}><form class="work-form" onSubmit={create}>
      <label>{t('Tehtävä','Task title')}<input name="title" required maxlength={240}/></label>
      <label>{t('Yritys','Company')}<select name="company" onChange={e=>setLinked(!!e.currentTarget.value)}><option value="">{t('Ei yritystä','No company')}</option>
        <For each={p.customers}>{c=><option value={c.id}>{c.name}</option>}</For></select></label>
      {ownerSelect(p.data.me)}
      <Show when={!linked()}>{prioritySelect('normal')}</Show>
      <label>{t('Määräpäivä','Due date')}<input type="date" name="due" required value={p.day}/></label>
      <button disabled={busy()} class="primary">{t('Luo tehtävä','Create task')}</button>
    </form></Show>
    <Show when={failed()}><p role="alert">{t('Tallennus epäonnistui. Tarkista tiedot tai päivitä lista.','Save failed. Check the fields or refresh the list.')}</p></Show>
    <div class="daily-work">
      <Show when={!shown().length && !showArchived()}><p>{t('Ei tehtäviä tässä näkymässä.','No tasks in this view.')}</p></Show>
      <For each={shown()}>{e=>{
        const [edit,setEdit]=createSignal(false);
        return <article>
          <div class="work-line">
            <Show when={p.editable}><button class="finish-work" disabled={busy()} aria-label={(e.done?t('Avaa uudelleen','Reopen'):t('Merkitse valmiiksi','Complete'))+' '+e.title}
              onClick={()=>submit(()=>e.customer?completeFollowUp(e.customer.id,e.id):saveWork({...e.work!,completed:e.done?0:1}))}>{e.done?'✓':'○'}</button></Show>
            <button class="daily-task" disabled={!e.customer&&!p.editable} onClick={()=>e.customer?p.open(e):setEdit(!edit())}>
              <span><strong>{e.title}{e.work?.priority&&badge(e.work.priority)}</strong><small>{e.customer?.name||t('Työtila','Workspace')} · {e.owner||'—'}</small></span>
              <time classList={{overdue:!!e.due && !e.done && e.due<p.day}}>{e.due||'—'}</time>
            </button>
            <Show when={p.editable&&e.work&&!e.work.archived}>
              <button disabled={busy()} aria-label={t('Arkistoi','Archive')+' '+e.title}
                onClick={(ev)=>{ev.stopPropagation();void submit(async()=>{
      await archiveTask(e.id,e.work!.version);
      if(showArchived()) await loadArchived();
    })}}>{t('Arkistoi','Archive')}</button>
            </Show>
          </div>
          <Show when={edit() && e.work}>{w=><form class="work-form" onSubmit={event=>{
            event.preventDefault();const form=new FormData(event.currentTarget);
            void submit(()=>saveWork({...w(),owner_id:String(form.get('owner')),due_date:String(form.get('due')),priority:(String(form.get('priority'))||'normal') as Priority}));
          }}>{ownerSelect(w().owner_id)}{prioritySelect(w().priority)}<label>{t('Määräpäivä','Due date')}<input required type="date" name="due" value={e.due}/></label>
            <button disabled={busy()}>{t('Tallenna','Save')}</button></form>}</Show>
        </article>
      }}</For>
    </div>
    <Show when={showArchived()}>
      <h3>{t('Arkistoidut tehtävät','Archived tasks')}</h3>
      <div class="daily-work">
        <Show when={!shownArchived().length}><p>{t('Ei arkistoituja tehtäviä.','No archived tasks.')}</p></Show>
        <For each={shownArchived()}>{e=><article>
          <div class="work-line">
            <button class="daily-task" disabled>
              <span><strong>{e.title}{badge(e.priority)}</strong><small>{t('Työtila','Workspace')} · {p.data.people[e.owner_id]||e.owner_id}</small></span>
              <time>{e.due_date||'—'}</time>
            </button>
            <Show when={p.editable}><button disabled={busy()} aria-label={t('Palauta arkistosta','Restore')+' '+e.title}
              onClick={()=>void submit(async()=>{
      await restoreTask(e.id,e.version);
      await loadArchived();
    })}>{t('Palauta','Restore')}</button></Show>
          </div>
        </article>}</For>
      </div>
    </Show>
  </section>
}

export function SearchDialog(p:{tx:Translate;label:(v:View)=>string;admin:boolean;assistant: boolean;customers:Customer[];rows:Entry[];
  go:(v:View)=>void;open:(e:Entry)=>void;company:(c:Customer)=>void;close:()=>void}){
  const t=p.tx;
  const [q,setQ]=createSignal('');
  const [index,setIndex]=createSignal(0);
  let dialog!:HTMLDialogElement;

  const normalize=(s:string)=>s.normalize('NFKD')
    .replace(/[\u0300-\u036f]/g,'').toLowerCase().trim().replace(/\s+/g,' ');

  const results=createMemo(()=>{
    const query=normalize(q());
    const terms=query.split(' ').filter(Boolean);
    const items:{name:string;detail:string;run:()=>void;score:number}[]=[];

    function add(name:string,detail:string,run:()=>void,extra=''){
      const title=normalize(name);
      const other=normalize(detail+' '+extra);
      const combined=title+' '+other;
      if(!terms.every(term=>combined.includes(term))) return;

      const score=!query?0:
        title===query?0:
        title.startsWith(query)?1:
        title.split(' ').some(word=>word.startsWith(query))?2:
        title.includes(query)?3:
        terms.every(term=>title.includes(term))?4:5;

      items.push({name,detail,run,score});
    }

    for(const v of Object.keys(routes) as View[]){
      if((v !== 'Tiimi' || p.admin) && (v !== 'Intelligence' || p.assistant))
        add(p.label(v),t('Sivu','Page'),()=>p.go(v));
    }

    for(const c of p.customers){
      add(c.name,t('Yritys','Company'),()=>p.company(c),c.domain||'');
      for(const person of c.contacts)
        add(person.name,c.name,()=>p.company(c),
          [person.email,person.phone].join(' '));
    }

    for(const e of p.rows){
      if(e.work?.archived) continue;
      add(e.title,e.customer?.name||t('Tehtävä','Task'),
        ()=>p.open(e),e.owner);
    }

    return items.sort((a,b)=>a.score-b.score).slice(0,40);
  });

  function pick(i:number){
    const hit=results()[i];
    if(hit){dialog.close();hit.run();}
  }

  function move(direction:number){
    const n=results().length;
    if(!n) return;
    const next=(index()+direction+n)%n;
    setIndex(next);
    dialog.querySelectorAll('.daily-task')[next]?.scrollIntoView({block:'nearest'});
  }

  return <dialog class="work-search" aria-label={t('Haku','Search')}
    ref={el=>{dialog=el;queueMicrotask(()=>el.isConnected&&el.showModal())}}
    onClose={p.close} onClick={e=>{if(e.target===dialog)dialog.close()}}>
    <div><header>
      <input autofocus type="search" role="combobox" aria-expanded="true"
        aria-controls="workspace-search-results"
        aria-activedescendant={results().length?'workspace-result-'+index():undefined}
        aria-label={t('Hae työtilasta','Search workspace')}
        placeholder={t('Hae työtilasta','Search workspace')}
        value={q()} onInput={e=>{setIndex(0);setQ(e.currentTarget.value)}}
        onKeyDown={e=>{
          if(e.key==='Escape'){
            e.preventDefault();
            e.stopPropagation();
            dialog.close();
            return;
          }
          if(e.key==='Enter'){e.preventDefault();pick(index());}
          if(e.key==='ArrowDown'||e.key==='ArrowUp'){
            e.preventDefault();move(e.key==='ArrowDown'?1:-1);
          }
        }}/>
      <button aria-label={t('Sulje','Close')} onClick={()=>dialog.close()}>×</button>
    </header>
    <Show when={!results().length}><p>{t('Ei tuloksia','No results')}</p></Show>
    <div id="workspace-search-results" role="listbox" aria-label={t('Hakutulokset','Search results')}>
      <For each={results()}>{(hit,i)=><button class="daily-task" role="option"
        id={'workspace-result-'+i()} aria-selected={index()===i()} tabIndex={-1}
        classList={{active:index()===i()}} onClick={()=>pick(i())}>
        <strong>{hit.name}</strong><small>{hit.detail}</small>
      </button>}</For>
    </div>
    </div>
  </dialog>;
}
