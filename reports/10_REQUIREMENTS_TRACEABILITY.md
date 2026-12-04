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
| F07 — Streaming | VALIDÉ | Collecte intégrée, checkpoint, watermark testé et actualisation navigateur sans rechargement. |
| F08 — Graphe | VALIDATION PÉDAGOGIQUE REQUISE | Contrôle exhaustif des poids et des degrés. GraphFrames est l'implémentation vérifiée. |
| F09 — Exports | VALIDÉ | Test Playwright du fichier CSV filtré et comparaison du volume exporté avec l'API. |
| F10 — Qualité et provenance | VALIDÉ | Compteurs comparés, fichiers d'origine, période, date de calcul, champs manquants et sources distinctes. |
| A01 — Import et qualité | VALIDÉ | 1 645 503 lignes, rapport de qualité, données brutes conservées. |
| A02 — Reproductibilité | VALIDÉ | Deux batchs distincts. Comparaison SQLite symétrique de quatre tables. |
| A03 — SQL Spark | VALIDÉ | `flight/analytics.sql` et requêtes Spark des liaisons. Agrégats vérifiés indépendamment. |
| A04 — Dashboard | VALIDÉ | Sept pages utilisées avec Playwright. Provenance et période vérifiées. |
| A05 — Évaluation MLlib | VALIDÉ | Chronologie, baseline, matrices, ROC, PR, calibration, F1 et score de référence. |
| A06 — Démonstration streaming | VALIDÉ | Positions, fenêtres, distinct, invalides, reprise et mise à jour automatiques vérifiés. |
| A07 — Connectivité | VALIDATION PÉDAGOGIQUE REQUISE | 333 hubs et 5 914 liaisons dans le stockage de consultation, degrés recomputés. Accord GraphFrames requis. |
| A08 — Collecte et secrets | VALIDÉ | Authentification réelle, erreurs contrôlées, absence des valeurs du fichier local de l'historique, audits des dépendances. |
| A09 — Reproductibilité et démo | VALIDÉ | Installation, préparation, lancement et arrêt documentés. Commandes et scénario de démonstration. |
| Kafka, PostgreSQL, Docker, GBTClassifier et PageRank | FACULTATIF | Démonstration locale avec fichiers, SQLite et GraphFrames. L'expérimentation ML compare les trois modèles obligatoires. |

**Conformité formelle vérifiée : 17/19 = 89,5 %.** Le numérateur compte uniquement les exigences au statut VALIDÉ. Les deux autres lignes correspondent à une même réserve pédagogique sur GraphFrames. Les statuts portent sur le cahier des charges. Le rapport final distingue les limites et vérifications complémentaires.
