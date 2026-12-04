(() => {
  const status = document.getElementById('crm-status');
  const list = document.getElementById('crm-list');
  const filters = document.getElementById('crm-filters');
  const refresh = document.getElementById('crm-refresh');
  let snapshot = null;
  let selected = 'Next actions';
  const open = deal => deal.status === 'Open';
  const views = {
    'Next actions': deal => open(deal) && Boolean(deal.next_action),
    'Overdue': deal => deal.overdue,
    'Missing info': deal => deal.missing.length > 0,
    'Pipeline': () => true,
  };
  function paragraph(parent, value, className = '') {
    const item = document.createElement('p');
    item.textContent = value;
    item.className = className;
    parent.append(item);
  }
  function render() {
    filters.replaceChildren();
    list.replaceChildren();
    list.setAttribute('aria-busy', 'false');
    if (!snapshot?.has_snapshot) {
      status.textContent = snapshot?.error || 'Not connected yet. Refresh to check dashboard access.';
      paragraph(list, 'No CRM snapshot available.', 'crm-empty');
      return;
    }
    const updated = new Date(snapshot.refreshed_at * 1000).toLocaleString('en-GB', {timeZone: 'Europe/Helsinki'});
    status.textContent = `${snapshot.stale ? 'Stale snapshot' : 'Saved snapshot'} · ${updated} Helsinki${snapshot.error ? ' · ' + snapshot.error : ''}`;
    const deals = snapshot.deals;
    for (const [name, predicate] of Object.entries(views)) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = `${name} (${deals.filter(predicate).length})`;
      button.setAttribute('aria-pressed', String(name === selected));
      button.addEventListener('click', () => { selected = name; render(); });
      filters.append(button);
    }
    const visible = deals.filter(views[selected]).sort((left, right) =>
      (left.due || '9999').localeCompare(right.due || '9999') || left.title.localeCompare(right.title));
    for (const deal of visible) {
      const card = document.createElement('article');
      card.className = 'crm-card';
      const title = document.createElement('h3');
      title.textContent = deal.title;
      card.append(title);
      paragraph(card, [deal.status, deal.pipeline || 'No pipeline', deal.stage, deal.owners.join(', ') || 'No owner'].filter(Boolean).join(' · '), 'crm-meta');
      paragraph(card, deal.next_action || 'No next action recorded');
      paragraph(card, `Due: ${deal.due || 'Not set'}${deal.overdue ? ' · Overdue' : ''}`, 'crm-meta');
      if (deal.missing.length) paragraph(card, 'Check: ' + deal.missing.join(', '));
      try {
        const url = new URL(deal.url);
        if (url.protocol === 'https:' && ['notion.so', 'www.notion.so', 'app.notion.com'].includes(url.hostname)) {
          const link = document.createElement('a');
          link.href = url.href;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.textContent = 'Open in Notion';
          card.append(link);
        }
      } catch {}
      list.append(card);
    }
    if (!visible.length) paragraph(list, 'Nothing in this view in the saved snapshot.', 'crm-empty');
  }
  async function load(manual = false) {
    refresh.disabled = true;
    list.setAttribute('aria-busy', 'true');
    if (manual) status.textContent = 'Reading Notion… Previous snapshot stays saved.';
    try {
      const response = await fetch(manual ? '/api/crm/refresh' : '/api/crm', manual ? {
        method: 'POST', headers: {'X-Company-Brain': '1'},
      } : {});
      const result = await response.json();
      if (typeof result.has_snapshot !== 'boolean') throw new Error('Unable to read CRM status.');
      snapshot = result;
      render();
      if (response.status === 409) status.textContent += ' · Another refresh is running.';
    } catch {
      status.textContent = 'CRM refresh unavailable. Any displayed snapshot is not refreshed.';
    } finally {
      refresh.disabled = false;
      list.setAttribute('aria-busy', 'false');
    }
  }
  refresh.addEventListener('click', () => load(true));
  load();
})();
