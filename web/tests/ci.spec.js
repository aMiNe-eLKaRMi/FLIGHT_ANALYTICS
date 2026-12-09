import { test, expect } from '@playwright/test';

test('fixture CI : interface, proxy FastAPI, filtres et réseau Spark', async ({ page, request }) => {
  const overview = await request.get('/api/v1/overview');
  expect(overview.ok()).toBe(true);
  expect(await overview.json()).toMatchObject({ flights: 1280, source: 'Simulation' });
  await page.goto('/');
  const flights = page.locator('.metric').filter({ hasText: 'Vols recensés' }).locator('strong');
  await expect(flights).toHaveText(/1\s280/);
  await page.getByRole('textbox', { name: 'Aéroport', exact: true }).fill('ATL');
  await page.getByRole('button', { name: 'Appliquer' }).click();
  await expect(flights).toHaveText(/^(8[0-9]{2})$/);
  await page.getByRole('link', { name: 'Réseau', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Aéroports les plus connectés' })).toBeVisible();
  await expect(page.getByRole('cell', { name: 'ATL', exact: true }).first()).toBeVisible();
});

test('régression : mode live sans données et états vides explicites', async ({ page }) => {
  await page.route('**/api/v1/stream/analytics*', route => route.fulfill({ json: {
    period:'now', zone:null, status:'no_data', service:null,
    coverage:{from:null,to:null,windows:0,seconds:0}, selected_coverage:{from:null,to:null,full:false},
    available_periods:[{value:'now',label:'Maintenant',available:true},
      {value:'5m',label:'5 min',available:false},{value:'15m',label:'15 min',available:false},
      {value:'30m',label:'30 min',available:false},{value:'1h',label:'1 h',available:false},
      {value:'6h',label:'6 h',available:false},{value:'24h',label:'24 h',available:false}],
    metrics:{}, timeline:[], country_distribution:[], positions:[], snapshot:null,
  }}));
  await page.setViewportSize({width:390,height:844});
  await page.goto('/#live');
  await expect(page.getByRole('heading',{name:'Observations'})).toBeVisible();
  await expect(page.getByText('Aucune capture OpenSky reçue.')).toBeVisible();
  await expect(page.locator('nav a[aria-current="page"]')).toBeInViewport();
  const periods=page.getByRole('combobox',{name:'Période des observations'});
  await expect(periods.locator('option[value="24h"]')).toBeDisabled();
});

test('régression : survol et focus du menu lisibles en thème clair', async ({ page }) => {
  await page.goto('/');
  await page.locator('html').evaluate(html=>{html.dataset.theme='light';});
  const links=page.locator('nav a');
  for(let index=0;index<await links.count();index++) {
    const link=links.nth(index);
    await link.hover();
    const colors=await link.evaluate(element=>({foreground:getComputedStyle(element).color,
      background:getComputedStyle(element).backgroundColor}));
    const channel=value=>(value.match(/[\d.]+/g)||[]).slice(0,3).map(Number).map(v=>v/255)
      .map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
      .reduce((sum,v,index)=>sum+v*[.2126,.7152,.0722][index],0);
    const [light,dark]=[channel(colors.foreground),channel(colors.background)].sort((a,b)=>b-a);
    expect((light+.05)/(dark+.05)).toBeGreaterThanOrEqual(4.5);
  }
  await page.keyboard.press('Tab');
  await expect(page.locator(':focus-visible')).toBeVisible();
});
