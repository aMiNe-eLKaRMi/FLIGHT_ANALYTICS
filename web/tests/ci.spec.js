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
