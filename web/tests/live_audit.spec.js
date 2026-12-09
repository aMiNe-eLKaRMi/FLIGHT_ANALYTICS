import { test, expect } from '@playwright/test';

const api = path => '/api/v1/' + path;
const pages = ['now', '5m', '15m', '30m', '1h', '6h', '24h'];
const fmt = value => value == null ? '—' : new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 }).format(value);

test('Temps réel : disponibilité, sélection et compteurs des sept périodes', async ({ page, request }) => {
  const availability = await (await request.get(api('stream/analytics?period=now'))).json();
  expect(availability.status).toBe('active');
  expect(availability.snapshot.source).toBe('OpenSky direct');
  await page.goto('/#live');
  const selector = page.getByRole('combobox', { name: 'Période des observations' });
  const values = new Map(availability.available_periods.map(item => [item.value, item.available]));
  for (const period of pages) {
    const option = selector.locator(`option[value="${period}"]`);
    await expect(option).toHaveCount(1);
    if (!values.get(period)) {
      await expect(option).toBeDisabled();
      await expect(option).toContainText('indisponible');
      continue;
    }
    await expect(option).toBeEnabled();
    let result;
    if (period === 'now') {
      result = availability;
    } else {
      const response = page.waitForResponse(response => {
        const url = new URL(response.url());
        return url.pathname === api('stream/analytics') && url.searchParams.get('period') === period;
      });
      await selector.selectOption(period);
      result = await (await response).json();
    }
    expect(result.status).toBe('active');
    expect(result.selected_coverage.full).toBe(true);
    for (const [label, value] of [
      ['Aéronefs observés maintenant', result.metrics.current_aircraft],
      ['En vol', result.metrics.airborne], ['Au sol', result.metrics.ground],
      ['Aéronefs distincts', result.metrics.distinct_aircraft],
      ['Observations valides', result.metrics.observations],
      ['Altitude moyenne', result.metrics.mean_altitude], ['Vitesse moyenne', result.metrics.mean_speed],
      ['Événements observés', result.metrics.events],
    ]) {
      await expect(page.locator('.metric').filter({ hasText: label }).locator('strong')).toContainText(fmt(value));
    }
    const markers = page.locator('.aircraft-marker');
    await expect(markers).toHaveCount(result.positions.length);
  }
  await expect(page.getByText(/Période réellement couverte/)).toBeVisible();
  if (values.get('1h')) {
    const hour = await (await request.get(api('stream/analytics?period=1h'))).json();
    const trajectories = Object.values(hour.positions.reduce((groups, point) => {
      (groups[point.icao24] ||= []).push(point);
      return groups;
    }, {})).filter(track => track.length > 1).length;
    await selector.selectOption('1h');
    await expect(page.locator('.leaflet-container path.leaflet-interactive')).toHaveCount(trajectories);
  }
  await page.getByRole('group', { name: 'Mode d’analyse' }).getByRole('link', { name: 'Historique' }).click();
  await expect(page.locator('.source')).toContainText('BTS');
  await expect(page.locator('.source')).not.toContainText('OpenSky');
  await page.getByRole('group', { name: 'Mode d’analyse' }).getByRole('link', { name: 'Temps réel' }).click();
  await expect(page.locator('.source')).toContainText('OpenSky · ADS-B');
  await expect(page.locator('.source')).not.toContainText('BTS');
});

test('Carte live : recherche, pays, altitude, vitesse, état et remise à zéro', async ({ page, request }) => {
  const result = await (await request.get(api('stream/analytics?period=now'))).json();
  const points = result.positions;
  expect(points.length).toBeGreaterThan(0);
  await page.goto('/#live');
  const markers = page.locator('.aircraft-marker');
  await expect(markers).toHaveCount(points.length);
  const search = page.getByRole('textbox', { name: 'Rechercher ICAO24 ou indicatif' });
  const target = points.find(point => point.callsign?.trim()) || points[0];
  const term = target.callsign?.trim() || target.icao24;
  await search.fill(term);
  await expect(markers).toHaveCount(points.filter(point =>
    point.icao24?.toLowerCase().includes(term.toLowerCase()) || point.callsign?.toLowerCase().includes(term.toLowerCase())).length);
  await search.fill('');

  const country = points.find(point => point.origin_country)?.origin_country;
  if (country) {
    await page.getByRole('combobox', { name: 'Pays OpenSky' }).selectOption(country);
    await expect(markers).toHaveCount(points.filter(point => point.origin_country === country).length);
    await page.getByRole('combobox', { name: 'Pays OpenSky' }).selectOption('');
  }
  const altitudes = points.map(point => point.altitude).filter(Number.isFinite);
  const speeds = points.map(point => point.velocity).filter(Number.isFinite);
  if (altitudes.length) {
    const minimum = Math.max(...altitudes) + 1;
    await page.getByLabel('Altitude min. (m)').fill(String(minimum));
    await expect(markers).toHaveCount(0);
    await page.getByLabel('Altitude min. (m)').fill('');
    await page.getByLabel('Altitude max. (m)').fill(String(Math.min(...altitudes)));
    await expect(markers).toHaveCount(points.filter(point => point.altitude != null && point.altitude <= Math.min(...altitudes)).length);
    await page.getByLabel('Altitude max. (m)').fill('');
  }
  if (speeds.length) {
    const minimum = Math.max(...speeds) + 1;
    await page.getByLabel('Vitesse min. (m/s)').fill(String(minimum));
    await expect(markers).toHaveCount(0);
    await page.getByLabel('Vitesse min. (m/s)').fill('');
    await page.getByLabel('Vitesse max. (m/s)').fill(String(Math.min(...speeds)));
    await expect(markers).toHaveCount(points.filter(point => point.velocity != null && point.velocity <= Math.min(...speeds)).length);
    await page.getByLabel('Vitesse max. (m/s)').fill('');
  }
  const air = points.filter(point => point.on_ground === false).length;
  const ground = points.filter(point => point.on_ground === true).length;
  const state = page.getByRole('combobox', { name: 'État de vol' });
  await state.selectOption('air');
  await expect(markers).toHaveCount(air);
  await state.selectOption('ground');
  await expect(markers).toHaveCount(ground);
  await state.selectOption('all');
  await page.getByRole('button', { name: 'Réinitialiser' }).click();
  await expect(search).toHaveValue('');
  await expect(page.getByRole('combobox', { name: 'Pays OpenSky' })).toHaveValue('');
  await expect(state).toHaveValue('all');
  await expect(page.getByLabel('Altitude min. (m)')).toHaveValue('');
  await expect(page.getByLabel('Altitude max. (m)')).toHaveValue('');
  await expect(page.getByLabel('Vitesse min. (m/s)')).toHaveValue('');
  await expect(page.getByLabel('Vitesse max. (m/s)')).toHaveValue('');
  await expect(page.getByRole('combobox', { name: 'Zone observée' })).toHaveValue('');
  await expect(page.getByRole('combobox', { name: 'Période des observations' })).toHaveValue('now');
  await expect(markers).toHaveCount(points.length);
});

test('Carte live : le centre et le zoom survivent à une nouvelle observation', async ({ page }) => {
  test.setTimeout(30000);
  let injectNextCapture = false;
  await page.route('**/api/v1/stream/analytics*', async route => {
    const response = await route.fetch();
    const data = await response.json();
    if (injectNextCapture && data.positions.length) {
      const changed = { ...data.positions[0], icao24: 'audit001',
        latitude: Math.max(-80, Math.min(80, data.positions[0].latitude + 1)),
        longitude: Math.max(-170, Math.min(170, data.positions[0].longitude + 1)),
        event_time: new Date().toISOString() };
      data.positions = [...data.positions, changed];
      injectNextCapture = false;
    }
    await route.fulfill({ response, json: data });
  });
  await page.goto('/#live');
  const map = page.locator('.leaflet-container');
  await expect(map).toBeVisible();
  const markers = page.locator('.aircraft-marker');
  const initialCount = await markers.count();
  await map.getByRole('button', { name: 'Zoom in' }).click();
  const box = await map.boundingBox();
  await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.78, box.y + box.height * 0.62, { steps: 5 });
  await page.mouse.up();
  await page.waitForTimeout(1200);
  const geometry = () => map.locator('svg path').first().getAttribute('d');
  const before = await geometry();
  expect(before).toBeTruthy();
  injectNextCapture = true;
  const updated = page.waitForResponse(response => response.url().includes('/api/v1/stream/analytics?'));
  await updated;
  await expect(markers).toHaveCount(initialCount + 1);
  await expect.poll(geometry, { timeout: 5000 }).toBe(before);
});
