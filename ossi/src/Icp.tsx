import { For, Show, createSignal } from 'solid-js';
import { updateCustomer, saveWeights, type Customer, type Weights } from './api';

const labels = {
  icp_industry: ['Toimiala','Industry'], icp_size: ['Koko / liikevaihto','Size / revenue'],
  icp_geo: ['Sijainti','Geography'], icp_software: ['Ohjelmistot','Software fit'],
  icp_pain: ['Tarve','Pain fit'], icp_signal: ['Ostosignaali','Buying signal']
};
const keys = Object.keys(labels) as (keyof Weights)[];
export function Icp(p: {
  company:Customer; role:string; weights:Weights; defaults:Weights;
  tx:(fi:string,en:string)=>string; reload:()=>Promise<void>; dirty:(value:boolean)=>void
}) {
  const t=p.tx;
  const [ratings,setRatings]=createSignal<Partial<Customer>>({});
  const [weights,setWeights]=createSignal(p.weights);
  const [busy,setBusy]=createSignal(false);
  const [error,setError]=createSignal(false);
  const changed=()=>keys.some(k=>weights()[k]!==p.weights[k]);
  const valid=()=>keys.every(k=>Number.isInteger(weights()[k]) && weights()[k]>=0)
    && keys.reduce((a,k)=>a+weights()[k],0)===100;
  const modified=()=>Object.keys(ratings()).length>0;
  const value=(k:keyof Weights)=>k in ratings()?ratings()[k]:p.company[k];
  function preview(){
    let coverage=0, sum=0;
    for(const k of keys){
      const v=value(k);
      if(v!=null){coverage+=weights()[k]; sum+=v*weights()[k];}
    }
    if(!valid()) return t('Painojen summan on oltava 100 %.','Weights must total 100%.');
    if(!coverage) return t('Ei arvioitu','Unrated');
    const n=Math.round(sum*20/coverage);
    const band=n>=80?t('Vahva','Strong'):n>=60?t('Hyvä','Good'):n>=40?t('Seurattava','Monitor'):t('Heikko','Low');
    return n+'/100 · '+band+' · '+t('Kattavuus','Coverage')+' '+coverage+'%';
  }
  async function save(){
    setBusy(true); setError(false);
    try {
      if(changed()) await saveWeights(weights(),p.weights);
      else await updateCustomer(p.company.id,{...ratings(),expected_updated_at:p.company.updated_at});
      p.dirty(false);
      await p.reload();
    } catch {setError(true);}
    finally {setBusy(false);}
  }
  return <section><details class="icp">
    <summary>ICP · {preview()}</summary>
    <p>{t('0 = ei sovi, 5 = sopii hyvin. Viiva tarkoittaa puuttuvaa tietoa.','0 = poor fit, 5 = strong fit. A dash means unknown.')}</p>
    <For each={keys}>{k=><label>{t(labels[k][0],labels[k][1])} · {weights()[k]}%
      <select disabled={p.role==='viewer'||busy()||changed()} value={String(value(k)??'')} onChange={e=>{
        const v=e.currentTarget.value;
        setRatings({...ratings(),[k]:v===''?null:Number(v)}); p.dirty(true);
      }}><option value="">—</option><For each={[0,1,2,3,4,5]}>{n=><option value={n}>{n}</option>}</For></select>
    </label>}</For>
    <Show when={p.role==='admin'}><details><summary>{t('Yritysten yhteiset painot','Weights for all companies')}</summary>
      <For each={keys}>{k=><label>{t(labels[k][0],labels[k][1])} %
        <input type="number" min="0" max="100" disabled={busy()||modified()} value={weights()[k]} onInput={e=>{
          setWeights({...weights(),[k]:e.currentTarget.valueAsNumber}); p.dirty(changed());
        }}/>
      </label>}</For>
      <button disabled={busy()||modified()} onClick={()=>{setWeights(p.defaults);p.dirty(changed())}}>{t('Palauta oletukset','Restore defaults')}</button>
    </details></Show>
    <Show when={error()}><p role="alert">{t('Tallennus epäonnistui. Tarkista yhteys ja päivitä tiedot.','Save failed. Check your connection and refresh before retrying.')}</p></Show>
    <Show when={p.role!=='viewer'}><button class="primary" disabled={busy()||!valid()||(!modified()&&!changed())} onClick={save}>
      {changed()?t('Tallenna kaikille yrityksille','Save for all companies'):t('Tallenna ICP','Save ICP')}
    </button></Show>
  </details></section>
}
