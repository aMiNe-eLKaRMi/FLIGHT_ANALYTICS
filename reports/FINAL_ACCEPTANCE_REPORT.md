# Recette de livraison — Flight Analytics

**Rapport historique de recette daté antérieurement.** Les paragraphes suivants conservent les preuves du snapshot et de l'interface examinés alors. La réserve GraphFrames et le calcul 17/19 sont désormais clos par l'intégration GraphX native. Pour l'état final au 12 décembre 2026, se référer au [rapport de finalisation](FINAL_COMPLETION_REPORT.md), à la [validation GraphX](05_GRAPH_VALIDATION.md) et à la [traçabilité actualisée](10_REQUIREMENTS_TRACEABILITY.md).

## État de départ et livraison

Le point de départ contenait déjà un traitement Spark d'un mois BTS, un backend FastAPI, sept pages React, une régression MLlib, un graphe et un traitement de captures OpenSky sur commande. Le point de départ est conservé dans la branche Git locale `audit-baseline-20261204`.

La livraison ajoute le premier trimestre BTS, le rapprochement historique de PBI, un protocole ML sur quatre périodes, un service OpenSky continu, des scripts PowerShell, une recherche d'aéroports, les informations du flux et du modèle, les thèmes, les cartes avec fond local et une suite de recette navigateur. Les corrections incluent les versions vulnérables repérées par les scanners, la gestion des snapshots incomplets, le verrou de connexion SQLite lors de la reprise du flux et le coût des requêtes historiques répétées.

## Résultats et preuves

| Domaine | Résultat |
|---|---|
| Historique | 1 645 503 vols, 333 codes observés, 317 266 retards et taux de 19,69 %. Deux exécutions Spark et un recalcul Python indépendant concordent. La source chargée est un repack tiers déclaré BTS; les ZIP mensuels officiels ne sont pas localement disponibles. |
| Géographie | 0 origine ou destination sans coordonnées après le rapprochement du code PBI. Le miroir omet `Distance`; le pipeline calcule la distance de grand cercle en miles depuis OurAirports pour chacun des 1 645 503 vols. |
| Reproductibilité | Deux publications distinctes sur les mêmes trois CSV. Comparaison symétrique de 680 595 agrégats journaliers, 333 aéroports, 333 hubs et 1 559 076 fréquences de retard. |
| Graphe | 5 914 liaisons dans le stockage de consultation et 333 hubs. Poids et degrés recalculés à partir des CSV. |
| Streaming | Collectes réelles, fenêtres simulées séparées, vérification du watermark et reprise du checkpoint. Une nouvelle capture réelle est apparue automatiquement dans Chromium. |
| Prédiction | Arbre de décision sélectionné sur validation (F1 0,3827; seuil 0,46). Test du 18 au 31 mars : F1 0,3514, rappel 82,74 %, ROC AUC 0,5995, PR AUC 0,2103 et Brier 0,2545. Le modèle reste expérimental. |
| Sécurité | Aucun secret actif trouvé dans les objets Git audités. Zéro vulnérabilité connue signalée par les nouveaux audits Python et npm. |

L'ancienne régression discrimine légèrement mieux selon l'AUC sur ce test commun. La forêt a été sélectionnée par F1 sur la validation du nouveau protocole, indépendamment du test. Les faux positifs et la calibration du nouveau score limitent son utilisation à la démonstration. Voir [le rapport ML](03_ML_OPTIMIZATION.md).

## Vérification et performances

Les comptes exacts et commandes figurent dans [les résultats de tests](09_TEST_RESULTS.md). Les sept pages ont été ouvertes sur Chromium en 1920 × 1080, 1440 × 900, 768 × 1024 et 390 × 844, ainsi qu'en thème clair à 1440 × 900. Les captures avant et après sont fournies dans `screenshots` et ont été examinées. Les tests d'erreurs provoquent des pannes contrôlées et vérifient la reprise.

Le second batch complet a duré **108,1 s**. Le recalcul indépendant a duré **28,6 s**. Sur le serveur local avec cache chaud et quatre requêtes en parallèle, les médianes mesurées sur 12 lectures étaient de **10,9 ms** pour la vue d'ensemble, **8,8 ms** pour les liaisons, **10,5 ms** pour les compagnies avec médiane et **13,4 ms** pour les fenêtres live. Dans une instance isolée à froid, les premières réponses ont pris 0,87 s pour la vue d’ensemble, 4,39 s pour les liaisons et 7,49 s pour les compagnies avec médiane. Le démarrage et l’arrêt sur ce deuxième port ont été vérifiés. Ces mesures décrivent cette machine et ces requêtes.

## Livraison et réserves

Les changements concernent `flight/`, `web/`, `tests/`, `scripts/`, les fichiers de dépendances et de rapport et les scripts `start.ps1` et `stop.ps1`. Les captures et les rapports ont été ajoutés. Les données brutes, checkpoints et anciens modèles ont été conservés. Le dépôt reste local. Le verrou résiduel sur certains JAR temporaires GraphFrames à l'arrêt de Spark peut encore générer un avertissement sous Windows.

La collecte continue dépend de l'accès OpenSky, de son quota et de la couverture ADS-B. La géographie embarquée permet de visualiser les données déjà disponibles. Le volume testé couvre trois mois réels. Une année et un test hors de cette période restent à examiner pour étudier la généralisation. Le scénario de soutenance et ses questions techniques figurent dans [le rapport de réalisation](../RAPPORT.md).

## Variante Docker

Le déploiement Compose sépare React, FastAPI, le collecteur et le consommateur Spark. Il réutilise le snapshot historique et le modèle sauvegardés sous Windows. Les activités batch et apprentissage sont déclenchées à la demande. Voir [la recette Docker](DOCKER_DEPLOYMENT_REPORT.md) et [la publication GitHub](GITHUB_PUBLICATION_REPORT.md).

## Revalidation finale du 9 décembre 2026

Cette revalidation restaure le jeu historique local à partir d'un miroir public tiers et met à jour les preuves antérieures. Les chiffres ci-dessous décrivent le modèle livré courant.

### État des données et des services

- Au début du contrôle, `data/` ne contenait pas encore de snapshot historique et le téléchargement du ZIP officiel BTS a échoué avec une connexion réinitialisée. Une recherche ultérieure a trouvé le Parquet annuel public tiers décrit dans la section de revalidation finale.
- L'échantillon synthétique `data-ci/` contient 1 280 vols, du 1er janvier au 9 février 2025. Il reste isolé pour les tests; l'interface courante utilise le lot BTS republié de janvier à mars.
- `.env` pointe désormais vers `./data` pour l'historique. L'API et le frontal ont été reconstruits et recréés sur ce répertoire; le tableau signale la couverture qui se termine au 31 mars 2025.
- Le collecteur OpenSky est authentifié avec le secret fourni, conservé dans le fichier local ignoré par Git et monté en lecture seule. Au dernier contrôle, 25 captures étaient persistées, 23 positions figuraient dans l'instantané et les services collector/streaming étaient healthy. Le secret lui-même n'est présent dans aucun rapport ni artefact publié.

### Corrections et résultats rejoués

- Le point d'entrée `flight.model` utilise désormais l'optimiseur chronologique existant. La sélection du modèle et du seuil est classée sur F1, rappel, puis précision mesurés sur la validation; le jeu de test ne participe pas à la sélection. Un test unitaire couvre ce classement. Sur l'échantillon CI, l'arbre de décision a gagné la sélection, avec F1 validation 0,8434, rappel 1,0, précision 0,7292; son F1 test était 0,8571. Ces scores ne sont pas des métriques BTS réelles.
- Les filtres de date permettent de saisir 2026 même si la simulation s'arrête au 09/02/2025. La couverture est indiquée, l'alerte explique que les dates hors plage ne renvoient aucun vol, et le tableau/graphique restent vides pour la période 2026. La page Prédiction affiche le modèle chronologique et ses métriques; la correction de l'encodage de l'observation est également incluse.
- L'image web a été reconstruite depuis les sources et le service recréé. La vérification UI confirme l'alerte hors plage, la page Prédiction et le modèle « Arbre de décision »; aucune erreur console de navigateur n'a été observée pendant ce contrôle.
- Vérifications rejouées dans le conteneur avec l'échantillon CI : `compileall` réussi; **13 tests Python** réussis; **3 scénarios Spark** réussis; `scripts/smoke.py` réussi; `scripts/verify_container.py` réussi avec 30 comparaisons API/Spark et écart absolu maximal 0.
- Playwright Chromium local : le test ciblé des dates hors couverture a réussi. La suite complète compte **14 réussites et 3 échecs** : deux scénarios OpenSky demandent des positions/captures réelles absentes; le scénario Réseau attend une deuxième page alors que l'échantillon synthétique n'a que trois aéroports et désactive correctement le bouton « Suivant ». Ces trois résultats ne sont pas déclarés réussis.

### Portée et publication

Le [README](../README.md) précise maintenant que les données doivent être préparées avant de démarrer un clone vierge et que `data-ci/` est réservé aux tests. La préparation du snapshot BTS réel et l'authentification OpenSky restent les deux dépendances externes à fournir pour valider la démonstration sur données réelles. Aucun chiffre synthétique de cette revalidation ne doit remplacer ceux du rapport historique réel. Les corrections ont été poussées sur `origin/main` dans le commit `c9004a1`; aucun secret ou fichier de données local n'est inclus.

## Revalidation après configuration OpenSky — 9 décembre 2026

Les identifiants OpenSky fournis après le premier bilan ont été enregistrés uniquement dans `credentials.json`, ignoré par Git et exclu du contexte Docker. Compose le monte en lecture seule sur le collecteur. Le secret n'apparaît dans aucun rapport, image ou commit.

### Collecte réelle, API et redémarrage

- L'authentification OAuth2 a abouti. Au dernier relevé, le collecteur avait écrit **11 captures `OpenSky direct`**; Spark avait traité **236 événements** en **5 fenêtres**, avec **0 événement invalide**. L'instantané courant contenait **23 positions valides**. Ces compteurs évoluent avec le collecteur.
- Structured Streaming est **actif**. Les événements persistent dans SQLite et le checkpoint. Après `docker compose --profile live down` puis `docker compose --profile live up -d --build --wait` (sans `-v`), les services ont redémarré healthy et les fenêtres historiques du flux sont restées disponibles. Le collecteur a repris les captures.
- Le test Playwright du mode continu a observé une nouvelle capture réelle sans recharger la page. Les captures affichent les positions sur le fond géographique local, l'horodatage, l'indicatif et les mesures disponibles; la table expose la source `OpenSky direct`.
- Le fichier historique de l'API reste le jeu `data-ci/` explicitement indiqué Simulation. Pour cette configuration locale, `.env` active `COMPOSE_PROFILES=live`; les nouvelles variables Compose séparent le répertoire de données live et le montage de lecture `/live` du snapshot historique. Le collecteur et Spark écrivent dans `data/`; l'API lit leur état en lecture seule. Ainsi le dashboard garde sa simulation historique pendant que sa page Observations présente les observations réelles. La commande standard `docker compose up -d --build --wait` démarre maintenant les quatre services.

### Tests rejoués et couverture navigateur

- `compileall`, **13 tests Python**, **3 scénarios Spark**, `scripts/smoke.py` et `scripts/verify_container.py` ont réussi. La vérification de parité compare **30 prédictions** Spark et API avec un écart maximal de **0** sur le modèle de simulation.
- La suite Playwright compte désormais **18 tests, tous réussis**. Elle couvre les sept pages, les quatre résolutions, les filtres 2026 hors couverture, les observations OpenSky réelles, l'actualisation live, l'accessibilité des états de pagination et un jeu de pagination de 26 aéroports. Des captures desktop et mobile ont été examinées.
- Les trois échecs du précédent passage étaient des préconditions de test : zone codée en dur `simulation`, pagination attendue malgré trois aéroports, et absence de capture. Les tests ont été adaptés aux sources réelles et aux deux états de pagination; aucun scénario n'a été supprimé.

### Historique BTS et verdict

Les ZIP originaux de [BTS PREZIP](https://transtats.bts.gov/PREZIP/) restent inaccessibles depuis ce réseau : la connexion HTTPS est réinitialisée. Une source complète de remplacement a été trouvée : [MATH vs VIBES — données EP 01](https://mathvsvibes.com/data/ep-01/), qui décrit un Parquet annuel republié à partir de « Reporting Carrier On-Time Performance », avec les colonnes, la source BTS et le statut de domaine public.

Le Parquet 2025 a été téléchargé le 9 décembre 2026. SHA-256 : `85b6fd78ec2550a00d50e713a4eeaed84d5e5ffac6d093367dad16c8870169b3`. Spark confirme 7 001 619 lignes pour l'année. Les comptes de janvier, février et mars sont respectivement 539 747, 504 884 et 600 872; janvier concorde avec la fiche indépendante de [DoltHub `timsehn/bts-ontime`](https://www.dolthub.com/repositories/timsehn/bts-ontime). Le premier trimestre couvre 1 645 503 lignes. La validation des comptes atteste la couverture, mais ne remplace pas une comparaison binaire avec les trois ZIP BTS originaux; les comptes de février et mars n'ont pas été recoupés séparément avec les archives officielles.

`flight.import_bts_mirror` normalise les champs et génère `data/raw/bts/2025-01.csv`, `2025-02.csv` et `2025-03.csv`, plus le manifeste local `source_provenance.json`. Le batch Spark a été exécuté deux fois. Chaque exécution a accepté 1 645 503 lignes, sans rejet ni doublon, du 2025-01-01 au 2025-03-31. Le recalcul Python indépendant confirme 30 640 annulations, 3 817 déroutements, 1 611 046 retards renseignés hors annulations/déroutements, 317 266 retards d'au moins 15 minutes, 8 030 228 minutes de retard cumulées, 5 914 routes et 333 hubs. Il n'y a aucun code d'aéroport sans coordonnées.

Le Parquet tiers ne contient pas `Distance`. Pour la totalité des lignes, Spark calcule donc une distance de grand cercle en miles à partir de latitudes et longitudes OurAirports. La statistique `distance_derived_from_airports` et les métadonnées du miroir sont conservées dans la qualité du lot. Ces distances ne sont pas le champ opérationnel BTS.

Le modèle chronologique a été entraîné sur les vols réels normalisés. Historique : 2025-01-01–2025-01-20; apprentissage déterministe de 180 000 lignes : 2025-01-21–2025-03-03; validation : 265 589 lignes du 4 au 17 mars; test final : 271 249 lignes du 18 au 31 mars. L'arbre sélectionné sur validation (F1 0,3827, seuil 0,46) atteint sur le test F1 0,3514, précision 22,30 %, rappel 82,74 %, ROC AUC 0,5995, PR AUC 0,2103 et Brier 0,2545. Sa forte proportion de faux positifs limite l'emploi au cadre de démonstration.

La configuration locale pointe maintenant vers `./data`; elle ne remplace pas le snapshot par la simulation `data-ci/`. Le smoke API réussit, le conteneur Linux vérifie la parité de 30 prédictions avec un écart maximal nul, les 18 tests Playwright réussissent, et les services `web`, `api`, `collector`, `streaming` sont healthy. Les 13 tests Python et 3 scénarios Spark ont aussi réussi. **Verdict : le pipeline et l'interface utilisent désormais des données BTS republiées complètes pour le premier trimestre; la provenance tierce et la distance dérivée sont les réserves explicites, et non l'absence de données.**

## Recette complète OpenSky — 9 décembre 2026

La livraison ajoute le mode Historique/Temps réel dans la navigation supérieure et une analyse OpenSky reposant exclusivement sur des captures directes. L'API `/api/v1/stream/analytics` expose les états du collecteur et de Spark, la couverture réellement observée, les fenêtres Spark, les positions valides et les agrégats. Les fenêtres historiques qui précèdent cette extension ne contiennent pas les points détaillés; l'interface les signale et n'affiche pas de décompte distinct incomplet comme un nombre exact.

La carte permet de filtrer les positions par zone, pays déclaré par OpenSky, altitude, vitesse, état au sol/en vol et ICAO24/indicatif. Elle montre le cap, les mesures, l'indicatif, le pays et le dernier horodatage; le clic affiche le détail. Les trajectoires ne sont tracées que si des positions réelles répétées sont disponibles. Les mesures ADS-B ne servent pas à inférer des retards ou des routes commerciales.

La migration a également versionné le checkpoint Spark : l'ancien chemin est conservé et le nouveau flux reprend à `checkpoint-v2`. Le rejeu des entrées a mis à jour les fenêtres de cinq minutes sans supprimer l'historique SQLite ni recompter les fenêtres existantes; le test Spark couvre cette migration et un redémarrage réel a été vérifié.

Le menu du rapport de contraste couvre les sept liens en survol et focus clavier dans les thèmes clair et sombre. Les captures Playwright des quatre tailles ont été renouvelées; le lien de navigation actif est défilé dans la vue mobile et testé.

Validation de cette version : **17 tests Python, 3 scénarios Spark, 19 scénarios Chromium et 2 tests de régression CI**; smoke HTTP, Ruff et parité modèle/API 30/30 avec delta maximal 0 réussissent. Les conteneurs `web`, `api`, `collector`, `streaming` sont healthy et l'application reste accessible à [127.0.0.1:18427](http://127.0.0.1:18427/). Les captures sont dans `screenshots/`; le détail des commandes est dans [les résultats de tests](09_TEST_RESULTS.md).

## Lancement

Depuis la racine dans PowerShell :

```powershell
conda activate spark
.\start.ps1 -Live
```

L'application est accessible à [127.0.0.1:18427](http://127.0.0.1:18427/). `.\stop.ps1` arrête les deux services. Les commandes de préparation et de vérification sont détaillées dans [le README](../README.md).

## Audit final réel — 9 décembre 2026

La recette de bout en bout après redémarrage est documentée dans [le rapport d’audit final](FINAL_AUDIT_REPORT.md). Bilan non dupliqué : **20 vérifications distinctes**, 17 PASS, 2 FIXED retestées, 1 BLOCKED (renouvellement OAuth2 réel non observé), 0 FAIL; 2 défauts constatés, 2 corrigés, 0 restant. Playwright 19/19, Python 17/17, Spark 3/3, régressions UI 2/2, smoke HTTP réussi, Ruff épinglé CI réussi et 30 prédictions Spark/API identiques. Les quatre services sont healthy; le dépôt et le hash GitHub sont consignés dans le rapport d’audit.
