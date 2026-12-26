import { createSignal, createMemo } from 'solid-js';

export interface Source {
  id: string;
  name: string;
}

export interface Turn {
  q: string;
  a: string;
  sources?: Source[];
}

export interface Session {
  id: string;
  title: string;
  turns: Turn[];
}

interface AskResult {
  answer: string;
  sources?: Source[];
}

interface Query {
  query: string;
  draft: string;
  busy: boolean;
  error: boolean;
}

export function useIntelSessions(
  ask: (q: string) => Promise<AskResult>
): {
  sessions: () => Session[];
  activeId: () => string;
  current: () => Session | undefined;
  draft: () => string;
  filtered: () => Session[];
  query: () => Query;
  setDraft: (text: string) => void;
  setQuery: (q: string) => void;
  newSession: () => void;
  choose: (id: string) => void;
  submit: () => Promise<void>;
} {
  const [idCounter, setIdCounter] = createSignal(2);
  const [activeId, setActiveId] = createSignal<string>('1');
  const [sessions, setSessions] = createSignal<Session[]>([]);
  const [draft, setDraft] = createSignal<string>('');

  const initialSession: Session = {
    id: '1',
    title: '',
    turns: [],
  };

  // Initialize state
  setSessions([initialSession]);

  // Reactive query state signals
  const [queryText, setQueryText] = createSignal<string>('');
  const [isBusy, setBusy] = createSignal<boolean>(false);
  const [hasError, setError] = createSignal<boolean>(false);

  // Computed values
  const sessionsList = sessions;
  const currentSession = createMemo<Session | undefined>(() => {
    const id = activeId();
    const session = sessionsList().find((s) => s.id === id);
    return session !== undefined ? session : initialSession;
  });

  const filtered = createMemo<Session[]>(() => {
    const q = queryText().toLowerCase();
    if (!q) return sessionsList();
    return sessionsList().filter((s) =>
      s.title.toLowerCase().includes(q)
    );
  });

  const query = createMemo<Query>(() => ({
    query: queryText(),
    draft: draft(),
    busy: isBusy(),
    error: hasError(),
  }));

  const methods = {
    setDraft: setDraft,
    setQuery: setQueryText,
    newSession: () => {
      if (isBusy()) return;
      const newId = String(idCounter());
      setIdCounter((c) => c + 1);
      const newSession: Session = {
        id: newId,
        title: '',
        turns: [],
      };
      setSessions((s) => [...s, newSession]);
      setActiveId(newId);
      setDraft('');
      setError(false);
    },
    choose: (id: string) => {
      if (isBusy()) return;
      if (activeId() === id) return;
      const exists = sessionsList().some((s) => s.id === id);
      if (!exists) return;
      setActiveId(id);
      setDraft('');
      setError(false);
    },
    submit: async () => {
      const text = draft().trim();
      if (text.length < 1 || text.length > 500 || isBusy()) return;

      const current = currentSession();
      if (!current) return;

      setBusy(true);
      setError(false);

      try {
        const result = await ask(text);
        
        const newTurn = {
          q: text,
          a: result.answer,
          sources: result.sources,
        };

        setSessions((s) =>
          s.map((existing) =>
            existing.id === current.id
              ? {
                  ...existing,
                  title:
                    existing.turns.length === 0
                      ? text.slice(0, 50)
                      : existing.title,
                  turns: [...existing.turns, newTurn],
                }
              : existing
          )
        );
        
        setDraft('');
      } catch (err) {
        setError(true);
      } finally {
        setBusy(false);
      }
    },
  };

  return {
    sessions: sessionsList,
    activeId,
    current: currentSession,
    draft,
    filtered,
    query,
    setDraft: methods.setDraft,
    setQuery: methods.setQuery,
    newSession: methods.newSession,
    choose: methods.choose,
    submit: methods.submit,
  };
}
