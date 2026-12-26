import {test, expect} from '@playwright/test';
test('isolated rubric and reload',async({page,baseURL})=>{
  test.skip(baseURL!=='http://127.0.0.1:5095'||process.env.OSSI_SYNTHETIC!=='1');
  await page.goto('/app/ossi/crm');
  await page.getByLabel('Sähköposti').fill(process.env.OSSI_TEST_EMAIL!);
  await page.getByLabel('Salasana').fill(process.env.OSSI_TEST_PASSWORD!);
  await page.locator('form button').last().click();
  for(const width of [1440,768,390,320]){
    await page.setViewportSize({width,height:840});
    for(const lang of ['fi','en']){
      if(await page.locator('html').getAttribute('lang')!==lang) await page.locator('.language-switch').first().click();
      await page.getByRole('button',{name:lang==='fi'?'Prospektit':'Prospects',exact:true}).click();
      await page.locator('.lead-company').first().click();
      const box = page.locator('details.icp:not([id])');
      await box.locator('summary').first().click();
      if(width===1440 && lang==='fi'){
        await box.locator('select').nth(0).selectOption('5');
        await box.locator('select').nth(1).selectOption('0');
        await expect(box).toContainText('56/100');
        if(await box.locator('.primary').isEnabled()){
          await box.locator('.primary').click();
          await expect(page.locator('.lead-company').first()).toContainText('56/100');
        }
        await page.reload();
        await page.getByRole('button',{name:'Prospektit',exact:true}).click();
        await page.locator('.lead-company').first().click();
        await box.locator('summary').first().click();
      }
      await expect(box).toContainText('56/100');
      await expect(box.locator('select').nth(1)).toHaveValue('0');
      await box.scrollIntoViewIfNeeded();
      await page.screenshot({path:'../'+lang+width+'.png'});
      expect(await page.locator('.drawer').evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
      await box.locator('summary').first().focus();
      await page.keyboard.press('Escape');
      await expect(box).toHaveCount(0);
    }
  }
});
