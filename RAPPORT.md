# Flight Analytics — réalisation et dossier de soutenance

Flight Analytics présente le trafic historique BTS, la ponctualité et les liaisons des transporteurs déclarants, une expérience MLlib de prévision et les positions ADS-B observées par OpenSky. Le [dossier de recette](reports/FINAL_ACCEPTANCE_REPORT.md) réunit les preuves et les réserves.

## Architecture et modèle

```mermaid
flowchart LR
  BTS["BTS CSV / JSON"] --> Raw["Données brutes"]
  OA["OurAirports"] --> Raw
  Raw --> Batch["PySpark RDD / DataFrames / SQL"]
  Batch --> PQ["Parquet par année"]
  PQ --> Graph["GraphFrames"]
  PQ --> ML["MLlib chronologique"]
  Batch --> DB["SQLite : agrégats et qualité"]
  Graph --> DB
  ML --> Scoring["Modèle Spark + score portable"]
  OS["OpenSky OAuth2"] --> Archives["Archives JSON"]
  Archives --> Inbox["Dossier de flux"]
  Inbox --> Stream["Structured Streaming / checkpoint"]
  Stream --> DB
  DB --> API["FastAPI"]
  Scoring --> API
  API --> UI["React / Leaflet / Recharts"]
```

- **Vol historique** : date de service, compagnie, IATA de départ et arrivée, heures locales prévues, distance en miles, retards en minutes, annulation et déroutement.
- **Aéroport** : code et identifiant, pays, coordonnées, alias historique PBI documenté. Les jointures préservent le vol en cas de correspondance inconnue.
- **Agrégat** : grain date/compagnie/origine/destination, compteurs et somme des retards. Une table de fréquences permet la médiane exacte.
- **Graphe** : sommets IATA et arêtes orientées pondérées par les vols, avec degrés entrant et sortant.
- **Flux** : archive brute horodatée, source et zone explicites, positions et fenêtres de cinq minutes. Checkpoint Spark et délai de trente minutes.
- **Modèle** : plages d'historique, apprentissage, validation et test, seuil de décision, paramètres sérialisés, métriques et parité Spark.

## Résultats principaux

Janvier–mars 2025 totalise **1 645 503 vols**, 30 640 annulations, 3 817 déroutements et 317 266 retards d'au moins 15 minutes sur 1 611 046 retards renseignés, soit **19,69 %**. Le calcul Python indépendant relit les CSV et retrouve les résultats Spark. Les 5 886 non-appariements de janvier relevaient du code PBI, ancien code d'une fiche d'aéroport OurAirports. Après rapprochement documenté, les trois mois n'ont plus de vol sans appariement de départ ou d'arrivée dans ce snapshot.

Le modèle effectivement sélectionné sur validation est l'**arbre de décision** (F1 validation 0,3827, seuil 0,46). Sur les 271 249 vols admissibles du test du 18 au 31 mars, il obtient F1 **0,3514**, AUC ROC **0,5995**, PR AUC **0,2103**, précision 22,30 % et rappel 82,74 %. Ce score est expérimental : les faux positifs restent nombreux et la distance est dérivée des aéroports, car le miroir ne publie pas la distance BTS.

## Scénario de soutenance

1. Ouvrir la Vue d'ensemble et montrer les volumes, l'origine et la date de calcul.
2. Appliquer JFK et AA sur une période, puis réinitialiser. Sur Trafic, changer le regroupement et consulter les arrivées/départs.
3. Sur Retards, expliquer le dénominateur, la distribution et le calcul de la médiane, puis exporter.
4. Sur Prédiction, comparer deux horaires du même trajet et expliquer la validation chronologique et le seuil.
5. Ouvrir Observations, sélectionner la zone réelle puis la zone simulée, consulter le cap et attendre une actualisation.
6. Rechercher JFK et LAX dans Réseau, puis montrer les degrés et les noms manquants en Qualité.

## Questions techniques

- **Pourquoi Parquet et SQLite ?** Parquet conserve les faits typés et réutilisables dans Spark. SQLite sert en lecture les résultats préagrégés et simplifie la démonstration locale.
- **Comment éviter la fuite de données ?** Les statistiques des compagnies et liaisons proviennent d'une période antérieure à l'apprentissage. Les réglages et le seuil sont choisis sur une validation ultérieure et les métriques du test sont calculées après ce choix.
- **Pourquoi compter des aéronefs distincts ?** Un même identifiant peut être enregistré plusieurs fois pendant une fenêtre. Le flux compte les événements et les identifiants distincts séparément.
- **Comment distinguer volume et connectivité ?** Le poids d'une arête compte les vols. Le degré compte les destinations ou origines différentes.
- **Quel périmètre couvrir pendant la soutenance ?** Les agrégats historiques couvrent les transporteurs déclarants américains. Les observations OpenSky dépendent de la couverture ADS-B et de la boîte de collecte. Le score de retard reste une expérience académique.

## Revalidation locale du 9 décembre 2026

Après configuration des identifiants OAuth2 fournis, OpenSky a authentifié le collecteur Docker et fourni des captures ADS-B réelles. Au dernier relevé, onze captures étaient persistées; Structured Streaming avait traité 236 événements sur cinq fenêtres, sans événement invalide, et l'interface affichait 23 positions du dernier snapshot. Une nouvelle capture apparaît sans rechargement. Les quatre conteneurs live sont revenus healthy après un arrêt/redémarrage Compose sans suppression de volumes; le checkpoint et les fenêtres sont restés présents.

Le frontend et ses **18 tests Playwright** passent, ainsi que les 13 tests Python, 3 scénarios Spark, le smoke test et 30 comparaisons Spark/API exactes sur le modèle réel. Les filtres permettent de choisir 2026, indiquent que les données disponibles s'arrêtent au 31 mars 2025 et ne renvoient aucun vol hors couverture.

Le snapshot local provient du Parquet annuel republié par MATH vs VIBES, qui déclare le BTS « Reporting Carrier On-Time Performance » comme source. Le contrôle constate 7 001 619 lignes en 2025, dont 539 747 en janvier; ce dernier total concorde avec la documentation indépendante de la base DoltHub BTS. Les archives ZIP mensuelles officielles ne sont toujours pas récupérables depuis ce poste. Cette différence de provenance est signalée dans les rapports et le manifeste; l'application n'étiquette pas les données comme simulation. Voir le [rapport de recette](reports/FINAL_ACCEPTANCE_REPORT.md).

[Installation](README.md) · [Traçabilité](reports/10_REQUIREMENTS_TRACEABILITY.md) · [Captures](reports/screenshots) · [Optimisation ML](reports/03_ML_OPTIMIZATION.md)
