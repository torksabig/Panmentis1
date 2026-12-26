import {test, expect} from '@playwright/test';

test('Inbox filters assigned tasks by due date', async ({page, baseURL}) => {
  test.skip(baseURL !== 'http://127.0.0.1:5137' ||
    process.env.OSSI_SYNTHETIC !== '1');

  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.getByRole('button', {name:'Kirjaudu'}).click();
  await page.locator('.language-switch').first().click();

  await page.locator('nav button').filter({hasText:'Inbox'}).first().click();

  const list = page.locator('.daily-work');
await expect(list.getByText('Early', { exact: true })).toHaveCount(1);
await page.reload();
await expect(list.getByText('Early', { exact: true })).toHaveCount(1);

  await expect(list).toContainText('Early');
  await expect(list).not.toContainText('Later');

  await page.getByRole('button', {name:/^Overdue ·/}).click();
  await expect(list).toContainText('Early');

  await page.getByRole('button', {name:/^Today ·/}).click();
  await expect(list).not.toContainText('Early');

  await page.getByRole('button', {name:/^Upcoming ·/}).click();
  await expect(list).not.toContainText('Early');
});
