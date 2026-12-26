import {createSignal, onMount, onCleanup, Show, children, type JSX} from 'solid-js';
import {Portal} from 'solid-js/web';

export default function HistoryPlacement(props: {children: JSX.Element}) {
  const [mount, setMount] = createSignal<Element | null>(null);

  onMount(() => {
    const mediaQuery = matchMedia('(min-width: 701px)');
    const targetEl = document.getElementById('ossi-intel-history-target');

    if (mediaQuery.matches && targetEl) {
      setMount(targetEl);
    }

    const handleChange = () => {
      if (mediaQuery.matches && targetEl && !mount()) {
        setMount(targetEl);
      } else if (!mediaQuery.matches && mount()) {
        setMount(null);
      }
    };

    mediaQuery.addEventListener('change', handleChange);
    onCleanup(() => {
      mediaQuery.removeEventListener('change', handleChange);
    });
  });

  const content = children(() => props.children);

  return (
    <Show when={mount()} keyed fallback={content()}>
      {(target) => (
        <Portal mount={target}>
          {content()}
        </Portal>
      )}
    </Show>
  );
}
