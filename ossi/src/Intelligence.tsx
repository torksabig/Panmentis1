import HistoryPlacement from './HistoryPlacement';
import { For, Show } from 'solid-js';
import { useIntelSessions } from './useIntelSessions';
import './IntelligenceShell.css';

const Intelligence = (props: {
  language: 'fi' | 'en';
  ask: (q: string) => Promise<{ answer: string; sources?: { id: string; name: string }[] }>;
  openSource: (id: string) => void;
}) => {
  const s = useIntelSessions((q: string) => props.ask(q));
  const t = (fi: string, en: string) => props.language === 'fi' ? fi : en;

  return (
    <div class="ai-hub">
      <HistoryPlacement><aside class="ai-history">
        <button
          class="new-session"
          type="button"
          disabled={s.query().busy}
          onClick={() => s.newSession()}
          aria-label={t('Aloita uusi keskustelu', 'Start a new chat')}
        >
          {t('Uusi keskustelu', 'New chat')}
        </button>
        <input
          type="search"
          class="ai-history-search"
            placeholder={t('Hae keskusteluja','Search chats')}
          aria-label={t('Hae chat-historiaa', 'Search chat history')}
          value={s.query().query}
          onInput={(e) => s.setQuery(e.currentTarget.value)}
        />
        <For each={s.filtered()}>
          {(session) => (
            <button
              class="ai-history-item"
              type="button"
              aria-current={s.activeId() === session.id ? 'page' : undefined}
              disabled={s.query().busy}
              onClick={() => s.choose(session.id)}
            >
              {session.title || t('Uusi keskustelu', 'New chat')}
            </button>
          )}
        </For>
      </aside></HistoryPlacement>

      <section class="ai-chat">
        <header class="ai-chat-header">
          {t('OSSI Älykkyys','OSSI Intelligence')}
        </header>
        <div class="ai-status">{t('Vain luku · tämän istunnon historia','Read-only · session history only')}</div>

        <Show when={!s.current()?.turns?.length}>
          <div class="ai-empty">
            <p>{t('Miten voin auttaa?', 'How can I help?')}</p>
            <div class="ai-suggestions">
              <button
                class="suggestion-btn"
                type="button"
                disabled={s.query().busy}
                onClick={() => s.setDraft(t('Mitkä seurannat ovat myöhässä?','Which follow-ups are overdue?'))}
                aria-label={t('Mitkä seurannat ovat myöhässä?','Which follow-ups are overdue?')}
              >
                {t('Mitkä seurannat ovat myöhässä?','Which follow-ups are overdue?')}
              </button>
              <button
                class="suggestion-btn"
                type="button"
                disabled={s.query().busy}
                onClick={() => s.setDraft(t('Mitä tehtäviä on tänään?','What are today’s tasks?'))}
                aria-label={t('Mitä tehtäviä on tänään?', 'What are today’s tasks?')}
              >
                {t('Mitä tehtäviä on tänään?', 'What are today’s tasks?')}
              </button>
              <button
                class="suggestion-btn"
                type="button"
                disabled={s.query().busy}
                onClick={() => s.setDraft(t('Tiivistä myyntiputki','Summarize pipeline'))}
                aria-label={t('Tiivistä myyntiputki', 'Summarize pipeline')}
              >
                {t('Tiivistä myyntiputki', 'Summarize pipeline')}
              </button>
            </div>
          </div>
        </Show>

        <Show when={s.query().error}>
          <div class="ai-error" role="alert">
            {t('Yhteysvirhe. Yritä uudelleen.','Connection failed. Try again.')}
          </div>
        </Show>
        <Show when={s.query().busy}>
          <div class="ai-busy" role="status">
            {t('Muotoillaan vastausta…', 'Thinking…')}
          </div>
        </Show>

        <div class="ai-conversation">
          <For each={s.current()?.turns}>
            {(turn) => (
              <div class="ai-turn">
                <div class="ai-turn ai-user">{turn.q}</div>
                <div class="ai-turn ai-answer">
                  {turn.a}
                  <Show when={turn.sources}>
                    <div class="ai-sources">
                      <For each={turn.sources!}>
                        {(src) => (
                          <button
                            type="button"
                            onClick={() => props.openSource(src.id)}
                            class="source-btn"
                            aria-label={t('Avaa lähde: ', 'Open source: ') + src.name}
                          >
                            {src.name} ↗
                          </button>
                        )}
                      </For>
                    </div>
                  </Show>
                </div>
              </div>
            )}
          </For>
        </div>

        <form class="ai-composer" onSubmit={(e) => { e.preventDefault(); s.submit(); }}>
          <textarea
            class="ai-input"
            placeholder={t('Kysy yrityksistä, tehtävistä tai myyntiputkesta','Ask about companies, tasks or pipeline')} onKeyDown={(e) => {if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {e.preventDefault(); void s.submit();}}}
            aria-label={t('Viesti', 'Message')}
            value={s.draft()}
            maxLength={500}
            disabled={s.query().busy}
            onInput={(e) => s.setDraft(e.currentTarget.value)}
          />
          <button
            class="ai-send"
            type="submit"
            disabled={s.query().busy || !s.draft().trim()}
            aria-label={t('Lähetä', 'Send')}
          >↵</button>
        </form>
      </section>
    </div>
  );
};

export default Intelligence;
