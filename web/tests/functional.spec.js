import { test, expect } from '@playwright/test';
import fs from 'node:fs/promises';

const overview = '/api/v1/overview';
const screenshots = process.env.FLIGHT_SCREENSHOT_DIR || '../reports/screenshots';
const fmt = value => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 }).format(value);
const pages = {overview:'Vue d’ensemble',traffic:'Trafic',delays:'Retards',
  prediction:'Prédiction',live:'Observations',network:'Réseau',quality:'Qualité des données'};
const escape = value => String(value).replace(/[.*+?^$${}()|[\]\\]/g,'\\$&').replace(/\s/g,'\\s');

function requestOn(page, path, query = {}) {
  return page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname === '/api/v1/' + path && Object.entries(query).every(([key,value]) => url.searchParams.get(key) === value);
  });
}
function metric(page, label) {
  return page.locator('.metric').filter({hasText: label}).locator('strong');
}
async function selectPage(page, key) {
  await page.getByRole('link', {name:pages[key], exact:true}).click();
  await expect(page.getByRole('heading',{name:pages[key],exact:true})).toBeVisible();
}
async function json(request, path) {
  const response = await request.get(path);
  expect(response.ok()).toBe(true);
  return response.json();
}

test('Overview : filtres combinés, période, suppression et état vide', async ({ page, request }) => {
  const total = await json(request, overview);
  const from = total.first_day;
  await page.goto('/');
  await expect(metric(page,'Vols recensés')).toHaveText(new RegExp(escape(fmt(total.flights))));
  await expect(metric(page,'Vols annulés')).toHaveText(new RegExp(escape(fmt(total.cancelled))));
  await expect(metric(page,'Aéroports')).toHaveText(fmt(total.airports));
  await expect(metric(page,'Taux de retard')).toContainText(new RegExp(escape(fmt(total.delay_rate))));
  await page.getByLabel('Du',{exact:true}).fill(from);
  await page.getByLabel('Au',{exact:true}).fill(from);
  await page.getByRole('textbox',{name:'Aéroport',exact:true}).fill('JFK');
  await page.getByRole('textbox',{name:'Compagnie',exact:true}).fill('AA');
  await page.getByRole('textbox',{name:'Pays de départ',exact:true}).fill('US');
  const wait = requestOn(page,'overview',{from,to:from,airline:'AA',airport:'JFK',country:'US'});
  await page.getByRole('button',{name:'Appliquer'}).click();
  const filtered = await (await wait).json();
  expect(filtered.flights).toBeGreaterThan(0);
  expect(filtered.flights).toBeLessThan(total.flights);
  await expect(metric(page,'Vols recensés')).toHaveText(new RegExp(escape(fmt(filtered.flights))));
  await page.getByRole('button',{name:'Effacer'}).click();
  await expect(metric(page,'Vols recensés')).toHaveText(new RegExp(escape(fmt(total.flights))));
  await page.getByRole('textbox',{name:'Pays de départ',exact:true}).fill('ZZ');
  await page.getByRole('button',{name:'Appliquer'}).click();
  await expect(metric(page,'Vols recensés')).toHaveText('0');
  await expect(page.getByText('Aucune liaison pour ces filtres.')).toBeVisible();
});

test('Trafic : modes de regroupement, pagination et arrivées/départs', async ({ page }) => {
  await page.goto('/#traffic');
  const group = page.getByRole('combobox');
  for (const code of ['month','country','origin','destination','carrier','day']) {
    const waiting = requestOn(page,'traffic',{by:code});
    await group.selectOption(code);
    const data = await (await waiting).json();
    const first = data.items[0];
    expect(first.flights).toBeGreaterThan(0);
    await expect(page.getByRole('cell',{name:first.period,exact:true})).toBeVisible();
  }
  const next = requestOn(page,'traffic',{page:'2'});
  await page.getByRole('button',{name:'Suivant'}).click();
  expect((await (await next).json()).page).toBe(2);
  await expect(page.getByText('Page 2',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Précédent'}).click();
  await expect(page.getByText('Page 1',{exact:true})).toBeVisible();
  await page.getByRole('textbox',{name:'Aéroport',exact:true}).fill('JFK');
  const airport = requestOn(page,'airports/JFK/traffic');
  await page.getByRole('button',{name:'Appliquer'}).click();
  const data = await (await airport).json();
  expect(data.items[0].departures).toBeGreaterThan(0);
  await expect(page.getByRole('heading',{name:'Départs et arrivées · JFK'})).toBeVisible();
});

test('Dates hors couverture : 2026 est sélectionnable et signalée sans inventer de vols', async ({ page }) => {
  await page.goto('/#traffic');
  await expect(page.getByText(/^Période disponible :/)).toBeVisible();
  await page.getByLabel('Du',{exact:true}).fill('2026-01-01');
  await page.getByLabel('Au',{exact:true}).fill('2026-12-31');
  await page.getByRole('button',{name:'Appliquer'}).click();
  await expect(page.getByRole('alert')).toContainText('Les dates hors plage ne renverront aucun vol.');
  await expect(page.getByText('Aucune donnée dans cette période.')).toBeVisible();
  await expect(page.getByRole('cell',{name:/2026/})).toHaveCount(0);
});

test('Retards : distribution, médiane et export CSV filtré', async ({ page, request }) => {
  const airlineResponse = requestOn(page, 'airlines/performance');
  await page.goto('/#delays');
  expect((await airlineResponse).ok()).toBe(true);
  const total = await json(request, overview);
  const delays = await json(request,'/api/v1/delays');
  expect(Object.values(delays.distribution).reduce((a,b)=>a+b,0)).toBe(total.known_delay);
  await expect(page.getByRole('columnheader',{name:'Retard médian'})).toBeVisible();
  await expect(page.getByRole('columnheader',{name:'Déroutements'})).toBeVisible();
  await expect(page.locator('.recharts-bar-rectangle').first()).toBeVisible();
  await page.locator('.recharts-bar-rectangle').first().hover();
  await expect(page.locator('.recharts-tooltip-wrapper').last()).toBeVisible();
  await page.getByRole('textbox',{name:'Compagnie',exact:true}).fill('AA');
  const rq = requestOn(page, 'airlines/performance', {airline:'AA'});
  await page.getByRole('button',{name:'Appliquer'}).click();
  const data = await (await rq).json();
  expect(data.items).toHaveLength(1);
  const aa = data.items[0];
  await expect(page.getByRole('row').filter({has:page.getByRole('cell',{name:'AA',exact:true})}))
    .toContainText(new RegExp(escape(fmt(aa.median_delay) + ' min')));
  const download = page.waitForEvent('download');
  await page.getByRole('link',{name:'Exporter CSV'}).click();
  const file = await (await download).path();
  const rows = (await fs.readFile(file,'utf8')).trim().split(/\r?\n/);
  expect(rows[0]).toMatch(/^day,flights,cancelled/);
  expect(rows.slice(1).reduce((sum,row)=>sum + Number(row.split(',')[1]),0)).toBe(aa.flights);
});

test('Prédiction : requête réelle, résultat variable et rejet des aéroports identiques', async ({ page, request }) => {
  const model = await json(request,'/api/v1/model');
  await page.goto('/#prediction');
  const combo = name => page.getByRole('combobox',{name,exact:true});
  const origin = model.levels.origin.find(code=>model.levels.destination.includes(code));
  const destination = model.levels.destination.find(code=>code!==origin);
  await combo('Compagnie').selectOption(model.levels.carrier[0]);
  await combo('Départ').selectOption(origin);
  await combo('Arrivée').selectOption(destination);
  await page.getByRole('spinbutton',{name:'Distance (miles)'}).fill(String(Math.max(model.distance_min,1000)));
  const results = [];
  for (const departure of ['06:15','13:30','21:00']) {
    await page.locator('input[type=time]').fill(departure);
    const reply = requestOn(page,'predictions/delay');
    await page.getByRole('button',{name:'Estimer le risque'}).click();
    const response = await reply;
    expect(response.ok()).toBe(true);
    const data = await response.json();
    expect(response.request().postDataJSON().scheduled_dep).toBe(Number(departure.replace(':','')));
    await expect(page.locator('.prediction-result strong')).toHaveText(new RegExp(escape(fmt(data.probability*100)+' %')));
    results.push(data.probability);
  }
  expect(new Set(results).size).toBeGreaterThan(1);
  await combo('Arrivée').selectOption(origin);
  const invalid = requestOn(page,'predictions/delay');
  await page.getByRole('button',{name:'Estimer le risque'}).click();
  expect((await invalid).status()).toBe(422);
  await expect(page.getByText(/les deux aéroports/)).toBeVisible();
});

test('Observations : zones, marqueurs, détails et requête automatique', async ({ page, request }) => {
  const state = await json(request,'/api/v1/stream/status');
  expect(state.snapshot.positions.length).toBeGreaterThan(0);
  const analytics = await json(request,'/api/v1/stream/analytics?period=now');
  expect(analytics.metrics.current_aircraft).toBe(state.snapshot.positions.length);
  expect(analytics.positions.length).toBeGreaterThan(0);
  expect(analytics.available_periods.find(item=>item.value==='now').available).toBe(true);
  await page.goto('/#live');
  await expect(page.getByRole('group',{name:'Mode d’analyse'}).getByRole('link',{name:'Temps réel'})).toHaveAttribute('aria-current','page');
  await expect(page.getByRole('combobox',{name:'Période des observations'})).toBeVisible();
  await expect(page.getByText('Aéronefs observés maintenant',{exact:true})).toBeVisible();
  await expect(page.getByRole('textbox',{name:'Rechercher ICAO24 ou indicatif'})).toBeVisible();
  const aircraft=analytics.positions[0];
  await page.getByRole('textbox',{name:'Rechercher ICAO24 ou indicatif'}).fill(aircraft.icao24);
  await expect(page.locator('.aircraft-marker')).toHaveCount(1);
  await page.getByRole('textbox',{name:'Rechercher ICAO24 ou indicatif'}).fill('');
  const marker = page.locator('.aircraft-marker').first();
  await expect(marker).toBeVisible();
  await marker.click();
  await expect(page.locator('.leaflet-popup-content')).toContainText(/m\/s|Cap/);
  await expect(page.getByRole('heading',{name:'Détails de l’aéronef'})).toBeVisible();
  const zone = state.snapshot.zone;
  const source = state.snapshot.source;
  const response = requestOn(page,'stream/status',{zone});
  await page.getByLabel('Zone observée').selectOption(zone);
  expect((await (await response).json()).items.every(row=>row.source===source)).toBe(true);
  await expect(page.getByRole('cell',{name:source,exact:true}).first()).toBeVisible();
  expect(await page.locator('.aircraft-marker').count()).toBeGreaterThan(0);
  const next = requestOn(page,'stream/status',{zone});
  expect((await next).ok()).toBe(true);
});

test('Menu latéral : texte et icônes contrastés au survol et au focus clavier', async ({ page }) => {
  await page.goto('/');
  const links=page.locator('nav a');
  const ratio = (fg,bg) => {
    const rgb = value => (value.match(/[\d.]+/g)||[]).slice(0,3).map(Number).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
    const [a,b] = [rgb(fg),rgb(bg)].map(c=>c[0]*.2126+c[1]*.7152+c[2]*.0722).sort((x,y)=>y-x);
    return (a+.05)/(b+.05);
  };
  for (const theme of ['dark','light']) {
    await page.locator('html').evaluate((html,value)=>{html.dataset.theme=value;},theme);
    for (let index=0;index<await links.count();index++) {
      const link=links.nth(index);
      await link.hover();
      const style=await link.evaluate(element=>({color:getComputedStyle(element).color,
        background:getComputedStyle(element).backgroundColor,icon:getComputedStyle(element.querySelector('svg')).color,
        label:element.innerText}));
      expect(ratio(style.color,style.background),`${theme} hover ${style.label}`).toBeGreaterThanOrEqual(4.5);
      expect(ratio(style.icon,style.background),`${theme} icon ${style.label}`).toBeGreaterThanOrEqual(3);
    }
  }
  await page.locator('html').evaluate(html=>{html.dataset.theme='dark';});
  await page.keyboard.press('Tab');
  await expect(page.locator(':focus-visible')).toBeVisible();
});

test('Réseau : recherche IATA/ICAO, routes filtrées, zoom et classement paginé', async ({ page, request }) => {
  const result = await json(request,'/api/v1/network');
  expect(result.graph_engine).toBe('Apache Spark GraphX');
  await page.goto('/#network');
  await expect(page.getByRole('cell',{name:result.items[0].code,exact:true}).first()).toBeVisible();
  await expect(page.getByRole('columnheader',{name:'Vols entrants'})).toBeVisible();
  await expect(page.getByRole('columnheader',{name:'Vols sortants'})).toBeVisible();
  for (const code of ['KJFK','KLAX']) {
    await page.getByRole('textbox',{name:'Rechercher un aéroport'}).fill(code);
    const airport = page.getByRole('button',{name:new RegExp('^'+code.slice(1)+' ·')});
    const waiting = requestOn(page,'routes',{airport:code.slice(1)});
    await airport.click();
    const routes = (await (await waiting).json()).items;
    expect(routes.length).toBeGreaterThan(0);
    expect(routes.every(route=>route.origin===code.slice(1)||route.destination===code.slice(1))).toBe(true);
    await expect(page.getByRole('textbox',{name:'Aéroport',exact:true})).toHaveValue(code.slice(1));
  }
  const map = page.locator('.leaflet-container');
  await map.getByRole('button',{name:'Zoom in'}).click();
  await expect(map.getByRole('button',{name:'Zoom out'})).toBeEnabled();
  const nextPage = page.getByRole('button',{name:'Suivant'});
  if (result.has_more) {
    await nextPage.click();
    await expect(page.getByText('Page 2',{exact:true})).toBeVisible();
  } else {
    await expect(nextPage).toBeDisabled();
  }
  await page.getByRole('button',{name:'Effacer',exact:true}).click();
  if (result.has_more) await page.getByRole('button',{name:'Précédent'}).click();
  await page.getByRole('heading',{name:'Aéroports les plus connectés'}).scrollIntoViewIfNeeded();
  await page.screenshot({path:screenshots+'/graphx-network.png',fullPage:true,animations:'disabled'});
  await page.screenshot({path:screenshots+'/graphx-network-proof.png',animations:'disabled'});
});

test('Réseau : pagination active avec 26 aéroports et désactivée en fin de liste', async ({ page }) => {
  await page.route('**/api/v1/network*', async route => {
    const requested = Number(new URL(route.request().url()).searchParams.get('page') || 1);
    const airports = Array.from({length: 26}, (_, index) => ({
      code: `A${String(index).padStart(2, '0')}`, incoming: index, outgoing: 1, degree: index + 1,
    }));
    const limit = 25;
    const start = (requested - 1) * limit;
    await route.fulfill({json:{items:airports.slice(start,start+limit), page:requested, limit,
      has_more:start+limit<airports.length}});
  });
  await page.goto('/#network');
  await expect(page.getByRole('cell',{name:'A00',exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Suivant'})).toBeEnabled();
  await page.getByRole('button',{name:'Suivant'}).click();
  await expect(page.getByText('Page 2',{exact:true})).toBeVisible();
  await expect(page.getByRole('cell',{name:'A25',exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Suivant'})).toBeDisabled();
});

test('Qualité : compteurs et provenance, historique navigateur et thème persistant', async ({ page, request }) => {
  const quality = await json(request,'/api/v1/quality');
  await page.goto('/#quality');
  for (const [label,value] of [['Lignes lues',quality.raw],['Lignes retenues',quality.accepted],
    ['Lignes rejetées',quality.rejected],['Doublons',quality.duplicates]]) {
    await expect(metric(page,label)).toHaveText(new RegExp(escape(fmt(value))));
  }
  await expect(page.getByText('OurAirports · Jointure sur le code IATA')).toBeVisible();
  await page.getByRole('button',{name:'Activer le thème clair'}).click();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  await selectPage(page,'overview');
  await page.goBack();
  await expect(page.getByRole('heading',{name:pages.quality,exact:true})).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('heading',{name:pages.overview,exact:true})).toBeVisible();
  const docs = page.waitForEvent('popup');
  await page.getByRole('link',{name:'Documentation API'}).click();
  await expect(await docs).toHaveURL(/\/docs$/);
});

test('Résilience : chargement lent, erreur réseau et récupération après rechargement', async ({ page }) => {
  let abort = false;
  await page.route('**/api/v1/overview?*', async route => {
    await new Promise(resolve=>setTimeout(resolve,400));
    if (abort) await route.abort();
    else await route.continue();
  });
  await page.goto('/');
  await expect(page.getByRole('status').filter({hasText:'Chargement…'}).first()).toBeVisible();
  await expect(metric(page,'Vols recensés')).toBeVisible();
  abort=true;
  await page.reload();
  await expect(page.getByRole('alert')).toBeVisible();
  abort=false;
  await page.reload();
  await expect(metric(page,'Vols recensés')).toBeVisible();
});

for (const [width,height] of [[1920,1080],[1440,900],[768,1024],[390,844]]) {
  test('Rendu des sept pages '+width+'×'+height, async ({page})=>{
    test.setTimeout(120000);
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('response',response=>{
      if (response.url().includes('/api/v1/') && response.status()>=400) errors.push(response.url()+': '+response.status());
    });
    await page.setViewportSize({width,height});
    for (const [hash,title] of Object.entries(pages)) {
      await page.goto('/#'+hash);
      await expect(page.getByRole('heading',{name:title,exact:true})).toBeVisible();
      if (width===390) await expect(page.locator('nav a[aria-current="page"]')).toBeInViewport();
      await expect(page.getByText('Chargement…',{exact:true})).toHaveCount(0,{timeout:20000});
      await expect(page.getByRole('alert')).toHaveCount(0);
      const layout = await page.evaluate(()=>({width:document.documentElement.scrollWidth,overflow:[...document.querySelectorAll('*')]
        .map(element=>({tag:element.tagName,className:typeof element.className==='string'?element.className:'',text:element.innerText?.slice(0,45),
          left:Math.round(element.getBoundingClientRect().left),right:Math.round(element.getBoundingClientRect().right)}))
        .filter(item=>item.right>innerWidth+1&&item.left<innerWidth).slice(0,12)}));
      expect(layout.width,JSON.stringify(layout)).toBeLessThanOrEqual(width);
      const file = screenshots+'/'+width+'x'+height+'/'+hash+'.png';
      await page.screenshot({path:file,animations:'disabled'});
    }
    expect(errors).toEqual([]);
  });
}

test('Mode continu : une nouvelle capture arrive sans recharger la page', async ({page}) => {
  test.setTimeout(210000);
  await page.goto('/#live');
  const card = page.getByRole('heading',{name:'Carte des positions OpenSky'}).locator('..');
  await expect(card).toContainText('OpenSky direct');
  const before = await card.innerText();
  await expect.poll(()=>card.innerText(),{timeout:180000,intervals:[3000]}).not.toBe(before);
  await expect(card).toContainText('OpenSky direct');
});

test('Thème clair : contrastes et capture des sept pages', async ({page}) => {
  test.setTimeout(120000);
  await page.goto('/');
  await page.getByRole('button',{name:'Activer le thème clair'}).click();
  for (const [width,height] of [[1920,1080],[1440,900],[768,1024],[390,844]]) {
    await page.setViewportSize({width,height});
    await fs.mkdir(screenshots+'/light-'+width+'x'+height,{recursive:true});
    for (const [hash,title] of Object.entries(pages)) {
      await page.goto('/#'+hash);
      const heading = page.getByRole('heading',{name:title,exact:true});
      await expect(heading).toBeVisible();
      await expect(page.locator('html')).toHaveAttribute('data-theme','light');
      await expect(page.getByText('Chargement…',{exact:true})).toHaveCount(0,{timeout:20000});
      const contrast = await heading.evaluate(node=>{
        const value = color => {
          const channels = color.match(/[0-9.]+/g).slice(0,3).map(Number).map(x=>x/255);
          return channels.map(x=>x<=.04045 ? x/12.92 : ((x+.055)/1.055)**2.4)
            .reduce((sum,x,i)=>sum+x*[.2126,.7152,.0722][i],0);
        };
        const a=value(getComputedStyle(node).color), b=value(getComputedStyle(document.documentElement).backgroundColor);
        return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
      });
      expect(contrast).toBeGreaterThanOrEqual(4.5);
      if (width===390) await expect.poll(() => page.locator('nav a[aria-current="page"]').evaluate(element => {
        const rect=element.getBoundingClientRect(); return rect.left >= 0 && rect.right <= innerWidth;
      }), {timeout:5000}).toBe(true);
      const layout = await page.evaluate(()=>({width:document.documentElement.scrollWidth,
        activeVisible:(() => { const rect=document.querySelector('nav a[aria-current="page"]').getBoundingClientRect();
          return rect.left >= 0 && rect.right <= innerWidth; })()}));
      expect(layout.width).toBeLessThanOrEqual(width);
      if (width===390) expect(layout.activeVisible).toBe(true);
      await page.screenshot({path:screenshots+'/light-'+width+'x'+height+'/'+hash+'.png',animations:'disabled'});
    }
  }
});

test('Navigation mobile : sept liens et retour par la marque', async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');
  for (const key of Object.keys(pages)) {
    const nav = page.getByRole('link',{name:pages[key],exact:true});
    await nav.scrollIntoViewIfNeeded();
    await selectPage(page,key);
    await expect(nav).toHaveAttribute('aria-current','page');
  }
  await page.getByRole('link',{name:'FlightAnalytics'}).click();
  await expect(page.getByRole('heading',{name:pages.overview,exact:true})).toBeVisible();
});

test('Prédiction indisponible : erreur explicite et récupération', async ({page})=>{
  const url='**/api/v1/model';
  await page.route(url,route=>route.fulfill({status:503,json:{detail:'Modèle indisponible pour cet import.'}}));
  await page.goto('/#prediction');
  await expect(page.getByRole('alert')).toContainText('Modèle indisponible pour cet import.');
  await page.unroute(url);
  await page.reload();
  await expect(page.getByRole('heading',{name:'Caractéristiques prévues'})).toBeVisible();
});
