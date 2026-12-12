# Audit fonctionnel du frontend

## Mise à jour du 12 décembre 2026

La page Réseau affiche les degrés et les volumes de trafic des hubs calculés par GraphX. Le classement est lu depuis l'API `network`, dont la première ligne et la route la plus fréquente ont été comparées au SQLite de service. Le test Playwright valide la provenance GraphX, les colonnes entrantes/sortantes, la recherche, la pagination et les routes avec filtres. La capture de pleine page [graphx-network.png](screenshots/graphx-network.png) montre les résultats sur le snapshot historique.

Les captures d'origine sont dans [initial](screenshots/initial). Les tests utilisent un Chromium réel, une instance FastAPI locale, les données Spark publiées et le service OpenSky actif. La suite observe les URL et paramètres envoyés puis compare les réponses aux résultats visibles. Les scénarios ci-dessous correspondent aux tests nommés dans `web/tests/functional.spec.js`.

| Page | Comportement initial ou constat d'audit | Correction ou vérification | Preuve et résultat |
|---|---|---|---|
| Vue d'ensemble | Les indicateurs étaient visibles. Sur trois mois, le rendu à froid pouvait dépasser le délai des premiers contrôles. | Cache des requêtes historiques et tableau des compagnies sans calcul inutile de médiane. Ajout de la date de calcul. | Test Overview : quatre KPI comparés, cinq filtres combinés, effacement et état vide. |
| Trafic | Les filtres et types de groupe existaient. Leur interaction et la pagination multi-mois restaient à vérifier. | Vérification des six regroupements, de la page suivante et précédente et de la table départs/arrivées. | Test Trafic : requêtes observées, cellules comparées et résultats JFK vérifiés. |
| Retards | Distribution, médiane et export existaient. Le contenu du fichier et le périmètre des filtres n'étaient pas démontrés dans le navigateur. | Vérification du total des classes de retard, info-bulle, médiane et déroutements. | Test Retards : export téléchargé et volume CSV comparé pour AA. |
| Prédiction | Le formulaire interrogeait la régression initiale. Elle détectait rarement un retard. | Forêt sélectionnée sur validation, seuil 0,44, courbes ROC/PR, score et version affichés. | Test Prédiction : trois horaires, corps de requête, résultats visibles et erreur 422 sur aéroports identiques. |
| Observations | La publication des captures était manuelle et l'état du service, les zones et le cap n'étaient pas exposés. Le fond de carte pouvait rester vide selon les tuiles. | Worker intégré, actualisation automatique, zones, sources, état et détails des marqueurs. Fond géographique local. | Tests Observations et Mode continu : zone simulée, détails d'un marqueur, rafraîchissement automatique et arrivée réelle sans rechargement. |
| Réseau | La carte et le classement existaient sans recherche géographique interactive. | Recherche IATA/ICAO, sélection et vue filtrée. Distinction explicite entre carte filtrée et degrés du snapshot. | Test Réseau : KJFK et KLAX, routes filtrées, zoom et classement paginé. |
| Qualité | Les compteurs existaient et la couverture du référentiel PBI était incomplète. | Correction du rapprochement et vérification des compteurs et de la source. | Test Qualité : nombres backend, thème persisté, précédent/suivant et documentation API. |
| Résilience et présentation | État de chargement textuel, thème unique, dépendance aux tuiles et à une police distante. | Skeletons, erreur locale, mode clair persistant, fond et polices livrés localement. | Test Résilience : lenteur contrôlée, panne HTTP et récupération. Contrôles des sept pages aux quatre tailles en mode sombre et du mode clair à 1440 × 900. |

**Résultat de la recette Chromium : 16 tests réussis sur 16, sans test ignoré.** Le dernier passage a aussi couvert les sept liens mobiles et la reprise en cas de modèle temporairement indisponible.

Les tests visuels vérifient l'absence de débordement global, d'alerte applicative et d'erreur JavaScript ou de réponse API inattendue sur les navigations de référence. Le test de contraste du mode clair mesure le contraste des titres. Le formulaire et le tableau de bord sont des pages ordinaires sans fenêtre modale à tester. Les captures montrent l'état initial et l'état final. Les tests visent les interactions nécessaires aux sept parcours documentés.

## Revalidation après configuration OpenSky — 9 décembre 2026

La première revalidation OpenSky a réussi **18/18 tests** sur Chromium alors que l'historique utilisait encore `data-ci/`. Après le chargement du snapshot BTS republié, la même suite a été relancée et est passée à nouveau 18/18; les filtres historiques servent maintenant le lot réel et la page Observations utilise OpenSky via `/live` en lecture seule.

Le scénario Observations sélectionne une zone à partir de la réponse réelle, vérifie les marqueurs et la source de la fenêtre, puis confirme la requête filtrée. Le test continu attend une capture collector et observe le contenu changer sans rechargement manuel. Les états collecteur et streaming apparaissent actifs et l'horodatage du snapshot est visible.

Le test Réseau vérifie que Suivant est désactivé quand l'API n'a pas de page suivante. Un deuxième scénario injecte 26 aéroports dans le test UI, parcourt les pages 1 et 2, puis vérifie la désactivation à la fin. Les tests des quatre dimensions sont tous passés : 1920 × 1080, 1440 × 900, 768 × 1024 et 390 × 844. Les captures desktop et mobile ont été examinées; l'affichage des marqueurs OpenSky et des états live est lisible dans les deux formats.

Le test des filtres accepte janvier-décembre 2026 et affiche la couverture réellement importée (1er janvier–31 mars 2025); une période hors couverture renvoie une liste vide, sans créer de vols. Depuis la conversion du Parquet BTS republié, ces sept pages et la prédiction utilisent le snapshot réel du premier trimestre. Le test navigateur a été relancé sur cette configuration et passe 18/18.

## Mode OpenSky et correction du menu — 9 décembre 2026

Un sélecteur Historique/Temps réel donne accès à l'analyse BTS existante et à l'écran OpenSky. La page live rafraîchit l'API toutes les dix secondes et propose les périodes Maintenant, 5 min, 15 min, 30 min, 1 h, 6 h et 24 h; une période est désactivée quand les captures n'en couvrent pas la durée. La version vérifiée ne disposait que d'environ deux heures de capture récente : 6 h et 24 h sont restées indisponibles. Les chiffres live viennent des fenêtres Spark et de l'instantané collector. Un décompte distinct incomplet est remplacé par « — » et accompagné d'une indication de couverture.

La carte présente les marqueurs OpenSky avec cap, pays déclaré, altitude, vitesse, ICAO24, indicatif, état et horodatage. Cliquer ouvre le panneau de détail; les points réels d'un même aéronef peuvent former une trajectoire. Zone, pays, altitude, vitesse, état au sol/en vol et recherche filtrent les positions reçues. Aucun aéroport d'origine/destination ni retard n'est déduit des positions.

Les erreurs de mise à jour conservent l'instantané visible et montrent un avis. Les états incluent les données périmées, la reconnexion, le quota, la déconnexion et l'absence de données. La page précise la dernière capture et la couverture réelle. Au démarrage mobile, le menu fait défiler automatiquement le lien actif dans la barre horizontale.

La dernière recette Chromium passe **19/19**, y compris capture d'une nouvelle observation sans rechargement, vérification des quatre résolutions, contrastes au survol et focus clavier. Les captures desktop, tablette, mobile et thème clair ont été renouvelées et examinées dans `screenshots/`.

## Revalidation visuelle et fonctionnelle complète — 9 décembre 2026

Voir [l’audit final](FINAL_AUDIT_REPORT.md) et ses preuves sous `screenshots/`. Chromium vérifie les sept pages en thème clair et sombre aux quatre formats (56 captures), la barre latérale par survol/focus réel (70 états mesurés, contraste minimal 5,47:1) et les scénarios live. La suite fonctionnelle passe **19/19**, l’audit live ciblé **3/3** et les régressions CI **2/2**. Deux problèmes ont été reproduits, corrigés puis retestés : la carte live conservait maintenant son zoom/panoramique au rafraîchissement; le panneau live permet de remettre tous les filtres à zéro. Aucun autre défaut UI restant n’a été constaté.
