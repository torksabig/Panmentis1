import { For } from 'solid-js';

type Props = {
  language: 'fi' | 'en';
  stages: string[];
  segments: string[];
  stage: string;
  segment: string;
  sort: 'name-asc' | 'name-desc' | 'stage-asc' | 'value-desc';
  count: number;
  onStage: (s: string) => void;
  onSegment: (s: string) => void;
  onSort: (s: 'name-asc' | 'name-desc' | 'stage-asc' | 'value-desc') => void;
  stageLabel: (s: string) => string;
  onClear: () => void;
};

export default function LeadFilters(props: Props) {
  const tx = (fi: string, en: string) => props.language === 'fi' ? fi : en;

  return (
    <div class="lead-filters">
      <select
        class="lead-filter"
        aria-label={tx('Vaihe', 'Stage')}
        value={props.stage}
        onChange={(e) => props.onStage(e.currentTarget.value)}
      >
        <option value=""> {tx('Kaikki vaiheet', 'All stages')} </option>
        <For each={props.stages}>
          {(s) => <option value={s}>{props.stageLabel(s)}</option>}
        </For>
      </select>

      <select
        class="lead-filter"
        aria-label={tx('Segmentti', 'Segment')}
        value={props.segment}
        onChange={(e) => props.onSegment(e.currentTarget.value)}
      >
        <option value=""> {tx('Kaikki segmentit', 'All segments')} </option>
        <For each={props.segments}>
          {(s) => <option value={s}>{s}</option>}
        </For>
      </select>

      <select
        class="lead-filter"
        aria-label={tx('Järjesta', 'Sort')}
        value={props.sort}
        onChange={(e) => props.onSort(e.currentTarget.value as Props['sort'])}
      >
        <option value="name-asc"> {`${tx('Nimi', 'Name')} A-Z`} </option>
        <option value="name-desc"> {`${tx('Nimi', 'Name')} Z-A`} </option>
        <option value="stage-asc"> {`${tx('Vaihe', 'Stage')} →`} </option>
        <option value="value-desc"> {`${tx('Arvo', 'Value')} ↓`} </option>
      </select>

      <span class="lead-filter-count">
        {props.count} {tx('Löytyi', 'Found')}
      </span>

      <button type="button" aria-label={tx('Tyhjennä suodattimet', 'Clear filters')} onClick={props.onClear}>
        {tx('Tyhjennä', 'Clear')}
      </button>
    </div>
  );
}
