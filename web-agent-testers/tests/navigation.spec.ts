import { test, expect } from '@playwright/test';

test('daily work and navigation in the isolated UX fixture',async({page,baseURL})=>{
  test.skip(baseURL!=='http://127.0.0.1:5097');
  const errors:string[]=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.getByRole('button',{name:'Kirjaudu'}).click();
  const nav=page.locator('nav button:not(.page-toggle)');
  await expect(nav).toHaveCount(10);
  const toggle=page.locator('.page-toggle');
  const pages=page.locator('#home-pages');
  await nav.nth(1).click();
  await toggle.click();
  await expect(pages).toBeHidden();
  await expect(page.locator('main h1')).toHaveText('Prospektit');
  await page.reload();
  await expect(toggle).toHaveAttribute('aria-expanded','false');
  await nav.first().click();
  await expect(pages).toBeVisible();
  await page.reload();
  await expect(pages).toBeVisible();
  await page.getByLabel('Hae asiakkaita').fill('Example Oy');
  await page.getByRole('button',{name:/Later/}).click();
  await expect(page.locator('.drawer details[open] summary')).toContainText('Later');
  await page.keyboard.press('Escape');
  await nav.nth(3).click();
  await page.getByLabel('Hae asiakkaita').fill('sam@example.test');
  await expect(page.locator('.daily-task')).toHaveCount(1);
  await expect(page.locator('.daily-task')).toContainText('Sam Sample');
  await nav.nth(4).click();
  await expect(page.locator('.daily-task')).toHaveCount(2);
  await expect(page.locator('.daily-task').first()).toContainText('Ei vastausta');
  await nav.first().click();
  await expect(page.getByLabel('Hae asiakkaita')).toHaveValue('Example Oy');
  for(const width of [1440,390,320]){
    await page.setViewportSize({width,height:844});
    for(let language=0;language<2;language++){
      for(let i=0;i<10;i++){
        await nav.nth(i).click();
        await expect(page.locator('main h1')).toHaveText(await nav.nth(i).innerText());
        expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),width+' '+i).toBeLessThanOrEqual(1);
      }
      await page.locator('.language-switch').first().click();
    }
  }
  expect(errors).toEqual([]);
});
