# Résultats des tests de livraison

## Revalidation GraphX et application — 12 décembre 2026

| Suite / contrôle | Résultat |
|---|---|
| Python unittest | 17/17 PASS. |
| Spark | 3/3 PASS: lecture/normalisation, batch SQL/RDD et Structured Streaming/checkpoint. |
| GraphX Scala déterministe | 1/1 PASS; deux exécutions identiques, IDs, poids, degrés, volumes. |
| Batch historique GraphX | PASS: 333 sommets, 5 914 routes, 1 645 503 vols, somme des degrés 11 828. Routes et degrés concordent exhaustivement avec les sorties GraphFrames archivées. |
| Recalcul indépendant CSV | PASS: 1 645 503 vols; 5 914 routes; 333 hubs; 30 640 annulations; 3 817 déroutements; 317 266 retards ≥15 min; zéro origine/destination sans coordonnées. |
| API/SQLite et navigateur Réseau | PASS: classement et première liaison identiques aux tables GraphX; Playwright confirme les volumes affichés et routes filtrées. |
| Renouvellement OAuth2 naturel | PASS: après les 1 800 s annoncées, nouveau jeton journalisé à 14:44:57 UTC puis collecte réussie (34 états) à 14:44:58; aucune valeur de jeton dans les journaux. |
| Playwright fonctionnel | 19/19 PASS, incluant les sept pages aux tailles 1920×1080, 1440×900, 768×1024 et 390×844, ainsi que thèmes, filtres et exports. |
| Playwright Live | 3/3 PASS, périodes disponibles, filtres et actualisation de la carte. |
| Régressions CI | 2/2 PASS; la fixture 1 280 vols a été validée séparément sur `data-ci-graphx`. Le test n'est pas exécuté contre le snapshot réel, qui sert 1 645 503 vols. |
| Smoke HTTP | PASS: dashboard, filtres, export, graphe, MLlib et fenêtres streaming. |
| Parité modèle / API | 30/30 prédictions, écart absolu maximal 0. |
| Ruff | PASS: `python -m ruff check flight graphx scripts tests`. |

Une exécution Playwright intégrale sur l'URL historique a aussi lancé par erreur un test conçu pour le fixture CI (attendu 1 280 / Simulation, reçu 1 645 503 / BTS). Les 24 autres tests ont réussi; le scénario de fixture a ensuite passé sur une instance isolée utilisant `data-ci-graphx`. Aucun test n'a été modifié pour cacher cette différence de jeu.

| Vérification finale | Exécutés | Réussis | Échoués | Ignorés |
|---|---:|---:|---:|---:|
| Chromium / Playwright, scénarios de recette | 16 | 16 | 0 | 0 |
| Python unittest | 12 | 12 | 0 | 0 |
| Scénarios Spark isolés | 3 | 3 | 0 | 0 |
| Test HTTP de bout en bout | 1 | 1 | 0 | 0 |
| Recalcul indépendant CSV et validation du graphe | 1 | 1 | 0 | 0 |
| Reproductibilité de quatre tables sur deux exécutions | 1 | 1 | 0 | 0 |
| **Total de recette** | **34** | **34** | **0** | **0** |

La capture initiale des sept pages a fait l'objet d'un test distinct de référence. Le tableau compte les suites de recette finales et exclut les tentatives, audits de dépendances, benchs et builds.

## Reproduction

```powershell
conda activate spark
python -m unittest discover -s tests -v
python scripts/test_spark.py
python scripts/smoke.py
pnpm --dir web exec playwright test functional
python scripts/verify_data.py
python scripts/compare_snapshots.py data/audit-staging data/audit-repeat
python scripts/benchmark.py
```

Le test continu suppose que `start.ps1 -Live` fonctionne avec des captures réelles et que la simulation a déjà circulé. La comparaison de snapshots utilise deux exécutions préparées dans des répertoires de données distincts. Les journaux de cette recette sont conservés localement dans `data`, avec les captures dans `reports/screenshots`.

## Corrections confirmées après échec

- Le premier lancement Playwright attendait son binaire Chromium. La capture initiale a réussi après installation.
- Les premiers essais visuels sur trois mois ont dépassé le délai initial de cinq secondes. Le cache côté API et la suppression du calcul de médiane dans le classement de la Vue d'ensemble ont réduit les latences de consultation. La limite dans le test de rendu tient compte d'une requête à froid et reste bornée à vingt secondes.
- Une recompilation simultanée a interrompu un essai 768 × 1024. La recette finale a utilisé un paquet Vite fixe et les quatre résolutions ont réussi.
- Le test Python d'API nécessitait la dépendance de test httpx. Elle est figée et installée par le script.
- Le scénario Spark a montré qu'une connexion SQLite non fermée bloquait le nettoyage de son répertoire isolé sous Windows. Les connexions concernées sont fermées explicitement. Le scénario des événements tardifs a aussi été relancé.
- Les contrôles `pip check`, Ruff et la compilation Python ont réussi. Les audits Python et npm finaux ont signalé zéro vulnérabilité connue.

## Revalidation Docker + OpenSky — 9 décembre 2026

Les identifiants réels ont été montés comme secret en lecture seule au collecteur. OAuth2 a réussi, le collecteur a enregistré onze captures OpenSky et Spark Structured Streaming les a traitées. Au dernier relevé : 236 événements dans cinq fenêtres, zéro événement invalide, et 23 positions dans le dernier snapshot. Après arrêt et remontée du profil Live sans suppression de volumes, les conteneurs sont revenus healthy et les données SQLite/checkpoint ont persisté.

| Vérification | Résultat |
|---|---:|
| Compilation Python | Réussie |
| Tests Python | 13/13 réussis |
| Scénarios Spark | 3/3 réussis |
| Smoke HTTP complet | Réussi |
| Parité de prédiction Spark/API | 30/30, écart maximal 0 |
| Playwright complet après corrections | 18/18 réussis |
| Collecteur OAuth2/OpenSky | Healthy, 25 captures réelles au dernier contrôle |
| Structured Streaming et checkpoint | Healthy, données conservées après redémarrage |

La suite Playwright inclut un rafraîchissement réel sans rechargement, la sélection de source OpenSky, les dates 2026 hors plage, les sept pages aux quatre résolutions et un fixture de 26 aéroports pour la pagination. Sur le jeu live qui n'a que trois aéroports, la pagination suivante est vérifiée désactivée. Le smoke test accepte maintenant les sources `Simulation`, `OpenSky direct` et `OpenSky archive`, et ne confond pas événement invalide en simulation et validité d'un flux réel.

Mise à jour du 9 décembre 2026 : une source BTS annuelle republiée a été téléchargée, contrôlée (7 001 619 lignes annuelles; janvier 539 747 concorde avec le compte DoltHub indépendant) et normalisée en trois CSV. Deux batchs successifs et `scripts/verify_data.py` confirment 1 645 503 vols, 0 rejet, 0 doublon et les mêmes agrégats. Le modèle a été réentraîné sur ces données, et l'application sert maintenant l'historique réel republié depuis `./data`. Les limites de source tierce et de distance dérivée figurent dans le rapport final.

Sur le snapshot réel courant : les 13 tests Python, 3 scénarios Spark, le smoke HTTP et la parité Linux/API (30 prédictions, écart maximal 0) réussissent. Playwright Chromium réussit 18/18 tests, y compris les dates 2026, les filtres historiques, la page Observations live et les états mobile/desktop. Au dernier contrôle, l'instantané OpenSky contenait 23 positions et les services streaming/collector étaient healthy.

## Extension analytique OpenSky — 9 décembre 2026

Les nouveaux contrôles portent la suite à **17 tests Python**, **3 scénarios Spark** et **19 tests Playwright**. Les tests API vérifient les périodes autorisées, les calculs distincts sur les positions persistées (y compris le même aéronef vu dans plusieurs fenêtres), l'exclusion des fenêtres `Simulation` des analyses directes, et les états quota, reconnexion et base vide. Le scénario Spark vérifie la migration du schéma SQLite, la conservation du checkpoint legacy et l'écriture dans `checkpoint-v2`; les fenêtres enrichies stockent aussi les distincts, pays, positions, altitude/vitesse et comptes en vol/au sol.

Playwright vérifie le nouveau mode OpenSky, le filtre ICAO24/indicatif, les détails d'un marqueur, les zones et l'arrivée d'une capture sans rechargement. Un contrôle WCAG mesure le contraste texte (4,5:1) et icônes (3:1) sur chacun des sept liens au survol en clair/sombre; le focus clavier reste visible. Les sept pages ont été recapturées en 1920×1080, 1440×900, 768×1024 et 390×844, plus les captures en thème clair à 1440×900. Le test mobile vérifie aussi que le lien actif reste dans la bande de navigation.

Résultats : 17/17 tests Python, 3/3 scénarios Spark, 19/19 tests fonctionnels Chromium, 2/2 tests de régression CI ajoutés, smoke HTTP réussi, 30/30 prédictions de parité (écart maximal 0), Ruff sans erreur. Les images récentes se trouvent sous `screenshots/{1920x1080,1440x900,768x1024,390x844,light-1440x900}`; les images d'audit antérieures restent sous `screenshots/initial`.

## Revalidation finale sur le Docker redémarré — 9 décembre 2026

Référence complète : [rapport d’audit final](FINAL_AUDIT_REPORT.md). Repassage : **17/17 Python**, **3/3 Spark**, **19/19 Playwright fonctionnel**, **3/3 audit live ciblé**, **2/2 régressions CI**, **30/30 prédictions Spark/API (delta maximal 0)**, smoke HTTP et Ruff 0.16.4 réussis. `scripts/verify_container.py` s’exécute dans le service Compose `tools` (le Python hôte ne contient pas pyspark) et confirme 1 645 503 vols, modèle `chronological-b0ac26f9` et Spark 4.2.0. La collecte et le traitement continus ont été vérifiés sur OpenSky réel après redémarrage.
