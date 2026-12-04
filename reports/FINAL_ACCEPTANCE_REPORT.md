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

## Lancement

Depuis la racine dans PowerShell :

```powershell
conda activate spark
.\start.ps1 -Live
```

L'application est accessible à [127.0.0.1:18427](http://127.0.0.1:18427/). `.\stop.ps1` arrête les deux services. Les commandes de préparation et de vérification sont détaillées dans [le README](../README.md).
