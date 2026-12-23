import { For, Show, createMemo, createSignal } from 'solid-js';
import { createFollowUp, completeFollowUp, saveWork, type Customer, type WorkspaceData, type Work } from './api';
import { routes, type View } from './Workspace';

type Translate=(fi:string,en:string)=>string;
export type Entry={id:string;title:string;owner:string;due:string;mine:boolean;done:boolean;customer?:Customer;work?:Work};

export function entries(data:WorkspaceData,customers:Customer[],name:string):Entry[]{
  const rows:Entry[]=data.tasks.map(w=>({
    id:w.id,title:w.title,work:w,owner:data.people[w.owner_id]||w.owner_id,
    due:w.due_date,mine:w.owner_id===data.me,done:!!w.completed
  }));
  for(const customer of customers){
    for(const task of customer.tasks){
      if(task.status!=='Avoin') continue;
      const owner=task.owner||customer.owner;
      rows.push({id:task.id,title:task.title,customer,owner,due:task.due_date,
        mine:!!owner && (owner===name || owner===data.me),done:false});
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
  const shown=createMemo(()=>p.rows.filter(e=>{
    if(p.selected) return e.id===p.selected;
    if(p.inbox && !e.mine) return false;
    if(filter()==='mine' && !e.mine) return false;
    if(filter()==='late' && !(e.due && e.due<p.day)) return false;
    if(e.done!==(filter()==='done')) return false;
    return [e.title,e.owner,e.customer?.name].join(' ').toLowerCase().includes(query().trim().toLowerCase());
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
    if(!title){setFailed(true);return;}
    void submit(()=>company?createFollowUp(company,{title,due_date,owner:p.data.people[owner_id]}):saveWork({title,due_date,owner_id}));
  }
  const ownerSelect=(id:string)=><label>{t('Vastuuhenkilö','Assignee')}
    <select required name="owner"><For each={Object.entries(p.data.people)}>{([key,name])=>
      <option selected={id===key} value={key}>{name}</option>}</For></select>
  </label>;
  return <section class="work-page">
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
      <Show when={!p.inbox && p.editable}><button class="primary" onClick={()=>setCreating(!creating())}>{creating()?t('Peruuta','Cancel'):t('＋ Uusi tehtävä','＋ New task')}</button></Show>
    </div>
    <Show when={creating() && !p.inbox}><form class="work-form" onSubmit={create}>
      <label>{t('Tehtävä','Task title')}<input name="title" required maxlength={240}/></label>
      <label>{t('Yritys','Company')}<select name="company"><option value="">{t('Ei yritystä','No company')}</option>
        <For each={p.customers}>{c=><option value={c.id}>{c.name}</option>}</For></select></label>
      {ownerSelect(p.data.me)}
      <label>{t('Määräpäivä','Due date')}<input type="date" name="due" required value={p.day}/></label>
      <button disabled={busy()} class="primary">{t('Luo tehtävä','Create task')}</button>
    </form></Show>
    <Show when={failed()}><p role="alert">{t('Tallennus epäonnistui. Tarkista tiedot tai päivitä lista.','Save failed. Check the fields or refresh the list.')}</p></Show>
    <div class="daily-work">
      <Show when={!shown().length}><p>{t('Ei tehtäviä tässä näkymässä.','No tasks in this view.')}</p></Show>
      <For each={shown()}>{e=>{
        const [edit,setEdit]=createSignal(false);
        return <article>
          <div class="work-line">
            <Show when={p.editable}><button class="finish-work" disabled={busy()} aria-label={(e.done?t('Avaa uudelleen','Reopen'):t('Merkitse valmiiksi','Complete'))+' '+e.title}
              onClick={()=>submit(()=>e.customer?completeFollowUp(e.customer.id,e.id):saveWork({...e.work!,completed:e.done?0:1}))}>{e.done?'✓':'○'}</button></Show>
            <button class="daily-task" disabled={!e.customer&&!p.editable} onClick={()=>e.customer?p.open(e):setEdit(!edit())}>
              <span><strong>{e.title}</strong><small>{e.customer?.name||t('Työtila','Workspace')} · {e.owner||'—'}</small></span>
              <time classList={{overdue:!!e.due && !e.done && e.due<p.day}}>{e.due||'—'}</time>
            </button>
          </div>
          <Show when={edit() && e.work}>{w=><form class="work-form" onSubmit={event=>{
            event.preventDefault();const form=new FormData(event.currentTarget);
            void submit(()=>saveWork({...w(),owner_id:String(form.get('owner')),due_date:String(form.get('due'))}));
          }}>{ownerSelect(w().owner_id)}<label>{t('Määräpäivä','Due date')}<input required type="date" name="due" value={e.due}/></label>
            <button disabled={busy()}>{t('Tallenna','Save')}</button></form>}</Show>
        </article>
      }}</For>
    </div>
  </section>
}

export function SearchDialog(p:{tx:Translate;label:(v:View)=>string;admin:boolean;customers:Customer[];rows:Entry[];
  go:(v:View)=>void;open:(e:Entry)=>void;company:(c:Customer)=>void;close:()=>void}){
  const t=p.tx;
  const [q,setQ]=createSignal('');
  const [index,setIndex]=createSignal(0);
  let dialog!:HTMLDialogElement;
  const results=createMemo(()=>{
    const items:{name:string;detail:string;run:()=>void}[]=[];
    const match=(...values:string[])=>values.join(' ').toLowerCase().includes(q().trim().toLowerCase());
    for(const v of Object.keys(routes) as View[]){
      if((v!=='Tiimi'||p.admin)&&match(p.label(v))) items.push({name:p.label(v),detail:t('Sivu','Page'),run:()=>p.go(v)});
    }
    for(const c of p.customers){
      if(match(c.name,c.domain))items.push({name:c.name,detail:t('Yritys','Company'),run:()=>p.company(c)});
      for(const person of c.contacts)if(match(person.name,person.email,person.phone))
        items.push({name:person.name,detail:c.name,run:()=>p.company(c)});
    }
    for(const e of p.rows)if(match(e.title,e.owner,e.customer?.name||''))items.push({name:e.title,detail:e.customer?.name||t('Tehtävä','Task'),run:()=>p.open(e)});
    return items.slice(0,40);
  });
  function pick(i:number){const hit=results()[i];if(hit){dialog.close();hit.run();}}
  return <dialog class="work-search" aria-label={t('Haku','Search')} ref={el=>{dialog=el;queueMicrotask(()=>el.isConnected&&el.showModal())}}
    onClose={p.close} onClick={e=>{if(e.target===dialog)dialog.close()}}>
    <div><header><input autofocus type="search" aria-label={t('Hae työtilasta','Search workspace')} placeholder={t('Hae työtilasta','Search workspace')}
      onInput={e=>{setIndex(0);setQ(e.currentTarget.value)}} onKeyDown={e=>{
        if(e.key==='Enter'){e.preventDefault();pick(index());}
        if(['ArrowDown','ArrowUp'].includes(e.key)&&results().length){
          e.preventDefault();const n=results().length;
          setIndex((index()+(e.key==='ArrowDown'?1:-1)+n)%n);
          dialog.querySelectorAll('.daily-task')[index()]?.scrollIntoView({block:'nearest'});
        }
      }}/><button aria-label={t('Sulje','Close')} onClick={()=>dialog.close()}>×</button></header>
      <Show when={!results().length}><p>{t('Ei tuloksia','No results')}</p></Show>
      <For each={results()}>{(hit,i)=><button class="daily-task" classList={{active:index()===i()}} onClick={()=>pick(i())}>
        <strong>{hit.name}</strong><small>{hit.detail}</small>
      </button>}</For>
    </div>
  </dialog>
}
