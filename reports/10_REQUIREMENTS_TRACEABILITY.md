# Traçabilité du cahier des charges

Cette matrice sépare les exigences techniques observables dans le code et les démarches administratives qui exigent une preuve extérieure au dépôt. Les statuts sont réévalués après exécution du job natif GraphX sur le snapshot réel. Les cases de preuve sont complétées uniquement par des sorties de commandes ou des tests réellement exécutés.

## Exigences officielles — Projet.pdf

| Exigence | État | Preuve / remarque |
|---|---|---|
| Cas d'usage distribué concret | PASS | Analyse du trafic aérien historique et des retards BTS. |
| Document descriptif et spécifications | PASS | Cahier fonctionnel du rapport académique et vues applicatives documentées. |
| Création d'une base de données | PASS | SQLite de consultation et Parquet, fichiers liés au snapshot courant. |
| RDD | PASS | `map` et `reduceByKey` dans l'agrégation de vols par compagnie. |
| DataFrames | PASS | Nettoyage, jointures, agrégations et écritures Parquet Spark. |
| Spark SQL | PASS | `flight/analytics.sql` et agrégation SQL de routes. |
| Spark Streaming | PASS | Structured Streaming, fenêtres et checkpoint persisté. |
| MLlib | PASS | Régression logistique, arbre et forêt; modèle final Decision Tree. |
| GraphX natif | PASS | Compilation Docker, graphe déterministe, batch de fixture, recalcul historique et comparaisons exhaustives dans `05_GRAPH_VALIDATION.md`. |
| Application fonctionnelle | PASS | Sept vues React et API FastAPI; suites navigateur exécutées après l'intégration GraphX, dont le contrôle des résultats Réseau. |
| Rapport objectif, spécifications, étapes | PASS | Sections rapport académique et 23 phases reconstituées à partir des artefacts et commits. |

## Exigences internes F01–F10 et A01–A09

| ID | Exigence | État | Preuve / remarque |
|---|---|---|---|
| F01 | Import | PASS | CSV historiques, référentiel aéroports et JSON OpenSky. |
| F02 | Nettoyage | PASS | Normalisation, validation et déduplication Spark, compteurs qualité. |
| F03 | Vue d'ensemble | PASS | API et dashboard, concordance vérifiée par les suites d'interface déjà consignées. |
| F04 | Retards | PASS | Agrégats, distributions, fréquences et exports. |
| F05 | Géographie | PASS | Carte, recherche IATA/ICAO, routes et observations. |
| F06 | Prédiction | PASS | Modèle final chargé; seuil et métriques vérifiés dans JSON lié au snapshot. |
| F07 | Streaming | PASS | Collecte OAuth2 et Structured Streaming observés; renouvellement naturel après 1 800 s, suivi d'une capture réussie. |
| F08 | Graphe | PASS | Job natif, parité des 5 914 routes et degrés des 333 sommets; page Réseau alimentée par GraphX. |
| F09 | Exports | PASS | Tests Playwright et routes d'export existantes. |
| F10 | Qualité et provenance | PASS | Manifeste, empreintes et limite de provenance documentés. |
| A01 | Import et qualité | PASS | Snapshot contrôlé: 1 645 503 vols. |
| A02 | Reproductibilité | PASS | Procédure Docker et sorties Parquet/SQLite versionnées par exécution. |
| A03 | SQL Spark | PASS | Requêtes d'agrégation Spark SQL. |
| A04 | Dashboard | PASS | Sept vues accessibles; tests Chromium documentés. |
| A05 | Évaluation MLlib | PASS | Séparation chronologique, comparaison multi-modèles et métriques. |
| A06 | Démonstration streaming | PASS | Positions et fenêtres de streaming consultables dans l'interface. |
| A07 | Connectivité | PASS | Hubs, degrés et volumes GraphX validés via Parquet, SQLite, API et Playwright. |
| A08 | Collecte et secrets | PASS | Collecte OAuth2 réelle; après 1 800 s, renouvellement naturel journalisé à 14:44:57 UTC et capture de 34 états réussie à 14:44:58. Aucun jeton n'est journalisé. |
| A09 | Reproductibilité et démonstration | PASS | Instructions Docker et scénario documentés. |

## Obligations administratives

| Élément | État | Confirmation attendue |
|---|---|---|
| Groupe de 3 à 4 personnes | NON VÉRIFIABLE | Renseigner les noms réels des membres. |
| Validation du sujet par l'enseignante | NON VÉRIFIABLE | Joindre ou confirmer la validation de Pr. BENHADDI Meriem. |
| Présentation de l'avancement en séance | NON VÉRIFIABLE | Fournir les dates ou traces des présentations. |
| Date de remise | NON VÉRIFIABLE | Confirmer la date communiquée par l'enseignante. |

## Résultat quantifié

- Exigences techniques explicites du document officiel : **11/11 vérifiées (100 %)**, sur la base des preuves listées ci-dessus. Ce pourcentage décrit le périmètre informatique vérifiable, pas une note académique.
- Exigences internes F01–F10 et A01–A09 : **19/19 PASS techniquement (100 %)**, renouvellement OAuth2 naturel observé après la durée annoncée.
- Obligations administratives : **0/4 vérifiables depuis le dépôt**; elles ne sont pas comptées dans les pourcentages techniques.

Ne pas additionner les obligations administratives aux pourcentages de conformité technique. Les sources réelles sont un repack tiers du jeu BTS; l'absence d'accès aux ZIP originaux et la distance géographique dérivée restent des limites de provenance, non une substitution de données synthétiques. Voir [`FINAL_COMPLETION_REPORT.md`](FINAL_COMPLETION_REPORT.md) pour les résultats de test et statuts actualisés.
