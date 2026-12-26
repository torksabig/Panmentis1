import { For } from 'solid-js';
import './IconRail.css';

type IconName = 'home'|'search'|'inbox'|'crm'|'tasks'|'ai'|'settings';

const paths: Record<IconName, string> = {
  home: 'M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z',
  search: 'M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3C5.91 3 3 5.91 3 9.5S5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z',
  inbox: 'M20 6h-2V4c0-1.1-.9-2-2-2H6c-1.1 0-2 .9-2 2v2H4c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zM10 4h4v2h-4V4zm-4 4h12v2H6V8zm0 4h12v2H6v-2zm0 4h12v2H6v-2z',
  crm: 'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z',
  tasks: 'M14 7l-1.41-1.41L9 10.83 5.41 7.25 4 8.67l4 4 6-6z M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H5V5h14v14z',
  ai: 'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm-.5-13h1v6h-1zm0 8h1v1h-1z',
  settings: 'M19.14,12.94c0.04-0.32,0.06-0.64,0.06-0.94c0-0.32-0.02-0.64-0.06-0.94l2.03-1.58c0.18-0.14,0.23-0.41,0.12-0.61 l-1.92-3.32c-0.12-0.22-0.37-0.29-0.59-0.22l-2.39,0.96c-0.5-0.38-1.03-0.7-1.62-0.94L14.4,2.81c-0.04-0.24-0.24-0.41-0.48-0.41 l-3.84,0c-0.24,0-0.44,0.17-0.48,0.41L8.25,5.35C7.66,5.59,7.13,5.92,6.62,6.29L4.23,5.33c-0.22-0.08-0.47-0.01-0.59,0.22L3.36,8.87 C3.25,9.08,3.31,9.34,3.48,9.48l2.03,1.58C5.4,12.66,5.38,12.34,5.38,12c0-0.32,0.02-0.64,0.06-0.94l-2.03-1.58 c-0.18-0.14-0.23-0.41-0.12-0.61l1.92-3.32c0.12-0.22,0.37-0.29,0.59-0.22l2.39,0.96c0.5-0.38,1.03-0.7,1.62-0.94L9.6,2.81 C9.64,2.57,9.84,2.4,10.08,2.4l3.84,0c0.24,0,0.44,0.17,0.48,0.41l1.19,3.54c0.51,0.37,1.04,0.69,1.62,0.94l2.39-0.96 c0.22-0.08,0.47-0.01,0.59,0.22l1.92,3.32c0.12,0.22,0.06,0.47-0.12,0.61l-2.03,1.58C19.1,12.34,19.12,12.66,19.14,12.94z M12,6.5 C9.51,6.5,7.5,8.51,7.5,11s2.01,4.5,4.5,4.5s4.5-2.01,4.5-4.5S14.49,6.5,12,6.5z'
};

interface IconRailItem {
  id: string;
  label: string;
  icon: IconName;
  active?: boolean;
  onSelect: () => void;
}

interface IconRailProps {
  items: readonly IconRailItem[];
  label: string;
}

export default function IconRail(props: IconRailProps) {
  return (
    <nav class="os-icon-rail" aria-label={props.label}>
      <For each={props.items}>
        {(item) => (
          <button
            type="button"
            title={item.label}
            aria-label={item.label}
            aria-current={item.active ? "page" : undefined}
            classList={{ active: item.active }}
            onClick={item.onSelect}
          >
            <svg 
              aria-hidden="true" 
              width="18" 
              height="18" 
              viewBox="0 0 24 24"
              stroke-width="2"
            >
              <path d={paths[item.icon]} />
            </svg>
          </button>
        )}
      </For>
    </nav>
  );
}
