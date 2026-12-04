import { test, expect } from '@playwright/test';
import fs from 'node:fs';

test('capture initiale des sept pages', async ({page}) => {
  test.skip(process.env.FLIGHT_BASELINE !== '1', 'Capture du point de départ uniquement');
  fs.mkdirSync('../reports/screenshots/initial', {recursive: true});
  await page.setViewportSize({width: 1440, height: 900});
  for (const [hash, title] of Object.entries({overview:'Vue d’ensemble',traffic:'Trafic',delays:'Retards',
    prediction:'Prédiction',live:'Observations',network:'Réseau',quality:'Qualité des données'})) {
    await page.goto('/#'+hash);
    await expect(page.getByRole('heading',{name:title,exact:true})).toBeVisible();
    await expect(page.getByText('Chargement…',{exact:true})).toHaveCount(0);
    await page.screenshot({path:'../reports/screenshots/initial/'+hash+'.png'});
  }
});
