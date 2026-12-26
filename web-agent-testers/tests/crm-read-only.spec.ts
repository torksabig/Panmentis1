import { expect, test, type Page } from '@playwright/test';

const email = process.env.OSSI_TEST_EMAIL;
const password = process.env.OSSI_TEST_PASSWORD;
if (!email || !password) throw new Error('Set OSSI_TEST_EMAIL and OSSI_TEST_PASSWORD to the local Ossi test account.');

async function signIn(page: Page) {
  await page.addInitScript(() => { if (!sessionStorage.getItem('test-lang-reset')) { localStorage.removeItem('ossi-language'); sessionStorage.setItem('test-lang-reset', '1'); } });
  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(email!);
  await page.getByLabel('Salasana').fill(password!);
  await page.getByRole('button', { name: 'Kirjaudu' }).click();
  await expect(page.getByRole('button', { name: 'Prospektit' })).toBeVisible();
  await page.getByRole('button', { name: 'Prospektit' }).click();
}

test('Finnish and English are available and language preference persists', async ({ page }) => {
  await signIn(page);
  await expect(page.getByRole('heading', { name: 'Prospektit' })).toBeVisible();
  await page.locator('.language-switch').first().click();
  await expect(page.getByRole('heading', { name: 'Prospects' })).toBeVisible();
  await expect(page.locator('.lead-head [role="columnheader"]')).toHaveText([
    'Company', 'Region', 'Segment', 'Contact', 'Owner', 'Stage', 'Next task', 'Source',
  ]);
  await page.locator('.toolbar input').fill('Marioff');
  await expect(page.getByText('1 company')).toBeVisible();
  await page.getByRole('button', { name: 'Marioff Corporation Oy' }).click();
  const drawer = page.locator('aside.drawer[aria-label="Company details"]');
  await expect(drawer.getByRole('heading', { name: 'Opportunity' })).toBeVisible();
  await expect(drawer.getByRole('heading', { name: 'Buying signal' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Prospects' })).toBeVisible();
  await page.getByRole('button', { name: 'Prospects' }).click();
  await expect(page.getByRole('heading', { name: 'Prospects' })).toBeVisible();
  await page.locator('.language-switch').first().click();
  await expect(page.getByRole('heading', { name: 'Prospektit' })).toBeVisible();
});

async function searchAndOpenMarioff(page: Page) {
  await page.getByLabel('Hae asiakkaita').fill('Marioff');
  await expect(page.getByText('1 yritys')).toBeVisible();
  await page.getByRole('button', { name: /Marioff Corporation Oy/ }).click();
  const drawer = page.locator('aside.drawer[aria-label="Asiakastiedot"]');
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole('heading', { name: 'Marioff Corporation Oy' })).toBeVisible();
  return drawer;
}

test('desktop list search and company details are usable', async ({ page }) => {
  await signIn(page);
  await expect(page.locator('.lead-head [role="columnheader"]')).toHaveText([
    'Yritys', 'Alue', 'Segmentti', 'Yhteyshenkilö', 'Omistaja', 'Vaihe', 'Seuraava tehtävä', 'Lähde',
  ]);
  const drawer = await searchAndOpenMarioff(page);
  await expect(drawer).toContainText('Juha Kuivalainen');
  await expect(drawer).toContainText('Ostosignaali');
  await expect(drawer).toContainText('Pilotin seuranta');
});

test('mobile company cards and full-width details fit the viewport', async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await signIn(page);
  await page.getByLabel('Hae asiakkaita').fill('Marioff');
  await expect(page.locator('.lead-head')).toBeHidden();
  const row = page.locator('.lead-row');
  await expect(row).toBeVisible();
  const rowBounds = await row.boundingBox();
  expect(rowBounds).not.toBeNull();
  expect(rowBounds!.width).toBeLessThanOrEqual(390);
  const before = await page.evaluate(() => ({ viewport: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth }));
  expect(before.scroll).toBeLessThanOrEqual(before.viewport + 1);
  const drawer = await searchAndOpenMarioff(page);
  const drawerBounds = await drawer.boundingBox();
  expect(drawerBounds).not.toBeNull();
  expect(drawerBounds!.width).toBeGreaterThanOrEqual(380);
  const after = await page.evaluate(() => ({ viewport: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth }));
  expect(after.scroll).toBeLessThanOrEqual(after.viewport + 1);
  await context.close();
});
