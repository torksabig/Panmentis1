import { For, Show } from "solid-js";
import "./HomeComposer.css";
import { useIntelSessions } from "./useIntelSessions";

export default function HomeComposer(props: { language: "fi" | "en"; ask: (q: string) => Promise<{ answer: string; sources?: { id: string; name: string }[] }>; openSource: (id: string) => void }) {
  const t = (fi: string, en: string) => (props.language === "fi" ? fi : en);
  const { current, draft, setDraft, query, submit } = useIntelSessions(q => props.ask(q));
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      submit();
    }
  };
  const onInput = (e: Event) => setDraft((e.target as HTMLTextAreaElement).value);

  return (
    <section class="home-command">
      <h2 class="home-command-title">{t("Mitä tehdään tänään?", "What should we work on?")}</h2>
      <label class="home-command-readonly-label">{t("Vain luku", "Read-only")}</label>
      <form class="home-command-form" onSubmit={e => { e.preventDefault(); submit(); }}>
        <textarea
          class="home-command-input"
          value={draft()}
          aria-label={t("Syötä viesti", "Enter message")}
          placeholder={t('Kysy yrityksistä, tehtävistä tai myyntiputkesta','Ask about companies, tasks or pipeline')}
          maxLength={500}
          disabled={query().busy}
          onKeyDown={onKeyDown}
          onInput={onInput}
        />
        <Show when={query().busy}>
          <div class="home-command-busy">{t("Pyyntö odottaa...", "Request pending...")}</div>
        </Show>
        <Show when={query().error}>
          <div class="home-command-error">{t('Yhteysvirhe. Yritä uudelleen.','Connection failed. Try again.')}</div>
        </Show>
        <button class="home-command-submit" disabled={query().busy || draft().trim().length === 0} type="submit">
          {t('Lähetä','Send')}
        </button>
      </form>
      <Show when={current()}>
        <div class="home-turns">
          <For each={current()!.turns}>
            {(turn, i) => (
              <div class="home-turn" style={{ "--i": String(i()) }}>
                <div class="home-q">{turn.q}</div>
                <div class="home-a">{turn.a}</div>
                <Show when={turn.sources && turn.sources.length > 0}>
                  <ul class="home-sources">
                    <For each={turn.sources}>
                      {s => (
                        <li class="home-source">
                          <button class="home-source-btn" type="button" onClick={() => props.openSource(s.id)}>{s.name}</button>
                        </li>
                      )}
                    </For>
                  </ul>
                </Show>
              </div>
            )}
          </For>
        </div>
      </Show>
    </section>
  );
}
