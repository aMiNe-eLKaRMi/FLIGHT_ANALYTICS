# Flight Analytics — réalisation et dossier de soutenance

Flight Analytics présente le trafic historique BTS, la ponctualité et les liaisons des transporteurs déclarants, une expérience MLlib de prévision et les positions ADS-B observées par OpenSky. Le [dossier de recette](reports/FINAL_ACCEPTANCE_REPORT.md) réunit les preuves et les réserves.

## Architecture et modèle

```mermaid
flowchart LR
  BTS["BTS CSV / JSON"] --> Raw["Données brutes"]
  OA["OurAirports"] --> Raw
  Raw --> Batch["PySpark RDD / DataFrames / SQL"]
  Batch --> PQ["Parquet par année"]
  PQ --> GraphX["Scala / Spark GraphX natif"]
  PQ --> ML["MLlib chronologique"]
  Batch --> DB["SQLite : agrégats et qualité"]
  GraphX --> DB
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

Les identifiants GraphX sont des entiers stables dérivés du tri lexicographique des codes IATA. Les degrés entrants, sortants et totaux sont calculés par les opérations natives `inDegrees`, `outDegrees` et `degrees`; les volumes de vols sont agrégés directement à partir des attributs des arêtes. Le détail de la migration et des comparaisons exhaustives figure dans [la validation du graphe](reports/05_GRAPH_VALIDATION.md).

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

## Démarche de réalisation

La chronologie ci-dessous reconstitue les étapes à partir de l'historique Git, des modules présents et des rapports de validation. Elle décrit l'ordre logique du travail, sans attribuer de date à une étape lorsque les commits ne permettent pas de l'établir. Les essais locaux et les choix documentés sont distingués des obligations administratives qui ne peuvent pas être déduites du code.

1. **Choix du sujet et problématique.** L'objectif est d'analyser le trafic aérien et la ponctualité comme cas d'usage Big Data, puis de présenter indicateurs, réseau, estimation de retard et observations live. Les technologies privilégiées sont Spark et un dashboard; une preuve d'approbation enseignante doit rester administrative.
2. **Analyse des besoins.** L'application devait interroger l'historique, filtrer les dates et aéroports, comparer retards, prédire, explorer les routes, contrôler la qualité et afficher les positions live. Les flux commerciaux et ADS-B ont été séparés, car leurs populations et significations ne se confondent pas.
3. **Spécifications fonctionnelles.** Le périmètre implémenté se répartit en sept pages, chacune raccordée à des routes FastAPI, contrôles de formulaire et assertions Playwright. Les périodes postérieures au snapshot sont indiquées hors couverture pour qu'une absence de ligne ne soit pas interprétée comme une mesure à zéro.
4. **Recherche et sélection des sources.** Le fait aérien provient d'un miroir annuel MATH vs VIBES qui déclare le jeu BTS « Reporting Carrier On-Time Performance »; le manifeste local conserve empreintes et transformations. OurAirports donne les coordonnées, OpenSky les captures ADS-B. Les ZIP officiels n'étaient pas disponibles depuis le réseau utilisé, limite explicitement signalée.
5. **Conception de l'architecture.** Le flux batch relie PySpark, Parquet, Scala GraphX, SQLite, FastAPI et React. Le flux OpenSky suit collecte OAuth2, JSON, Structured Streaming, checkpoint et service live. Ce cloisonnement permet de garder l'historique et les observations distincts.
6. **Création de la base de données.** Chaque batch crée un snapshot SQLite relié à son identifiant d'import. Il contient les agrégats journaliers, aéroports, fréquence de retard, qualité et tables GraphX; les faits typés restent en Parquet pour les reprises analytiques.
7. **Collecte et ingestion.** `flight.batch` accepte CSV, JSON et JSONL avec alias de colonnes BTS, tandis que `flight.collect` archive les positions OpenSky horodatées. Les identifiants d'authentification sont fournis localement ou par Docker Secrets; ils ne sont pas codés dans les modules.
8. **Nettoyage et normalisation.** Spark met les codes en majuscules, convertit les dates et valeurs numériques, écarte les doublons et compte les champs/rejets. La jointure OurAirports conserve l'observation d'origine; l'ancien code PBI est documenté comme alias, et les miles absents sont calculés par grand cercle.
9. **Traitements RDD.** Pour répondre à l'exigence de programmation fonctionnelle, les lignes deviennent des paires `(transporteur, 1)`, regroupées par `reduceByKey`; les premiers comptes sont placés au manifeste. Cette sortie rend l'étape RDD directement vérifiable.
10. **Traitements DataFrames.** Les DataFrames normalisés portent les jointures d'aéroport, l'admissibilité des retards, colonnes typées, compteurs qualité et écriture Parquet partitionnée par année. Aucune difficulté supplémentaire propre à cette API n'est attribuée sans preuve; la difficulté conservée est la distance absente dans la source.
11. **Requêtes Spark SQL.** Le lot SQL utilise la vue temporaire de vols admissibles pour produire agrégats journaliers et fréquences; une requête de groupement par origine/destination produit les poids de routes. Le Parquet de routes est l'interface explicite entre le traitement Python et le job Scala.
12. **Analyse du réseau avec GraphX.** Le job Scala natif emploie `Graph`, `Edge`, `VertexId` et les RDD correspondants. Les codes distincts sont triés lexicographiquement avant attribution d'IDs stables. `inDegrees`, `outDegrees`, `degrees` mesurent les connexions; une agrégation séparée somme les poids pour le trafic entrant/sortant. Les résultats sont persistés en Parquet et SQLite.
13. **Entraînement et évaluation MLlib.** L'apprentissage est chronologique : historique du 1er au 20 janvier, apprentissage du 21 janvier au 3 mars (180 000 lignes), validation du 4 au 17 mars et test du 18 au 31 mars. Régression, arbre et forêt sont comparés; le Decision Tree est sélectionné au F1 validation 0,3827, seuil 0,46.
14. **Intégration OpenSky.** Le collecteur utilise client credentials OAuth2, met en cache l'access token jusqu'à `expires_in` moins trente secondes et renouvelle après expiration ou HTTP 401. La cadence de 120 secondes et les crédits restants sont observables. Après 1 800 secondes annoncées, un cycle naturel a été journalisé et suivi d'une capture de 34 états.
15. **Spark Structured Streaming.** Le flux lit les archives JSON en entrée surveillée, valide les coordonnées, applique fenêtres et watermark, puis persiste positions et métriques au checkpoint. L'évolution du schéma de fenêtre a rendu l'ancien état incompatible; le checkpoint précédent a été conservé et `checkpoint-v2` sert au flux enrichi.
16. **Développement FastAPI.** FastAPI valide filtres et pagination puis sert les snapshots en lecture; routes historiques filtrées, modèle et métriques, qualité et live sont exposés séparément. Les hubs et routes GraphX non filtrés sont lus dans SQLite; l'API retourne l'origine GraphX.
17. **Développement React.** React assemble tableaux, graphiques, export CSV, carte Leaflet, recherche IATA/ICAO et formulaires. La page Réseau montre degrés et volumes GraphX; les routes de la carte peuvent être recalculées par SQL pour répondre aux filtres actifs.
18. **Dockerisation.** Compose sépare API, Web, tâches Spark et profil Live. L'image Spark compile le source Scala via `scala.tools.nsc.Main` et les JAR fournis avec PySpark 4.2.0, puis le lance avec `spark-submit`. Cette décision évite une installation Scala spécifique sur Windows.
19. **Tests et validation.** Les suites couvrent 17 tests Python, 3 scénarios Spark, une fixture GraphX reproductible, 19 tests fonctionnels Playwright, 3 tests live, 2 régressions CI, smoke, Ruff et parité de 30 scores. Un script relit aussi les CSV avec Python standard et compare chaque route avec SQLite.
20. **Difficultés et solutions documentées.** Les preuves signalent l'accès absent aux ZIP, le champ distance absent, l'ancien checkpoint incompatible avec les nouvelles colonnes et l'attente de l'expiration réelle OAuth2. Les solutions sont provenance qualifiée, distance dérivée explicitée, checkpoint versionné sans effacement et renouvellement après expiration vérifié sans journaliser le jeton.
21. **Résultats finaux.** Le snapshot réel janvier–mars compte 1 645 503 vols, 30 640 annulations, 3 817 déroutements, 317 266 retards d'au moins 15 minutes, 5 914 liaisons et 333 sommets. GraphX reproduit poids et degrés des sorties historiques et concorde avec le recalcul CSV.
22. **Limites et perspectives.** La source est republiée, non un téléchargement direct BTS, et les distances sont dérivées. Le modèle obtient 22,30 % de précision et beaucoup de faux positifs; OpenSky couvre seulement la zone/réception observée. Membres, validation enseignante, présentations et échéance restent à confirmer.
23. **Conclusion.** La chaîne met en œuvre RDD, DataFrames, SQL, MLlib, Streaming et GraphX natif dans une application Dockerisée. Le graphe a été validé jusqu'à l'écran Réseau. Les preuves de conformité technique, limites empiriques et obligations administratives restent distinctes.

**À compléter avant remise :** membres du groupe (3 à 4 personnes), confirmation de validation du sujet par l'enseignante, traces des présentations d'avancement et date officielle de remise. Ces éléments ne sont pas attestables par le dépôt logiciel.

## État historique — revalidation locale du 9 décembre 2026

Les chiffres et le nombre de tests de cette sous-section sont un relevé daté du 9 décembre, conservé comme trace de recette. Ils ont depuis été remplacés par la revalidation GraphX et les comptes consolidés du 12 décembre présentés ci-dessous et dans `reports/09_TEST_RESULTS.md`.

Après configuration des identifiants OAuth2 fournis, OpenSky a authentifié le collecteur Docker et fourni des captures ADS-B réelles. Au dernier relevé, onze captures étaient persistées; Structured Streaming avait traité 236 événements sur cinq fenêtres, sans événement invalide, et l'interface affichait 23 positions du dernier snapshot. Une nouvelle capture apparaît sans rechargement. Les quatre conteneurs live sont revenus healthy après un arrêt/redémarrage Compose sans suppression de volumes; le checkpoint et les fenêtres sont restés présents.

Le frontend et ses **18 tests Playwright** passent, ainsi que les 13 tests Python, 3 scénarios Spark, le smoke test et 30 comparaisons Spark/API exactes sur le modèle réel. Les filtres permettent de choisir 2026, indiquent que les données disponibles s'arrêtent au 31 mars 2025 et ne renvoient aucun vol hors couverture.

Le snapshot local provient du Parquet annuel republié par MATH vs VIBES, qui déclare le BTS « Reporting Carrier On-Time Performance » comme source. Le contrôle constate 7 001 619 lignes en 2025, dont 539 747 en janvier; ce dernier total concorde avec la documentation indépendante de la base DoltHub BTS. Les archives ZIP mensuelles officielles ne sont toujours pas récupérables depuis ce poste. Cette différence de provenance est signalée dans les rapports et le manifeste; l'application n'étiquette pas les données comme simulation. Voir le [rapport de recette](reports/FINAL_ACCEPTANCE_REPORT.md).

[Installation](README.md) · [Traçabilité](reports/10_REQUIREMENTS_TRACEABILITY.md) · [Captures](reports/screenshots) · [Optimisation ML](reports/03_ML_OPTIMIZATION.md)

## Revalidation finale — 12 décembre 2026

Le batch Spark a été modifié pour exécuter un job natif Scala GraphX à partir des routes Parquet. Sur l'historique BTS importé, le job produit 333 sommets, 5 914 arêtes dirigées et 1 645 503 vols. Les poids des routes et les degrés entrants, sortants et totaux sont identiques aux sorties GraphFrames archivées, aux agrégats Spark SQL et au recalcul indépendant des CSV. Les résultats persistent en Parquet et SQLite; l'API et la page Réseau affichent la provenance GraphX, les degrés et les volumes.

Au 12 décembre, les suites consolidées passent : 17 tests Python, 3 scénarios Spark, 1 test déterministe GraphX, 19 tests fonctionnels Playwright, 3 tests live, 2 tests de régression CI et 1 vérification de fixture CI isolée, soit 46/46 cas. S'y ajoutent 30 comparaisons Spark/API avec un écart maximal nul, les contrôles Ruff, compilation, API GraphX, smoke HTTP et l'audit du snapshot. Les quatre conteneurs du profil live sont healthy et l'application est accessible sur `http://127.0.0.1:18427/`.

Le modèle final chargé par l'API reste l'arbre de décision : F1 test 0,3514, précision 22,30 %, rappel 82,74 %, ROC AUC 0,5995, PR AUC 0,2103 et Brier 0,2545 sur 271 249 vols admissibles. Après la durée annoncée de 1 800 secondes, le collecteur a journalisé un renouvellement OAuth2 à 14:44:57 UTC le 12 décembre, puis une capture réussie de 34 états à 14:44:58; aucun jeton n'est exposé. Les obligations administratives (composition du groupe, validation du sujet, séances de suivi et échéance de remise) restent à confirmer par l'étudiant.
