import {test, expect} from '@playwright/test';

test('ranked workspace search and keyboard selection', async ({page, baseURL}) => {
  test.skip(baseURL !== 'http://127.0.0.1:5137' || process.env.OSSI_SYNTHETIC !== '1');

  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.getByRole('button', {name:'Kirjaudu'}).click();
  await page.locator('.language-switch').first().click();

  await page.locator('.workspace-find').click();

  const search = page.getByRole('combobox', {name:'Search workspace'});
  await search.fill('Example Oy');

  const options = page.getByRole('option');
  await expect(options.first()).toContainText('Example Oy');
  await expect(options.first()).toHaveAttribute('aria-selected','true');

  await search.press('ArrowDown');
  await expect(options.nth(1)).toHaveAttribute('aria-selected','true');

  await search.fill('sam@example.test');
  await expect(options.first()).toContainText('Sam Sample');
  await search.press('Enter');

  await expect(page.locator('.drawer')).toContainText('Example Oy');

  await page.keyboard.press('Escape');
  await page.locator('.workspace-find').click();
  await search.fill('no-matching-record-xyz');
  await expect(page.getByText('No results')).toBeVisible();
  await search.press('Escape');
  await expect(page.locator('.work-search')).toHaveCount(0);
});
