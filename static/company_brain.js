const element = (id) => document.getElementById(id);
let selectedTask = null;
let configuration = null;
let refreshing = false;
let submitting = false;
let pendingSubmission = null;
let diagnosticsRefreshing = false;
const terminalStates = new Set(['completed', 'failed', 'cancelled', 'limited']);
const money = (amount) => `$${(amount / 1000000).toFixed(4)}`;

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', 'X-Company-Brain': '1', ...options.headers } });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
  return body;
}

async function refreshDiagnostics() {
  if (diagnosticsRefreshing) return;
  diagnosticsRefreshing = true;
  try {
    const [health, attention] = await Promise.all([api('/api/worker-health'), api('/api/needs-attention')]);
    element('worker-health').textContent = `Worker ${health.state} · ${health.pending_tasks} pending · ${health.running_tasks} running` + (health.expired_leases ? ` · ${health.expired_leases} expired leases awaiting recovery` : '');
    element('attention-status').textContent = attention.error ? `CRM refresh failed: ${attention.error}` : !attention.has_snapshot ? 'Refresh CRM to check next actions.' : attention.stale ? 'CRM snapshot is stale—refresh before acting.' : `${attention.total} deals need attention`;
    element('attention-list').replaceChildren();
    attention.deals.forEach((deal) => {
      const item = document.createElement('li');
      item.textContent = `${deal.title} — ${[deal.overdue ? 'Overdue next action' : '', ...deal.missing.map((field) => `Missing: ${field}`)].filter(Boolean).join('; ')}`;
      element('attention-list').append(item);
    });
  } catch {
    element('worker-health').textContent = 'Worker diagnostics unavailable';
    element('attention-status').textContent = 'CRM attention checks unavailable';
    element('attention-list').replaceChildren();
  } finally {
    diagnosticsRefreshing = false;
  }
}

function showError(error) {
  element('error').textContent = error.message;
  element('error').hidden = false;
}

function showGrants(names) {
  element('grants').replaceChildren(...names.map((name) => {
    const badge = document.createElement('span');
    badge.textContent = name.replaceAll('_', ' ');
    return badge;
  }));
}

function renderTask(task) {
  element('welcome').hidden = true;
  element('thread').hidden = false;
  element('task-title').textContent = task.objective.length > 90 ? `${task.objective.slice(0, 90)}…` : task.objective;
  element('objective').textContent = task.objective;
  element('task-status').textContent = task.status;
  element('calls').textContent = `${task.calls} / ${task.policy.max_calls}`;
  element('tools').textContent = `${task.tools} / ${task.policy.max_tools}`;
  element('cost').textContent = money(task.charged);
  element('budget').textContent = money(task.budget);
  element('runtime').textContent = `${task.policy.max_seconds}s`;
  showGrants(task.policy.allowed_tools);
  element('cancel').hidden = terminalStates.has(task.status);
  element('brain-response').hidden = task.policy.mode === 'demo'
    && task.status === 'completed' && task.answer?.startsWith('Demo complete:');
  element('answer').textContent = task.answer || task.error || (task.status === 'queued'
    ? 'Your task is durably queued. Start the separate worker to begin execution.'
    : task.status === 'cancelled' ? 'Task cancelled. Any saved deliverables remain available.'
      : 'Work is in progress. Checkpointed activity appears in the execution panel.');
  element('events').replaceChildren(...task.events.map((event) => {
    const item = document.createElement('li');
    const timestamp = document.createElement('time');
    timestamp.textContent = new Date(event.created_at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    item.append(timestamp, document.createTextNode(event.message));
    return item;
  }));
  element('deliverables').replaceChildren(...task.artifacts.map((artifact) => {
    const card = document.createElement('div');
    card.className = 'artifact-card';
    const title = document.createElement('span');
    title.textContent = artifact.title;
    const preview = document.createElement('button');
    preview.textContent = 'View deliverable';
    preview.addEventListener('click', () => openArtifact(artifact.id).catch(showError));
    card.append(title, preview);
    if (JSON.parse(artifact.provenance).process?.id === 'proposal' && task.policy.quality_standard) {
      const review = document.createElement('a');
      review.textContent = 'Quality review';
      review.href = `/artifacts/${encodeURIComponent(artifact.id)}/review`;
      review.target = '_blank';
      review.rel = 'noopener';
      card.append(review);
    }
    return card;
  }));
}

async function openArtifact(id) {
  const artifact = await api(`/api/artifacts/${encodeURIComponent(id)}`);
  element('artifact-title').textContent = artifact.title;
  element('artifact-content').textContent = artifact.content;
  const provenance = JSON.parse(artifact.provenance);
  element('artifact-preview').hidden = !provenance.process;
  element('artifact-preview').href = `/artifacts/${encodeURIComponent(id)}/preview`;
  element('artifact-provenance').textContent = `Mode: ${provenance.mode} · Model: ${provenance.model} · Not independently verified`;
  element('artifact-download').href = `/api/artifacts/${encodeURIComponent(id)}?download=1`;
  element('artifact-dialog').showModal();
}

async function refresh() {
  if (refreshing || submitting) return;
  refreshing = true;
  const taskId = selectedTask;
  try {
    const [listing, task] = await Promise.all([
      api('/api/tasks'),
      taskId ? api(`/api/tasks/${encodeURIComponent(taskId)}`) : Promise.resolve(null),
    ]);
    const pending = listing.tasks.filter((item) => ['queued', 'running', 'retrying'].includes(item.status));
    element('pending-count').textContent = pending.length;
    element('pending-empty').hidden = pending.length > 0;
    element('pending-list').replaceChildren(...pending.map((item) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.classList.toggle('selected', item.id === selectedTask);
      button.textContent = item.objective.slice(0, 65);
      const process = document.createElement('span');
      process.className = 'pending-process';
      process.textContent = item.process?.name || 'General task';
      const status = document.createElement('small');
      status.textContent = { queued: 'Queued', running: 'In progress', retrying: 'Retrying' }[item.status];
      button.append(process, status);
      button.addEventListener('click', () => selectTask(item.id));
      return button;
    }));
    if (task && taskId === selectedTask) renderTask(task);
  } catch (error) { showError(error); }
  finally { refreshing = false; }
}

function selectTask(id) {
  selectedTask = id;
  localStorage.setItem('brain.selectedTask', id);
  element('error').hidden = true;
  refresh();
}

function newTask() {
  selectedTask = null;
  localStorage.removeItem('brain.selectedTask');
  element('welcome').hidden = false;
  element('thread').hidden = true;
  element('error').hidden = true;
  element('task-status').textContent = 'Ready';
  element('cancel').hidden = true;
  element('calls').textContent = '—';
  element('tools').textContent = '—';
  element('cost').textContent = money(0);
  element('budget').textContent = money(configuration.task_budget);
  element('runtime').textContent = `${configuration.max_seconds}s`;
  showGrants(configuration.allowed_tools);
  element('events').replaceChildren();
  element('prompt').focus();
  refresh();
}

element('composer').addEventListener('submit', async (event) => {
  event.preventDefault();
  const objective = element('prompt').value.trim();
  const process_id = element('process').value || null;
  if (!objective || submitting) return;
  submitting = true;
  element('submit').disabled = true;
  element('error').hidden = true;
  if (!pendingSubmission || pendingSubmission.objective !== objective || (pendingSubmission.process_id || null) !== process_id) pendingSubmission = { objective, process_id, key: crypto.randomUUID() };
  localStorage.setItem('brain.pendingSubmission', JSON.stringify(pendingSubmission));
  try {
    const task = await api('/api/tasks', { method: 'POST', headers: { 'Idempotency-Key': pendingSubmission.key }, body: JSON.stringify({ objective, process_id }) });
    selectedTask = task.id;
    localStorage.setItem('brain.selectedTask', task.id);
    pendingSubmission = null;
    localStorage.removeItem('brain.pendingSubmission');
    element('prompt').value = '';
    renderTask(task);
  } catch (error) { showError(error); }
  finally { submitting = false; element('submit').disabled = false; refresh(); }
});

element('prompt').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) element('composer').requestSubmit();
});
element('new-task').addEventListener('click', newTask);
element('dashboard').addEventListener('click', () => {
  newTask();
  element('process-heading').scrollIntoView({ block: 'start', behavior: 'smooth' });
  element('process-grid').querySelector('button')?.focus({ preventScroll: true });
});
document.querySelectorAll('[data-prompt]').forEach((button) => button.addEventListener('click', () => {
  element('prompt').value = button.dataset.prompt;
  element('prompt').focus();
}));
element('close-artifact').addEventListener('click', () => element('artifact-dialog').close());
element('cancel').addEventListener('click', async () => {
  const taskId = selectedTask;
  if (!taskId) return;
  try {
    const task = await api(`/api/tasks/${encodeURIComponent(taskId)}/cancel`, { method: 'POST', body: '{}' });
    if (selectedTask === taskId) renderTask(task);
  } catch (error) { showError(error); }
});

document.addEventListener('toggle', (event) => {
  const help = event.target;
  if (help.matches('.help') && help.open) {
    document.querySelectorAll('.help[open]').forEach((other) => {
      if (other !== help) other.open = false;
    });
  }
}, true);
document.addEventListener('click', (event) => {
  document.querySelectorAll('.help[open]').forEach((help) => {
    if (!help.contains(event.target)) help.open = false;
  });
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') document.querySelectorAll('.help[open]').forEach((help) => {
    help.open = false;
  });
});

async function initialize() {
  configuration = await api('/api/config');
  const processCatalog = await api('/api/processes');
  element('process-grid').replaceChildren();
  processCatalog.processes.forEach((process) => {
    const option = document.createElement('option');
    option.value = process.id;
    option.textContent = process.name;
    element('process').append(option);
    const card = document.createElement('div');
    card.className = 'process-card';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'process-select';
    button.dataset.processId = process.id;
    button.textContent = process.name;
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => {
      newTask();
      element('process').value = process.id;
      describeProcess();
      element('prompt').placeholder = `Add inputs for ${process.name.toLowerCase()}…`;
      element('prompt').scrollIntoView({ block: 'center', behavior: 'smooth' });
      element('prompt').focus({ preventScroll: true });
    });
    const help = document.createElement('details');
    help.className = 'help';
    const summary = document.createElement('summary');
    summary.textContent = '?';
    summary.setAttribute('aria-label', `About ${process.name}`);
    const bubble = document.createElement('div');
    bubble.className = 'help-bubble';
    [
      `When: ${process.trigger}.`,
      `Inputs: ${process.inputs}.`,
      `Output: ${process.sections.join(' → ')}.`,
      `Template v${process.version} · Manual draft · Human review required.`,
    ].forEach((text) => {
      const paragraph = document.createElement('p');
      paragraph.textContent = text;
      bubble.append(paragraph);
    });
    help.append(summary, bubble);
    card.append(button, help);
    element('process-grid').append(card);
  });
  element('process-grid').setAttribute('aria-busy', 'false');
  element('dashboard').disabled = false;
  const describeProcess = () => {
    const process = processCatalog.processes.find((item) => item.id === element('process').value);
    document.querySelectorAll('.process-select').forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.processId === element('process').value));
    });
    element('prompt').placeholder = process ? `Add inputs for ${process.name.toLowerCase()}…` : 'Describe the outcome you need…';
    element('process-description').textContent = process
      ? `${process.name} · v${process.version}. Trigger: ${process.trigger}. Inputs: ${process.inputs}. Structure: ${process.sections.join(' → ')}. Style matches the Aether brochure; its claims are not an approved fact source.`
      : 'General task: no fixed document structure. Select a process to apply its versioned structure and design rules.';
  };
  element('process').addEventListener('change', describeProcess);
  describeProcess();
  element('mode-badge').textContent = configuration.mode === 'demo' ? 'Demo · No AWS calls' : 'AWS Bedrock';
  element('notice').textContent = configuration.mode === 'demo'
    ? 'Demo mode demonstrates execution only. Configure Bedrock for AI-generated work. Start the worker with python -m company_brain.worker.'
    : 'Local single-user preview. Bedrock model costs are capped using configured prices; infrastructure costs are separate.';
  element('budget').textContent = money(configuration.task_budget);
  element('runtime').textContent = `${configuration.max_seconds}s`;
  showGrants(configuration.allowed_tools);
  selectedTask = localStorage.getItem('brain.selectedTask');
  try {
    const saved = JSON.parse(localStorage.getItem('brain.pendingSubmission'));
    if (saved && typeof saved.objective === 'string' && typeof saved.key === 'string') {
      pendingSubmission = saved;
      element('prompt').value = saved.objective;
      element('process').value = saved.process_id || '';
      describeProcess();
    }
  } catch {
    localStorage.removeItem('brain.pendingSubmission');
  }
  await refresh();
  await refreshDiagnostics();
  setInterval(refreshDiagnostics, 5000);
  setInterval(refresh, 1500);
}
initialize().catch(showError);
