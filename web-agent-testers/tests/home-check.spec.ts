import { test, expect } from '@playwright/test';

test('daily work and navigation in the isolated UX fixture', async ({ page, baseURL }) => {
  test.skip(!['http://127.0.0.1:5120','http://127.0.0.1:5097','http://127.0.0.1:5098'].includes(baseURL ?? ''));

  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));

  // Login
  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.getByRole('button', { name: 'Kirjaudu' }).click();

  // Click navigation button and verify due-options visibility
  await page.locator('nav button:not(.page-toggle,.workspace-find)').first().click();
  await expect(page.locator('.due-options')).toBeVisible();
await expect(page.locator('.workspace-home section').nth(1)).toContainText('Ei vastausta'); // Not an array
await expect(page.locator('.workspace-home section').nth(1)).toContainText('Vastasi'); // Not an array
await expect(page.locator('.workspace-home section').nth(1)).not.toContainText('Later');
await expect(page.locator('.workspace-home section').first()).toContainText('Early'); // Using .first()

  // Test at different viewports and languages
  for (const width of [360, 1440]) {
    for (const lang of ['FI', 'EN']) {
      await page.setViewportSize({ width, height: 768 });

      // Switch language if needed
      if (lang === 'EN' && await page.locator('.language-switch').isVisible()) {
        await page.locator('.language-switch').click();
      }

      // Get expected texts based on language
      const texts = lang === 'FI'
        ? ['Kaikki (1)', 'Tänään (0)', 'Myöhässä (1)']
        : ['All (1)', 'Today (0)', 'Overdue (1)'];

      // Verify button texts
      const buttons = page.locator('.due-options button');
      await expect(buttons).toHaveText(texts);

      // Test Today button (should show 0 tasks)
      await buttons.nth(1).click();
      await expect(page.locator('.workspace-home section').first().locator('.daily-task')).toHaveCount(0);

      // Test Overdue button (should show at least one task)
      await buttons.nth(2).click();
      await expect(page.locator('.workspace-home section').first().locator('.daily-task')).toContainText('Early');

      // Reset to All
      await buttons.nth(0).click();

      // Verify no horizontal scrollbar
      const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
      const innerWidth = await page.evaluate(() => window.innerWidth);
      expect(scrollWidth).toBeLessThanOrEqual(innerWidth + 1);

      // Reset to Finnish after EN
      if (lang === 'EN') {
        await page.locator('.language-switch').first().click();
      }
    }
  }

  // Click second section button and verify URL
  await page.locator('.workspace-home section').nth(1).locator('button').first().click();
  await expect(page).toHaveURL(/\#pipeline$/);

  // Verify no errors occurred
  expect(errors).toEqual([]);
});
