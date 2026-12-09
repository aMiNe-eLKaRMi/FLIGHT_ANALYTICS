# Traçabilité du cahier des charges

Le statut couvre les scénarios et les données effectivement vérifiés dans l'installation locale. L'accord pédagogique sur GraphFrames est séparé du résultat technique.

| ID | Statut | Preuve principale |
|---|---|---|
| F01 — Import | VALIDÉ | Trois mois BTS CSV réels, référentiel OurAirports, JSON OpenSky et test Spark JSON/CSV. |
| F02 — Nettoyage | VALIDÉ | Contrôles et normalisation Spark. Tests de doublons, valeurs invalides et alias historique PBI. |
| F03 — Vue d'ensemble | VALIDÉ | Playwright concorde les KPI avec l'API et vérifie une sélection combinée. Le recalcul CSV confirme les nombres. |
| F04 — Retards | VALIDÉ | Distribution, moyennes, médianes, annulations et déroutements. Contrôle de l'export sur un transporteur. |
| F05 — Géographie | VALIDÉ | Carte Leaflet, recherche IATA/ICAO, liaisons filtrées, zoom et détails des aéronefs. |
| F06 — Prédiction | VALIDÉ | Trois classificateurs, périodes distinctes, score et erreurs formulaire. Parité avec MLlib sur 50 lignes. |
| F07 — Streaming | VALIDÉ | Collecte OpenSky/OAuth2 intégrée, checkpoint, watermark, fenêtres enrichies (distincts, états, pays, positions), périodes selon couverture, état quota/reprise et actualisation navigateur sans rechargement. |
| F08 — Graphe | VALIDATION PÉDAGOGIQUE REQUISE | Contrôle exhaustif des poids et des degrés. GraphFrames est l'implémentation vérifiée. |
| F09 — Exports | VALIDÉ | Test Playwright du fichier CSV filtré et comparaison du volume exporté avec l'API. |
| F10 — Qualité et provenance | VALIDÉ | Compteurs comparés, fichiers d'origine, période, date de calcul, champs manquants et sources distinctes. |
| A01 — Import et qualité | VALIDÉ | 1 645 503 lignes, rapport de qualité, données brutes conservées. |
| A02 — Reproductibilité | VALIDÉ | Deux batchs distincts. Comparaison SQLite symétrique de quatre tables. |
| A03 — SQL Spark | VALIDÉ | `flight/analytics.sql` et requêtes Spark des liaisons. Agrégats vérifiés indépendamment. |
| A04 — Dashboard | VALIDÉ | Sept pages utilisées avec Playwright. Provenance et période vérifiées. |
| A05 — Évaluation MLlib | VALIDÉ | Chronologie, baseline, matrices, ROC, PR, calibration, F1 et score de référence. |
| A06 — Démonstration streaming | VALIDÉ | Positions, trajectoires réelles disponibles, agrégats temps réel, détails, filtres, couverture, exactitude des distincts et mise à jour automatique vérifiés. |
| A07 — Connectivité | VALIDATION PÉDAGOGIQUE REQUISE | 333 hubs et 5 914 liaisons dans le stockage de consultation, degrés recomputés. Accord GraphFrames requis. |
| A08 — Collecte et secrets | VALIDÉ | Authentification réelle, erreurs contrôlées, absence des valeurs du fichier local de l'historique, audits des dépendances. |
| A09 — Reproductibilité et démo | VALIDÉ | Installation, préparation, lancement et arrêt documentés. Commandes et scénario de démonstration. |
| Kafka, PostgreSQL, Docker, GBTClassifier et PageRank | FACULTATIF | Démonstration locale avec fichiers, SQLite et GraphFrames. L'expérimentation ML compare les trois modèles obligatoires. |

**Conformité formelle vérifiée : 17/19 = 89,5 %.** Le numérateur compte uniquement les exigences au statut VALIDÉ. Les deux autres lignes correspondent à une même réserve pédagogique sur GraphFrames. Les statuts portent sur le cahier des charges. Le rapport final distingue les limites et vérifications complémentaires.

## État final de revalidation — 9 décembre 2026

La configuration active du checkout a été mise à jour : l'application utilise maintenant `./data`, qui contient un Parquet BTS republié, trois CSV normalisés, le batch et le modèle réentraîné. Les ZIP originaux du portail BTS restent inaccessibles depuis ce réseau; la provenance tierce et le calcul substitutif de la distance sont explicités.

| Domaine | État actuel | Preuve ou limite |
|---|---|---|
| F01–F02 / A01–A03 · batch, nettoyage, SQL, géographie | Validés sur données BTS republiées | 1 645 503 vols acceptés deux fois sans rejet ni doublon; recalcul Python indépendant concordant; 0 code d'aéroport sans coordonnées. Les ZIP mensuels bruts ne sont pas récupérés. |
| F03–F06, F09–F10 / A04–A05 · dashboard, retard, ML, qualité, export | Validés sur le snapshot réel republié | API, historique, filtres, graphe, export, prédiction et qualité; modèle chronologique entraîné et test mars. `data-ci/` reste seulement un fixture synthétique. |
| F07 / A06 · OpenSky et Structured Streaming | Validé en réel sur la fenêtre observée | OAuth2, captures `OpenSky direct`, fenêtres Spark, checkpoint et mise à jour UI sans rechargement; redémarrage Compose et persistance réussis. Les quotas 429 et la reprise 401 restent couverts par tests simulés/unitaires. |
| F08 / A07 · graphe | Technique validée; accord pédagogique requis | GraphFrames reconstruit 5 914 routes et 333 hubs depuis les vols republiés. |
| A08 · secrets et démo | Validé pour la démo locale | Fichier local ignoré de Git, secret Compose read-only et captures OpenSky; aucun secret n'est publié. |
| Tests d'interface | Validés | Chromium, 18/18 tests, 4 dimensions, sept pages; pagination multi-page couverte avec 26 entrées de fixture et désactivée sur le jeu réel de trois aéroports. |
| Redémarrage Docker | Validé pour les services disponibles | `down` sans `-v`, puis `up --profile live --build --wait`; web/api/collector/streaming healthy et checkpoint conservé. Le profil tools demeure une tâche ponctuelle. |

Réserve restante : la source complète est un repack public tiers déclaré BTS, contrôlé par l'année totale et le compte indépendant de janvier. Les comptes de février et mars n'ont pas été comparés directement aux ZIP mensuels officiels, qui demeurent inaccessibles depuis ce poste.
