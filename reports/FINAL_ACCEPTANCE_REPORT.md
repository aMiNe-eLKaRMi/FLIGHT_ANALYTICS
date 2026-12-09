# Recette de livraison — Flight Analytics

**Verdict technique : prêt pour la démonstration locale.** Le choix de GraphFrames reste soumis à l'enseignante. Cette réserve touche F08 et A07. Le calcul formel couvre **17 critères validés sur 19, soit 89,5 %**. Le [tableau de traçabilité](10_REQUIREMENTS_TRACEABILITY.md) distingue validation technique et validation pédagogique.

## État de départ et livraison

Le point de départ contenait déjà un traitement Spark d'un mois BTS, un backend FastAPI, sept pages React, une régression MLlib, un graphe et un traitement de captures OpenSky sur commande. Le point de départ est conservé dans la branche Git locale `audit-baseline-20261204`.

La livraison ajoute le premier trimestre BTS, le rapprochement historique de PBI, un protocole ML sur quatre périodes, un service OpenSky continu, des scripts PowerShell, une recherche d'aéroports, les informations du flux et du modèle, les thèmes, les cartes avec fond local et une suite de recette navigateur. Les corrections incluent les versions vulnérables repérées par les scanners, la gestion des snapshots incomplets, le verrou de connexion SQLite lors de la reprise du flux et le coût des requêtes historiques répétées.

## Résultats et preuves

| Domaine | Résultat |
|---|---|
| Historique | 1 645 503 vols, 333 codes observés, 317 266 retards et taux de 19,69 %. Résultats contrôlés en lisant les CSV indépendamment de Spark. |
| Géographie | 5 886 non-appariements de janvier ramenés à zéro par l'alias PBI ↔ fiche OurAirports. Les vols historiques gardent leur code source. |
| Reproductibilité | Deux publications distinctes sur les mêmes trois CSV. Comparaison symétrique de 680 595 agrégats journaliers, 333 aéroports, 333 hubs et 1 559 076 fréquences de retard. |
| Graphe | 5 914 liaisons dans le stockage de consultation et 333 hubs. Poids et degrés recalculés à partir des CSV. |
| Streaming | Collectes réelles, fenêtres simulées séparées, vérification du watermark et reprise du checkpoint. Une nouvelle capture réelle est apparue automatiquement dans Chromium. |
| Prédiction | Forêt sélectionnée sur validation. Test mars : F1 0,3525, rappel 76,42 %, AUC ROC 0,6171 et PR AUC 0,2507. Sur ce même test au seuil d'origine, l'ancienne régression a un F1 de 0,0011, un rappel de 0,05 %, un AUC ROC de 0,6199 et un PR AUC de 0,2647. La hausse du rappel tient notamment au choix du seuil. |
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

## Revalidation du 9 décembre 2026 — corrections et limites

Cette section décrit le checkout Windows actuel et complète les résultats historiques ci-dessus. Elle ne remplace pas les résultats du snapshot réel de 1 645 503 vols, lequel n'est pas présent dans ce checkout.

### État des données et des services

- `data/` ne contient pas de fichiers BTS ni de snapshot préparé. Seul le téléchargement OurAirports a abouti. Le téléchargement officiel du ZIP BTS (janvier 2025) a échoué avec une fermeture/réinitialisation de connexion dans Docker, PowerShell et Chromium. Le fichier officiel est répertorié par le [catalogue PREZIP du BTS](https://transtats.bts.gov/PREZIP/); cette disponibilité ne signifie pas que le fichier a été récupéré localement.
- L'échantillon synthétique `data-ci/` contient 1 280 vols et couvre le 01/01/2025 au 09/02/2025. Il a servi aux validations isolées. L'interface actuellement en service affiche explicitement « Simulation · OurAirports » et ne doit pas être interprétée comme la vue du snapshot historique réel.
- `.env` cible `./data`; les conteneurs API/web déjà lancés conservaient leur montage antérieur sur l'échantillon CI. Le service web et l'API étaient healthy après la reconstruction du frontal. Redémarrer l'API sur `data/` avant d'avoir produit le snapshot rendrait l'historique indisponible.
- Aucune capture ADS-B ni identité OpenSky utilisable n'est disponible. Le texte fourni contient un `clientSecret` littéral de remplacement (`COLLER_ICI_MON_CLIENT_SECRET_OPENSKY`), et non un secret. Il n'a pas été écrit ni envoyé. Aucun collecteur OpenSky authentifié n'a donc été lancé. L'état du conteneur streaming et les mesures du profil live consignés dans les précédents rapports sont des résultats antérieurs; ils ne constituent pas une validation live authentique de cette revalidation.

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

Une recherche ciblée dans les répertoires de projet, téléchargements, pièces jointes, WSL et volumes Docker n'a retrouvé aucun CSV mensuel BTS, ZIP, Parquet historique ou SQLite réel. Le seul `flight-analytics.csv` retrouvé est un petit agrégat de 1,6 Ko, insuffisant pour reconstruire les vols. La résolution DNS BTS fonctionne, mais les téléchargements HTTPS sont réinitialisés depuis Windows et WSL, y compris avec reprise et tentatives espacées; le téléchargement précédent depuis Docker avait été interrompu. Le [catalogue BTS PREZIP](https://transtats.bts.gov/PREZIP/) liste les fichiers mensuels attendus, mais leur présence au catalogue ne prouve pas leur récupération locale.

Le pipeline Spark, le réentraînement ML réel et les références de 1 645 503 vols ne peuvent donc pas être validés dans ce checkout. Les métriques 0,8434/0,8571 restent exclusivement celles de la simulation. OpenSky réel, streaming, intégration frontend, persistance Docker, tests et publication sont validés; la préparation du snapshot BTS reste bloquée par la connexion au serveur officiel. **Verdict : démonstration live fonctionnelle, mais pas encore prête pour soutenir les résultats historiques BTS.**

## Lancement

Depuis la racine dans PowerShell :

```powershell
conda activate spark
.\start.ps1 -Live
```

L'application est accessible à [127.0.0.1:18427](http://127.0.0.1:18427/). `.\stop.ps1` arrête les deux services. Les commandes de préparation et de vérification sont détaillées dans [le README](../README.md).
