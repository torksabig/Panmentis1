const reviewElement = (id) => document.getElementById(id);
const artifactId = reviewElement('quality-review').dataset.artifactId;
const reviewPath = `/api/artifacts/${encodeURIComponent(artifactId)}`;
let savedReview = null;
let busy = false;
let dirty = false;

async function reviewApi(suffix, payload) {
  const response = await fetch(reviewPath + suffix, payload ? {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Company-Brain': '1' }, body: JSON.stringify(payload),
  } : {});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Review request failed');
  return body;
}

function renderReview(body) {
  savedReview = body.review;
  dirty = false;
  reviewElement('review-status').textContent = savedReview.status.replaceAll('_', ' ');
  reviewElement('review-version').textContent = `Standard ${savedReview.standard_version} · Checker ${savedReview.checker_version} · Draft ${savedReview.artifact_hash.slice(0, 12)}`;
  reviewElement('limitations').textContent = savedReview.limitations;
  reviewElement('findings').replaceChildren(...savedReview.findings.map((finding) => {
    const item = document.createElement('li');
    item.className = finding.severity;
    item.textContent = `${finding.severity.toUpperCase()} · ${finding.rule_id} · ${finding.location}: ${finding.message} ${finding.correction}`;
    return item;
  }));
  const manual = savedReview.manual_review;
  reviewElement('reviewer').value = manual.reviewer || '';
  reviewElement('review-notes').value = manual.notes || '';
  reviewElement('evidence').checked = Boolean(manual.evidence);
  reviewElement('layout').checked = Boolean(manual.layout);
  reviewElement('unpriced-scope').checked = Boolean(manual.unpriced_scope);
  reviewElement('approve').disabled = savedReview.status !== 'ready_for_human_review';
  reviewElement('decision-history').replaceChildren(...body.decisions.map((decision) => {
    const item = document.createElement('li');
    item.textContent = `${decision.decision.replaceAll('_', ' ')} · ${decision.reviewer} · ${new Date(decision.created_at * 1000).toLocaleString()} · ${decision.valid ? 'Current document approval (24-hour expiry)' : 'Not an active approval'} · ${decision.notes}`;
    return item;
  }));
}

async function performReview(action) {
  if (busy) return;
  busy = true;
  reviewElement('review-error').hidden = true;
  const buttons = [...reviewElement('review-form').querySelectorAll('button')];
  buttons.forEach((button) => { button.disabled = true; });
  try { await action(); } catch (error) {
    reviewElement('review-error').textContent = error.message;
    reviewElement('review-error').hidden = false;
  } finally {
    busy = false;
    buttons.forEach((button) => { button.disabled = false; });
    reviewElement('approve').disabled = dirty || savedReview?.status !== 'ready_for_human_review';
  }
}

reviewElement('review-form').addEventListener('submit', (event) => {
  event.preventDefault();
  performReview(async () => {
    const body = await reviewApi('/review', {
      reviewer: reviewElement('reviewer').value, notes: reviewElement('review-notes').value,
      evidence: reviewElement('evidence').checked, layout: reviewElement('layout').checked,
      unpriced_scope: reviewElement('unpriced-scope').checked,
    });
    renderReview(body);
    reviewElement('decision-result').textContent = 'Human review saved. Any earlier document approval is superseded.';
  });
});

for (const [buttonId, decision] of [['approve', 'approve'], ['request-changes', 'request_changes']]) {
  reviewElement(buttonId).addEventListener('click', () => {
    if (!reviewElement('review-form').reportValidity() || !savedReview) return;
    performReview(async () => {
      await reviewApi('/decision', { review_id: savedReview.id, decision,
        reviewer: reviewElement('reviewer').value, notes: reviewElement('review-notes').value });
      renderReview(await reviewApi('/review'));
      reviewElement('decision-result').textContent = decision === 'approve'
        ? 'Exact saved document approved locally for 24 hours. No message or Notion write was performed.'
        : 'Corrections requested and logged. Create a new proposal task with these corrections; this draft stays unchanged.';
    });
  });
}

reviewElement('review-form').addEventListener('input', () => { dirty = true; reviewElement('approve').disabled = true; });
performReview(async () => renderReview(await reviewApi('/review')));
