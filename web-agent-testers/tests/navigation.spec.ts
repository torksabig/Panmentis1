import { test, expect } from '@playwright/test';

test('daily work and navigation in the isolated UX fixture',async({page,baseURL})=>{
  test.skip(!['http://127.0.0.1:5120','http://127.0.0.1:5097','http://127.0.0.1:5098'].includes(baseURL??''));
  const errors:string[]=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.getByRole('button',{name:'Kirjaudu'}).click();
  const nav=page.locator('nav button:not(.page-toggle,.workspace-find)');
  await expect(nav).toHaveCount(13);
  await nav.first().click();
  await expect(page).toHaveURL(/ossi\/home$/);
  await page.reload();
  await expect(page.locator('main h1')).toHaveText('Koti');
  await expect(page.locator('main')).toContainText('Early');
  await expect(page.locator('main')).not.toContainText('Later');
  await page.goBack();
  await expect(page.locator('main h1')).toHaveText('CRM');
  const toggle=page.locator('.page-toggle');
  const pages=page.locator('#home-pages');
  await nav.nth(3).click();
  await toggle.click();
  await expect(pages).toBeHidden();
  await expect(page.locator('main h1')).toHaveText('Prospektit');
  await page.reload();
  await expect(toggle).toHaveAttribute('aria-expanded','false');
  await nav.nth(2).click();
  await expect(pages).toBeVisible();
  await page.reload();
  await expect(pages).toBeVisible();
  await page.getByLabel('Hae asiakkaita').fill('Example Oy');
  await page.getByRole('button',{name:/Later/}).click();
  await expect(page.locator('.drawer details[open] summary')).toContainText('Later');
  await page.keyboard.press('Escape');
  await nav.nth(5).click();
  await page.getByLabel('Hae asiakkaita').fill('sam@example.test');
  await expect(page.locator('.daily-task')).toHaveCount(1);
  await expect(page.locator('.daily-task')).toContainText('Sam Sample');
  await nav.nth(6).click();
  await expect(page.locator('.daily-task')).toHaveCount(2);
  await expect(page.locator('.daily-task').first()).toContainText('Ei vastausta');
  await nav.nth(2).click();
  await expect(page.getByLabel('Hae asiakkaita')).toHaveValue('Example Oy');
  for(const width of [1440,768,390,320]){
    await page.setViewportSize({width,height:844});
    for(let language=0;language<2;language++){
      for(let i=0;i<13;i++){
        await nav.nth(i).click();
        const expectedTitle = await nav.nth(i).evaluate(el => {
          const copy = el.cloneNode(true) as HTMLElement;
          copy.querySelectorAll('.work-count').forEach(node => node.remove());
          return copy.innerText.trim();
        });
        await expect(page.locator('main h1')).toHaveText(expectedTitle);
        expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),width+' '+i).toBeLessThanOrEqual(1);
      }
      await page.locator('.language-switch').first().click();
    }
  }
  expect(errors).toEqual([]);
});
