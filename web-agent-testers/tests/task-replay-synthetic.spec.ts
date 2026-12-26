import { test, expect } from '@playwright/test';

test("Task replay synthetic regression", async ({ page }) => {
  test.skip(
    process.env.BASE_URL !== 'http://127.0.0.1:5138' || !process.env.OSSI_PREVIEW_EMAIL || !process.env.OSSI_PREVIEW_PASSWORD,
    'synthetic preview only'
  );

  await page.addInitScript(() => localStorage.setItem('ossi-language', 'en'));

  await page.goto('/app/ossi/tasks', {
    waitUntil: 'networkidle',
    timeout: 5000
  });

  await page.getByLabel('Email').fill(process.env.OSSI_PREVIEW_EMAIL!);
  await page.getByLabel('Password').fill(process.env.OSSI_PREVIEW_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();

  await page.getByRole('button', { name: 'Tasks', exact: true }).click();

  const requestIds: string[] = [];
  await page.route('**/api/ossi/v1/work', async route => {
    if (route.request().method() !== 'POST') return route.continue();

    const postData = route.request().postDataJSON();
    requestIds.push(postData.request_id);

    const response = await route.fetch();
    expect(response.ok()).toBe(true);
    if (requestIds.length === 1) await route.abort('failed');
    else if (!response.ok()) throw new Error('POST failed');
    else await route.fulfill({ response: response });
  });

  await page.getByRole('button', { name: '＋ New task', exact: true }).click();
  const title = `Manual test ${Date.now()}`;
  await page.getByLabel('Task title').fill(title);
  await page.getByRole('button', { name: 'Create task', exact: true }).click();

  await expect(page.locator('text=Save failed. Check the fields or refresh the list.')).toBeVisible();
  await page.getByRole('button', { name: 'Create task', exact: true }).click();

  const titleRows = page.locator('.daily-task strong', { hasText: title });
  await expect(titleRows).toHaveCount(1);
  await page.reload();
  await expect(titleRows).toHaveCount(1);

  expect(requestIds.length >= 2 && requestIds[0] === requestIds[1] && requestIds[0].length > 0).toBe(true);

  await page.getByRole('button', { name: '＋ New task', exact: true }).click();
  await page.getByLabel('Task title').fill(title);
  await page.getByRole('button', { name: 'Create task', exact: true }).click();

  await expect(titleRows).toHaveCount(2);
  await page.reload();
  await expect(titleRows).toHaveCount(2);

  expect(requestIds.length).toBe(3);
  expect(requestIds[2] !== requestIds[1]).toBe(true);
});
