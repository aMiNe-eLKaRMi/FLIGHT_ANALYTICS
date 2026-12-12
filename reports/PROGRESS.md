# Suivi de finalisation

## État final — 12 décembre 2026

- GraphFrames a été remplacé par un job Scala natif Apache Spark GraphX dans le batch et la page Réseau consomme ses sorties SQLite.
- Parité historique exacte: 333 sommets, 5 914 routes, 1 645 503 vols; poids et degrés comparés exhaustivement avec les sorties antérieures et recalcul indépendant.
- Python 17/17, Spark 3/3, GraphX déterministe 1/1, Playwright fonctionnel 19/19, Live 3/3, régressions CI 2/2, fixture CI isolée 1/1, parité 30/30, smoke et Ruff réussis.
- Le rapport d'audit final et les rapports académiques sont les références pour le verdict courant. Les mentions historiques GraphFrames dans les audits précédents décrivent leur état à la date de ces audits.

- Point de départ préservé dans la branche locale `audit-baseline-20261204`, au commit `0b953db`. Données et modèles existants conservés.
- Priorité donnée aux scénarios navigateur, au suivi OpenSky continu et aux écarts vérifiables entre interface et stockage.
- Environnement constaté : Windows, Conda spark, Ryzen 9 7845HX, environ 32 Go de RAM, RTX 4060 Laptop 8 Gio. Service initial répond sur le port 18427.
- Analyse du premier trimestre BTS, alias PBI contrôlé, deux recalculs indépendants et publication du snapshot final.
- Modèle MLlib optimisé avec évaluation chronologique, parité Spark/API et comparaison sur le test de mars.
- Services PowerShell, OpenSky continu et reprise de checkpoint testés. Application laissée active sur le port 18427.
- Revalidation finale du 9 décembre 2026 : Parquet BTS republié de 2025 récupéré, SHA-256 enregistré, 7 001 619 lignes annuelles et 1 645 503 vols du premier trimestre chargés.
- Deux exécutions Spark concordantes; vérification Python indépendante, 30 tests de parité Spark/API sans écart et modèle chronologique réel réentraîné. Distance de vol dérivée depuis OurAirports, car le repack omet le champ BTS `Distance`.
- Recette finale : 13 tests Python, 3 scénarios Spark, smoke HTTP et 18 tests Chromium passés. Captures rafraîchies aux quatre tailles et dans les deux thèmes.
- L'application locale utilise `./data`, démarre sur le port 18427 et garde son profil live OpenSky healthy. `data-ci/` demeure réservé aux fixtures synthétiques.
- Consultez le [rapport de recette](FINAL_ACCEPTANCE_REPORT.md) pour la provenance du miroir, les métriques du modèle et la réserve persistante sur les ZIP BTS originaux ainsi que l'accord pédagogique GraphFrames.
- Refonte de la page Observations : périodes disponibles selon les fenêtres OpenSky récentes, carte filtrable, détails et trajectoires réelles, agrégats Spark et état de fraîcheur explicite.
- Agrégats persistés sans altérer le checkpoint, migration SQLite non destructive et garde-fou d'exactitude pour le nombre d'aéronefs distincts. Les simulations et archives ne contaminent pas les métriques directes.
- Menu latéral testé sur les sept liens, au survol et au focus clavier, dans les thèmes clair/sombre; le lien actif reste visible sur mobile. Captures actualisées et examinées.
- Nouvelle recette: 17 tests Python, 3 scénarios Spark, 19 tests fonctionnels Playwright, 2 régressions CI, Ruff, smoke HTTP et parité de 30 prédictions réussis. Application reconstruite et laissée active sur le port 18427.
