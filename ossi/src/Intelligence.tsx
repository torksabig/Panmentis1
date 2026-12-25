import { createSignal, For, Show } from 'solid-js';

export default function Intelligence(props: {language:'fi'|'en'; ask:(q:string)=>Promise<{answer:string;sources?:{id:string;name:string}[]}>;openSource:(id:string)=>void}) {
  const [question, setQuestion] = createSignal('');
  const [result, setResult] = createSignal<{question:string;answer:string;sources?:{id:string;name:string}[]}>();
  const [error, setError] = createSignal(false);
  const [busy, setBusy] = createSignal(false);

  const handleSubmit = async (e: Event) => {
    e.preventDefault();
    const q = question().trim();
    if (busy() || q.length === 0 || q.length > 500) return;
    setBusy(true);
    setError(false);
    try {
      const response = await props.ask(q);
      setResult({question: q, answer: response.answer, sources: response.sources});
      setQuestion('');
    } catch (err) {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div class="intel-container">
      <form onSubmit={handleSubmit}>
        <label for="question-input">{props.language === 'fi' ? 'Kysymys:' : 'Question:'}
          <textarea id="question-input" class="intel-input" value={question()} onInput={(e) => setQuestion(e.currentTarget.value)} maxLength={500} required disabled={busy()} />
        </label>
        <button type="submit" disabled={busy() || !question().trim()}>
          {props.language === 'fi' ? 'Kysy' : 'Ask'}
        </button>
      </form>
      <Show when={error()}>
        <div role="status" class="intel-error">
          {props.language === 'fi' ? 'Virhe saavuttaessasi palvelua' : 'Error reaching service'}
        </div>
      </Show>
      <Show when={result()}>
        <div class="intel-question">{result()?.question}</div>
        <div class="intel-answer">{result()?.answer}</div>
        <For each={result()?.sources}>{(source) =>
          <button type="button" disabled={busy()} onClick={() => props.openSource(source.id)}>{source.name}</button>
        }</For>
      </Show>
    </div>
  );
}
