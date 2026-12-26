import { createSignal, createMemo, For, Show, JSX } from 'solid-js';
import './HomeActivity.css';

type Group = 'overdue' | 'today' | 'upcoming' | 'none';

const orderedGroups: Group[] = ['overdue', 'today', 'upcoming', 'none'];

function groupItems<T extends { id: string; title: string; due: string }>(
  items: readonly T[],
  today: string
): Record<Group, T[]> {
  const groups: Record<Group, T[]> = {
    overdue: [],
    today: [],
    upcoming: [],
    none: [],
  };

  for (const item of items) {
    const dueDate = item.due;
    if (!dueDate || !/^\d{4}-\d{2}-\d{2}$/.test(dueDate)) {
      groups.none.push(item);
      continue;
    }

    if (dueDate < today) {
      groups.overdue.push(item);
    } else if (dueDate === today) {
      groups.today.push(item);
    } else {
      groups.upcoming.push(item);
    }
  }

  return groups;
}

function sortItems<T extends { due: string; title: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => {
    const aDue = a.due && /^\d{4}-\d{2}-\d{2}$/.test(a.due) ? a.due : '';
    const bDue = b.due && /^\d{4}-\d{2}-\d{2}$/.test(b.due) ? b.due : '';
    if (aDue && bDue) {
      return aDue.localeCompare(bDue) || a.title.localeCompare(b.title);
    }
    if (aDue) return -1;
    if (bDue) return 1;
    return a.title.localeCompare(b.title);
  });
}

export default function HomeActivity<T extends { id: string; title: string; due: string }>(
  props: {
    items: readonly T[];
    today: string;
    tx: (fi: string, en: string) => string;
    open: (item: T) => void;
  }
): JSX.Element {
  const [search, setSearch] = createSignal('');

  const filteredItems = createMemo(() => {
    const filtered = props.items.filter(item =>
      item.title.toLowerCase().includes(search().toLowerCase().trim())
    );
    return sortItems(filtered);
  });

  const groupedItems = createMemo(() => {
    return groupItems(filteredItems(), props.today);
  });

  return (
    <div class="home-activity">
      <div class="home-activity-search">
        <input
          type="text"
          class="home-activity-search-input"
          aria-label={props.tx('Hae omia tehtäviä', 'Search my tasks')}
          placeholder={props.tx('Haku', 'Search')}
          value={search()}
          onInput={(e) => setSearch(e.currentTarget.value)}
        />
      </div>

      <For each={orderedGroups}>
        {(group) => {
          const items = () => groupedItems()[group];
          return (
            <Show when={items().length > 0}>
              <div class="home-activity-group">
                <h3>
                  {(() => {
                    switch (group) {
                      case 'overdue': return props.tx('Myöhässä', 'Overdue');
                      case 'today': return props.tx('Tänään', 'Today');
                      case 'upcoming': return props.tx('Tulossa', 'Upcoming');
                      default: return props.tx('Ei määräpäivää', 'No due date');
                    }
                  })()}
                </h3>
                <For each={sortItems(items())}>
                  {(item) => {
                    const displayDue = item.due && /^\d{4}-\d{2}-\d{2}$/.test(item.due)
                      ? item.due
                      : props.tx('Ei määräpäivää', 'No due date');

                    return (
                      <button
                        type="button"
                        class="home-activity-item"
                        onClick={() => props.open(item)}
                      >
                        <span>{item.title}</span>
                        <span class="due">{displayDue}</span>
                      </button>
                    );
                  }}
                </For>
              </div>
            </Show>
          );
        }}
      </For>

      <Show when={filteredItems().length === 0}>
        <p class="home-activity-empty">
          {props.tx('Ei tehtäviä', 'No tasks found')}
        </p>
      </Show>
    </div>
  );
}
