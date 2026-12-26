import {test,expect} from '@playwright/test';
test('start, pause, inject and stop',async({page})=>{
 await page.goto('/'); await expect(page.getByText('Infrastructure topology')).toBeVisible();
 await page.getByRole('button',{name:'Start',exact:true}).click();
 await expect(page.getByText('RUNNING',{exact:false}).first()).toBeVisible();
 await page.getByRole('button',{name:'Pause',exact:true}).click();
 await page.getByRole('button',{name:'Inject failure'}).click();
 await page.getByRole('button',{name:'Stop',exact:true}).click();
 await expect(page.getByText('STOPPED',{exact:false}).first()).toBeVisible();
});
