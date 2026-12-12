# Rapport final d'audit — Flight Analytics

**Date de vérification :** 12 décembre 2026 (Africa/Casablanca)
**Dépôt :** `aMiNe-eLKaRMi/FLIGHT_ANALYTICS`, branche `main`
**Application :** [http://127.0.0.1:18427/](http://127.0.0.1:18427/)
**Verdict technique :** conforme aux exigences techniques du module, sous les réserves de provenance des données, de qualité prédictive et de confirmations administratives ci-dessous.

## État initial et corrections

L'audit précédent avait confirmé le fonctionnement historique, du modèle, de l'API, du frontend et du streaming, mais utilisait GraphFrames en lieu de GraphX; les rapports portaient aussi des métriques et comptes de tests à des dates différentes. Le code a été modifié pour exécuter un véritable job Scala GraphX au cours du batch. Ses sorties sont écrites en Parquet, publiées dans SQLite et consommées par l'API Réseau. Le modèle final et les faits historiques d'origine ont été préservés.

| Exigence | État initial | Correction | Preuve | État final |
|---|---|---|---|---|
| GraphX natif dans le pipeline | GraphFrames dans le batch | Job Scala natif compilé dans l'image Spark; le batch passe les routes Parquet à `spark-submit` | Build Docker réussi; sortie `GRAPHX_RESULT`; fixture et snapshot réel recalculés | FIXED / PASS |
| Exactitude des routes | GraphFrames vérifié | Routes GraphX calculées depuis les arêtes pondérées | Comparaison bidirectionnelle exhaustive avec Spark SQL, anciens Parquet GraphFrames et recalcul CSV | PASS |
| Exactitude degrés et volumes | Degrés historiques seuls | `inDegrees`, `outDegrees`, `degrees` et somme des poids entrants/sortants | 333 sommets identiques; contrôles API et interface | PASS |
| Page Réseau | Données GraphFrames / SQL mélangées | Hubs et routes non filtrées GraphX; affichage de degrés et volumes; routes filtrées restent SQL | API `network` et `routes`; Playwright, recherche, filtres, pagination, capture | PASS |
| Dépendance GraphFrames | Dépendance de production présente | Suppression des packages/JAR d'exécution GraphFrames; anciennes sorties conservées seulement pour comparaison | `requirements.txt`, dépendances Spark, image Docker et recherche du code | FIXED |
| Métriques ML | README ancien et confusion entre modèles | Sources synchronisées sur le JSON du modèle réellement chargé | API: arbre, seuil 0,46, test JSON lié au snapshot | FIXED / PASS |
| Rapport académique | Chronologie insuffisante | 23 étapes reconstituées depuis le code, les rapports et l'historique Git | `RAPPORT.md` et formats DOCX/PDF générés ci-dessous | FIXED |
| Résultats des suites | Comptes à plusieurs dates | Tableau consolidé distinguant Python, Spark, GraphX, interface, smoke et parité | Rapport `09_TEST_RESULTS.md` et commandes décrites ici | FIXED |
| Expiration OAuth2 | Cycle naturel non observé | Conservation du jeton jusqu'à `expires_in` moins 30 s; journalisation limitée à la durée annoncée | Après 1 800 s, renouvellement journalisé à 14:44:57 UTC et capture réussie de 34 états à 14:44:58; aucun secret dans les logs | PASS |
| Obligations administratives | Non accessibles dans le dépôt | Champs laissés à compléter; aucune validation inventée | Tableau administratif plus bas | NON VÉRIFIABLE |

## Implémentation et résultats GraphX

Le job utilise `org.apache.spark.graphx.Graph`, `Edge`, `VertexId`, les RDD et les API natives `inDegrees`, `outDegrees`, `degrees` ainsi qu'une agrégation des poids d'arêtes. Les IDs sont attribués à partir des codes IATA distincts triés lexicographiquement, à partir de 1. Les arêtes ont un sens départ→arrivée et un poids correspondant aux vols observés sur la route. Le degré compte les routes distinctes; les colonnes de volumes additionnent les vols.

| Mesure | Résultat |
|---|---:|
| Vols historiques janvier–mars 2025 | 1 645 503 |
| Sommets d'aéroport | 333 |
| Routes dirigées | 5 914 |
| Somme des poids des arêtes | 1 645 503 vols |
| Somme des degrés totaux | 11 828 (= 2 × 5 914) |
| Comparaison route par route avec les anciens résultats GraphFrames | Exacte, deux sens |
| Comparaison des degrés des 333 sommets avec les anciens résultats | Exacte |
| Comparaison indépendante CSV ↔ stockage | Exacte; aucune origine/destination sans coordonnées |

La fixture déterministe teste les routes répétées, poids, degrés, volumes, IDs (`JFK=1`, `LAX=2`, `ORD=3`) et reproductibilité sur deux exécutions. Le batch de fixture CI passe aussi par la compilation/exécution GraphX. Le serveur courant annonce `Apache Spark GraphX`; la première entrée de classement est DFW (degré 356) et la route la plus lourde OGG→HNL (2 849 vols). Ces valeurs sont vérifiées contre SQLite par l'API.

La somme totale des poids égale le nombre de vols du snapshot, puisque ce jeu ne comporte pas d'écart de compte dans le périmètre des routes calculées hors boucles. Les degrés sont topologiques et ne doivent pas être confondus avec les volumes pondérés.

## Données historiques et provenance

| Mois | Vols |
|---|---:|
| Janvier 2025 | 539 747 |
| Février 2025 | 504 884 |
| Mars 2025 | 600 872 |
| **Total** | **1 645 503** |

Annulations : 30 640; déroutements : 3 817; arrivées avec retard renseigné et admissibles : 1 611 046; retards d'au moins 15 minutes : 317 266. Le calcul indépendant `scripts/verify_data.py` retrouve ces nombres et les 5 914 poids de routes. Les données ne sont pas synthétiques.

Le jeu vient du miroir public annuel MATH vs VIBES, qui déclare la table BTS « Reporting Carrier On-Time Performance ». Les ZIP BTS officiels ne sont pas présents; ils n'étaient pas accessibles depuis le réseau utilisé pour la préparation. Le miroir omet `Distance`, que le pipeline dérive de coordonnées OurAirports par une formule de grand cercle en miles. Le manifeste local conserve URL, SHA-256, transformations et cette limite. Le modèle n'a pas été réentraîné au cours de cette mission.

## Machine Learning

Le modèle lié à l'import et réellement utilisé par l'API est un arbre de décision. Ses paramètres sont lus dans `data/serving/model-<run>.json` sans changement pendant l'intégration GraphX.

| Mesure | Valeur finale |
|---|---:|
| F1 validation | 0,3827 |
| Seuil | 0,46 |
| F1 test | 0,3514 |
| Précision / rappel test | 22,30 % / 82,74 % |
| ROC AUC / PR AUC | 0,5995 / 0,2103 |
| Brier | 0,2545 |
| Effectif admissible du test | 271 249 |

La forêt aléatoire conserve un résultat expérimental historique légèrement supérieur sur quelques métriques test, mais l'arbre publié est sélectionné par le F1 de validation; le test n'a pas servi à choisir le modèle. Les faux positifs sont nombreux et le score reste une démonstration académique.

## OpenSky et Structured Streaming

Après redémarrage du profil Live, le collecteur a authentifié OpenSky et reçu de nouvelles positions. Les services restent sains et le checkpoint `checkpoint-v2`, captures et tables de fenêtres persistent. Les requêtes sont espacées de 120 secondes; les sorties observées affichent la consommation de crédits de l'API.

Le client renouvelle son jeton à l'approche de `expires_in` et après un HTTP 401. La suite unitaire valide le renouvellement après 401. En production locale, le jeton annoncé à 1 800 secondes a été renouvelé naturellement à 14:44:57 UTC; la capture suivante (34 états) a réussi une seconde plus tard. Les journaux ne contiennent que la durée de validité et aucune valeur de jeton.

## Résultats des tests

| Suite / contrôle | Réussi | Total / résultat | État |
|---|---:|---:|---|
| Python unittest | 17 | 17 | PASS |
| Spark | 3 | 3 | PASS |
| GraphX déterministe et reproductible | 1 | 1 | PASS |
| Playwright fonctionnel | 19 | 19 | PASS |
| Playwright live | 3 | 3 | PASS |
| Régressions CI UI | 2 | 2 | PASS |
| Test Playwright fixture CI (instance isolée) | 1 | 1 | PASS |
| **Tests comptabilisés** | **46** | **46** | **100 %** |
| Modèle/API | 30 | 30 comparaisons, delta maximal 0 | PASS |
| Smoke HTTP | — | Dashboard, API, filtres, export, graphe, MLlib, streaming | PASS |
| Ruff | — | `python -m ruff check flight graphx scripts tests` | PASS |
| Vérification des données | — | Recalcul indépendant CSV/SQLite | PASS |
| Redémarrage Docker | — | `docker compose --profile live up -d --build --wait`, sans `down -v` | PASS |

La capture baseline Playwright est volontairement ignorée par configuration, car elle n'est pas une assertion fonctionnelle. Une exécution générale a lancé le test `fixture CI` contre le snapshot BTS réel; ce test attendait 1 280 lignes et a donc détecté à juste titre 1 645 503 lignes. Le même test passe sur une instance distincte liée au snapshot `data-ci-graphx`; la fixture reste séparée des données réelles.

Les tests Playwright ont parcouru les sept vues aux tailles 1920×1080, 1440×900, 768×1024 et 390×844, en thèmes clair et sombre. La capture [Réseau GraphX](screenshots/graphx-network.png) a été examinée visuellement. Les contrôles couvrent la date 2026 hors couverture, filtres, exports, navigation mobile, recherche IATA/ICAO, pagination, positions live, seuils, état sol/en vol et conservation du zoom.

## État Docker et interface

L'image Spark compile le code Scala au build avec le compilateur Scala inclus dans PySpark 4.2.0; Java 17 est installé dans l'image. Aucun outil Scala n'est requis sur Windows. `docker compose --profile live up -d --build --wait` a terminé avec Web, API, Collector et Streaming `healthy`. Le serveur écoute uniquement `127.0.0.1:18427` et reste démarré. Les services `web`, `api`, `collector`, `streaming` sont séparés des tâches ponctuelles batch/train/tools.

Les tables `graph_routes`, `graph_vertices`, `hubs` et `graph_metrics` ont été ajoutées au snapshot de service courant. L'ancienne table de hubs a été renommée en archive lors du backfill. Les données brutes, fichiers Parquet de vols et modèle n'ont pas été supprimés ou remplacés. Aucun `docker compose down -v` n'a été exécuté.

## Conformité et taux

| Dimension | Numérateur / dénominateur | Taux | Interprétation |
|---|---:|---:|---|
| Conformité technique officielle | 11 / 11 | **100 %** | Cas d'usage, spécifications, base, RDD, DataFrames, Spark SQL, Streaming, MLlib, GraphX, application et rapport vérifiés. Ce n'est pas une note. |
| Réussite des tests comptabilisés | 46 / 46 | **100 %** | Python, Spark, fixture GraphX, frontend et fixture CI isolée; autres vérifications séparées. |
| Exigences internes F01–F10/A01–A09 | 19 / 19 | **100 %** | État technique local et preuves; A08 est confirmé par le renouvellement naturel et la capture ultérieure. |
| Obligations administratives | 1 déclaré / 4 | **PARTIEL** | Quatre membres ont été nommés dans la consigne; trois autres démarches restent à confirmer et sont exclues des taux techniques. |

| Obligation | État final |
|---|---|
| Membres du groupe (3–4 personnes) | PASS — quatre membres déclarés par le groupe; les noms figurent dans le livrable local de soutenance. |
| Validation du sujet par Pr. BENHADDI Meriem | NON VÉRIFIABLE — preuve à fournir par l'équipe. |
| Présentations d'avancement pendant les séances | NON VÉRIFIABLE — traces à confirmer. |
| Échéance de remise | NON VÉRIFIABLE — date officielle à confirmer. |

La matrice officielle est dans [`10_REQUIREMENTS_TRACEABILITY.md`](10_REQUIREMENTS_TRACEABILITY.md). Les archives `FINAL_AUDIT_REPORT.md` et `FINAL_ACCEPTANCE_REPORT.md` conservent les audits antérieurs datés; leurs mentions GraphFrames sont désormais explicitement historiques.

## Éléments modifiés

- Pipeline et compilation: `.dockerignore`, `docker/api.Dockerfile`, `docker/spark-requirements.txt`, `flight/batch.py`, `flight/common.py`, `flight/graphx.py`, `graphx/src/main/scala/flight/GraphXJob.scala`.
- API et interface: `flight/api.py`, `web/src/main.jsx`, `web/tests/functional.spec.js`.
- OAuth2: `flight/collect.py`, journalisation limitée au TTL sans donnée d'authentification.
- Tests et installation: `scripts/test_graphx.py`, `scripts/check_graphx_api.py`, `scripts/project.ps1`, `requirements-test.txt`, `requirements.txt`.
- Documentation: `README.md`, `RAPPORT.md` et rapports de validation, Docker, interface, tests et traçabilité.
- Livrables: ce rapport, [`RAPPORT.md`](../RAPPORT.md), DOCX et PDF académiques; captures réseau actualisées.

## Réserves et verdict

Les éléments techniquement corrigibles, dont GraphX, la publication API/frontend, l'harmonisation des métriques et le renouvellement OAuth2 naturel, ont été traités et vérifiés. Restent à confirmer les quatre obligations administratives ainsi que les limites documentées de provenance BTS et de distance dérivée. Ces réserves sont circonscrites et ne remettent pas en cause le succès des traitements historiques ou live observés.

**Verdict : développement techniquement prêt à être arrêté et présenté.** Avant la remise institutionnelle, compléter les champs administratifs.

**Dernier commit GitHub vérifié avant la présente mise à jour :** `f6e22a0c617ce5e3a5eed9b1dd0f397fd7cd4c34`; l'intégration GraphX est incluse dans son parent `b9015bbf2dd45a7ffbd2497ee201d7a0fb997a7c`.
