# Audit final et recette réelle — Flight Analytics

> Cette version d'audit précède l'intégration de GraphX. Les lignes qui mentionnent GraphFrames décrivent l'état constaté lors de cet audit et ne sont plus le verdict actuel. Voir [FINAL_COMPLETION_REPORT.md](FINAL_COMPLETION_REPORT.md) et [05_GRAPH_VALIDATION.md](05_GRAPH_VALIDATION.md) pour la validation du 12 décembre 2026.

**Date :** 9 décembre 2026 (Africa/Casablanca)
**Version auditée :** `main`, base `697d29e`; corrections de recette détaillées ci-dessous.
**URL locale :** http://127.0.0.1:18427/
**Verdict :** PASS avec deux corrections appliquées et une vérification OAuth2 réelle non observée (renouvellement du jeton). Aucun défaut produit restant constaté.

## Résumé

| Mesure | Résultat |
|---|---:|
| Vérifications fonctionnelles distinctes du tableau | 20 |
| PASS | 17 |
| FIXED puis retestées | 2 |
| FAIL | 0 |
| BLOCKED | 1 |
| Défauts produits détectés / corrigés / restants | 2 / 2 / 0 |

Le statut BLOCKED ne désigne pas un défaut observé : aucune expiration de jeton ni réponse HTTP 401 réelle ne s’est produite pendant la fenêtre d’audit. Le renouvellement après 401 est vérifié par le test isolé avec réponse contrôlée; l’expiration réelle n’a pas été provoquée pour éviter de perturber le collecteur.

## Tableau des vérifications

| Fonctionnalité | Résultat attendu | Résultat observé | Statut | Preuve |
|---|---|---|---|---|
| Sidebar, 7 liens × 2 thèmes | Texte et icônes visibles au repos, au survol, actif, actif+survol et focus clavier; contraste ≥ 4,5:1 pour le texte | 70 états mesurés; minimum texte/icône 5,47:1; 14 liens ont reçu le focus clavier; 0 échec | PASS | [mesures CSS](screenshots/sidebar-audit/sidebar-audit.json), [28 captures de survol](screenshots/sidebar-audit/) |
| Audit visuel des pages | Sept pages sans texte masqué, superposition ou débordement aux quatre résolutions, en clair et en sombre | 56 captures de page; largeur documentaire dans la fenêtre; liens actifs mobiles visibles; erreurs JavaScript et HTTP API ≥400 : 0 | PASS | [captures 1920×1080](screenshots/1920x1080/), [1440×900](screenshots/1440x900/), [768×1024](screenshots/768x1024/), [390×844](screenshots/390x844/), [captures claires](screenshots/light-1920x1080/) |
| Mode historique / temps réel | Changer de mode sans mélanger les provenances | Historique affiche BTS; Observations affiche OpenSky · ADS-B; retour dans les deux sens vérifié | PASS | Playwright `functional.spec.js` et `live_audit.spec.js`; `/overview`, `/stream/status` |
| Sept périodes d’analyse live | Boutons actifs uniquement avec couverture; compteurs égaux à l’API et aux fenêtres Spark | `now`, 5 min, 15 min, 30 min et 1 h disponibles; 6 h et 24 h désactivées faute de couverture; compteurs et marqueurs comparés pour chaque période | PASS | Playwright `live_audit.spec.js`; `/stream/analytics`; SQLite `stream.sqlite` |
| Collecte OpenSky et Spark | Captures authentiques, traitement continu et actualisation sans rechargement | OAuth2 configuré localement; provenance `OpenSky direct`; collecteur et Spark actifs; plusieurs cycles réels espacés d’environ 2 min, dont cinq après le redémarrage complet; zéro rejet invalide | PASS | `/stream/status`, archives locales `data/raw/opensky`, fenêtres SQLite et test Playwright « Mode continu » |
| Renouvellement réel du jeton OAuth2 | Observer une expiration ou un 401 OpenSky puis le renouvellement en conditions réelles | Aucun 401 ni jeton expiré observé; le test isolé confirme le renouvellement après 401 simulé | BLOCKED | `tests/test_project.py::test_token_cached_and_renewed_after_401`; état du collecteur resté `actif` |
| Quotas OpenSky et erreurs transitoires | Intervalle sous le quota; reprise temporisée après 429, réseau/API indisponible | BBox 6×6° : coût 2 crédits/appel; intervalle 120 s, soit environ 1 440 crédits/jour sur 3 500; backoff Retry-After et états quota/reconnexion testés isolément; quota réel non épuisé | PASS | `flight/container_live.py`, `flight/collect.py`, tests `OpenSkyTests` et tests d’état API |
| Filtres des positions et détails avion | Recherche ICAO24/indicatif, pays, altitude, vitesse, état, détails et remise à zéro réagissent réellement | Chaque filtre a modifié les marqueurs conformément aux observations OpenSky; détail du marqueur vérifié; bouton **Réinitialiser** ajouté et vérifié pour remettre zone, période, recherche et filtres à leur valeur initiale | FIXED | Playwright `live_audit.spec.js` et `functional.spec.js` |
| Zoom et panoramique de la carte live | Garder centre et zoom après une nouvelle observation | Reproduction initiale : le rendu recréait Leaflet et réinitialisait la vue. La carte conserve maintenant son instance et actualise sa couche; comparaison géométrique après mise à jour réussie | FIXED | `web/src/main.jsx::MapView`; Playwright `live_audit.spec.js` |
| Trajectoires | Tracer uniquement les aéronefs ayant plusieurs positions réellement enregistrées | Pour l’heure vérifiée, les polylignes affichées correspondent exactement aux ICAO24 avec plus d’une position; aucun trajet ni destination n’est déduit artificiellement | PASS | Playwright `live_audit.spec.js`; positions OpenSky persistées |
| Vue d’ensemble et calendrier historique | Filtres combinés, effacement, couverture temporelle, 2026 sélectionnable sans vols inventés | Filtres date/aéroport/compagnie/pays et effacement vérifiés; 2026 sélectionnable, signalée hors couverture, sans résultats | PASS | Playwright `functional.spec.js` |
| Trafic | Regroupements, pagination et détail arrivées/départs cohérents | Six regroupements et pagination exercés; requête JFK retournant des départs/arrivées réels | PASS | Playwright `functional.spec.js`; `/traffic`, `/airports/JFK/traffic` |
| Retards | Graphique, médiane, filtres, infobulle et export CSV cohérents | Distribution égale aux totaux API; filtre compagnie vérifié; CSV relu et total recalculé | PASS | Playwright `functional.spec.js`; `/delays`, `/export`, `/airlines/performance` |
| Réseau | Recherche IATA/ICAO, routes filtrées, carte, zoom et pagination | JFK/LAX produisent des routes correspondantes; zoom et pagination réelle/fixture vérifiés | PASS | Playwright `functional.spec.js`; `/routes`, `/network` |
| Prédiction ML | Modèle BTS chargé, formulaire validé, erreur invalide, réponses cohérentes | Trois horaires ont produit des résultats variables; mêmes aéroports rejetés (422); le modèle réellement servi est `chronological-b0ac26f9`, arbre de décision BTS, avec avertissement expérimental | PASS | Playwright `functional.spec.js`; `/model`; avertissement dans l’interface |
| Parité Spark MLlib / FastAPI | Même probabilité sur le modèle et les données conservés | 30 prédictions réelles comparées; delta absolu maximal 0 | PASS | `scripts/verify_container.py` |
| Qualité et provenance | Compteurs exacts et source explicite | 1 645 503 lues/acceptées, 0 rejet, 0 doublon; source BTS affichée et OurAirports déclaré | PASS | `/quality`; Playwright `functional.spec.js` |
| Historique BTS Q1 2025 | Totaux et mois égaux aux valeurs de référence; aucun jeu synthétique servi silencieusement | 1 645 503 vols; janvier 539 747, février 504 884, mars 600 872; retards ≥15 min 317 266, annulations 30 640, déroutements 3 817; dates 2025-01-01 à 2025-03-31 | PASS | `/overview`, `/traffic?by=month`, SQLite, `scripts/verify_data.py` |
| Routes et hubs GraphFrames | Batch GraphFrames et recomputation indépendante concordent | Batch réel isolé de 1 645 503 vols; 5 914 routes et 333 hubs; recalcul indépendant CSV/SQLite : mêmes nombres et poids | PASS | Batch Spark `flight.batch`; sortie `data/graph-audit`; `scripts/verify_data.py` |
| Arrêt, redémarrage et persistance Docker | Services sains après `down` + `up --build --wait`; modèle, historique, observations et checkpoint conservés sans doublons | Web/API/collector/streaming healthy; empreintes SHA-256 du manifeste, modèle et SQLite historiques inchangées; checkpoint-v2 passé de 484 à 526 fichiers avec la reprise; nouveau cycle reçu; historique conservé | PASS | `docker compose ps`, empreintes relevées avant/après, SQLite live et archives OpenSky |

Les lignes du tableau sont les 20 vérifications distinctes comptées dans le résumé; les exécutions automatisées ci-dessous apportent leurs preuves et ne s’ajoutent pas une seconde fois au total. Les deux statuts FIXED sont inclus dans le total, sans les compter une seconde fois comme PASS.

## Résultats automatisés

| Suite | Résultat |
|---|---:|
| Python `unittest` | 17/17 réussis après redémarrage |
| Scénarios Spark de migration, watermark et reprise | 3/3 réussis après redémarrage |
| Playwright fonctionnel Chromium | 19/19 réussis après marge de 180 s pour le cycle réel de collecte de 120 s; captures clair/sombre sur les 4 formats |
| Playwright audit live ciblé | 3/3 réussis : périodes, filtres/réinitialisation, maintien de la vue |
| Régressions CI | 2/2 réussies |
| Parité des prédictions Spark MLlib / API (Docker, après redémarrage) | 30/30, delta maximal 0 |
| Smoke HTTP après redémarrage | Réussi |
| Ruff 0.16.4, commande épinglée CI | Réussi |
| Batch GraphFrames sur le trimestre BTS isolé | Réussi : 1 645 503 lignes, 5 914 routes, 333 hubs |
| Recalcul indépendant de la source BTS/SQLite | Réussi : 1 645 503 lignes, 0 rejet/doublon, fréquences et graphe concordants |

Ruff 0.17.6, version plus récente que celle épinglée par le projet, signale des règles de style ajoutées après Ruff 0.16.4; la validation rapportée ici utilise la version CI 0.16.4 et son option `--ignore EXE002`.

## Données, réserves et sécurité

- Les volumes mensuels concordent, mais le miroir BTS utilisé est un repack tiers, pas les ZIP mensuels originaux. Cette réserve de provenance reste explicite.
- La colonne `Distance` manque dans le repack : Spark a dérivé les distances de grand cercle en miles depuis OurAirports pour les 1 645 503 vols. Ce champ n’est pas présenté comme une distance BTS observée.
- Le modèle est entraîné sur BTS, testé sur une période ultérieure, et reste expérimental; ses scores ne garantissent pas la performance opérationnelle.
- Les identifiants OpenSky restent dans le fichier local ignoré `credentials.json`; `.env` est également ignoré. Aucun secret n’est suivi par Git ou inclus dans les rapports.
- Le seul port publié reste `127.0.0.1:18427`; le projet n’a pas été hébergé sur Internet.

## Service et ressources observés

| Service | État après redémarrage | CPU au relevé | RAM au relevé |
|---|---|---:|---:|
| API | healthy | 0,10 % | 196 MiB / 512 MiB |
| Web | healthy | 0 % | 21 MiB / 128 MiB |
| Collecteur OpenSky | healthy / actif | 0 % | 21 MiB / 256 MiB |
| Spark Structured Streaming | healthy / actif | 10,31 % | 1,19 GiB / 4 GiB |

Le disque C: avait 607,18 Gio libres sur 952,71 Gio au relevé. Les valeurs CPU/RAM sont un instantané pendant le traitement et l’exécution des tests; elles ne constituent pas un benchmark de charge.

## Corrections réalisées

1. Le panneau des filtres live n’avait pas de commande unique d’effacement. Le bouton **Réinitialiser** remet maintenant tous les filtres live à zéro.
2. Une capture mise à jour recréait la carte Leaflet et ramenait son centre/zoom à la vue initiale. La carte reste désormais montée; seules les couches aéronefs/trajectoires sont actualisées.

Les deux comportements corrigés ont été reproduits avant correction puis validés de nouveau dans Chromium. La modification CSS de contraste n’a pas été conservée : le contraste normal existant en thème clair a été mesuré à 5,47:1, déjà conforme.

## Captures

- Les 28 captures de navigation avec survol réel, sélection active et focus sont dans [sidebar-audit](screenshots/sidebar-audit/); les couleurs calculées et ratios sont consignés dans [sidebar-audit.json](screenshots/sidebar-audit/sidebar-audit.json).
- Les captures des 7 pages en thème sombre sont dans [1920×1080](screenshots/1920x1080/), [1440×900](screenshots/1440x900/), [768×1024](screenshots/768x1024/) et [390×844](screenshots/390x844/).
- Les captures des 7 pages aux mêmes résolutions en thème clair sont dans [1920×1080](screenshots/light-1920x1080/), [1440×900](screenshots/light-1440x900/), [768×1024](screenshots/light-768x1024/) et [390×844](screenshots/light-390x844/).

## Git et verdict

Le scénario Playwright de rafraîchissement sans rechargement a d’abord atteint son délai de 120 s, égal à l’intervalle de collecte configuré. Le collecteur et Spark étaient actifs et les cycles authentiques continuaient; le délai du test est passé à 180 s pour absorber l’ordonnancement Docker, sans fixture ni simulation. Il réussit maintenant dans la suite complète (19/19), avec une nouvelle capture OpenSky visible à 18:37 UTC.

L’application reste démarrée sur http://127.0.0.1:18427/. Le commit contenant les corrections et les preuves d’audit a été publié sur `origin/main` : `11b0eb4`. Le dépôt était synchronisé après ce push.
